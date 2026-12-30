"""Service entry point wiring catalog, core, stores and transport.

Boot loads the seed catalog, builds the index, mirrors rows into
Postgres, seeds Redis keys and then serves HTTP. Discovery behavior
is imported from the pipeline, ranker and recommender modules at
call time, so the transport always executes the current core code.
"""

import sys
from pathlib import Path

from . import (cache_client, catalog, catalog_stats, cli, codecs, config,
               errors, event_log, health, http_server, idempotency, index,
               metrics, models, pagination, pg_store, pipeline, presenter,
               query_log, rate_limit, ranker, recommender, seed_sync,
               serialization, text, timeutil, validation)

CORE_SOURCE_FILES = ("text.py", "index.py", "ranker.py",
                     "recommender.py", "pipeline.py")


def business_module_names():
    """Every business module in this package, service included."""
    folder = Path(__file__).resolve().parent
    return sorted(path.stem for path in folder.glob("*.py")
                  if path.stem != "__init__")


def core_code_fingerprint():
    folder = Path(__file__).resolve().parent
    blobs = [(folder / name).read_bytes() for name in CORE_SOURCE_FILES]
    return idempotency.code_fingerprint(blobs)


class RecoService:
    """One process facade over search, recommendation and events."""

    def __init__(self, service_config=None):
        self.config = service_config or config.ServiceConfig.from_env()
        self.items = catalog.seed_items()
        self.items_by_id = catalog.items_by_id(self.items)
        self.index = index.SearchIndex(self.items)
        self.pg = pg_store.PgStore(self.config)
        self.cache = cache_client.CacheClient(self.config)
        self.metrics = metrics.MetricsRegistry()
        self.limiter = rate_limit.SlidingWindowLimiter(
            self.config.rate_limit_per_minute)
        self.idempotency = idempotency.IdempotencyStore()
        self.queries = query_log.QueryLog()
        self.events = event_log.EventLog()
        self.code_fingerprint = core_code_fingerprint()
        self.boot_report = None

    def bootstrap(self):
        report = seed_sync.sync_seed(self.items, self.pg, self.cache,
                                     self.config.fixtures_dir)
        contract = seed_sync.load_service_contract(self.config.fixtures_dir)
        self.metrics.set_gauge("catalog_items", len(self.items))
        self.metrics.increment("service.boots")
        self.boot_report = {"seed": report, "contract": contract,
                            "config": self.config.public_summary()}
        return self.boot_report

    def health(self):
        return health.build_health(self.config, self.pg, self.cache,
                                   len(self.items), self.metrics)

    def rate_check(self, client_key):
        return self.limiter.check(client_key)

    def search(self, params):
        from .ranker import rank_search

        query = validation.clean_query(params.get("query", ""))
        limit = validation.parse_limit(params.get("limit"), default=10)
        profile = codecs.parse_profile_params(params)
        filters = codecs.parse_filter_params(params)
        cache_key = "reco:search:%s:%s" % (
            self.code_fingerprint,
            idempotency.short_fingerprint(
                {"query": query, "limit": limit,
                 "profile": codecs.profile_to_params(profile),
                 "filters": codecs.filters_to_params(filters)}))
        cached = self.cache.get_search_page(cache_key)
        if cached is not None:
            self.metrics.increment("search.cache_hits")
            self.queries.record(query, "search", cached.get("total", 0),
                                cache_hit=True)
            payload = dict(cached)
            payload["cache_hit"] = True
            return payload
        with self.metrics.timed("search"):
            results = rank_search(self.index, query, profile=profile,
                                  filters=filters, limit=limit)
        window = pagination.make_window(len(results), limit, 0)
        payload = {
            "query": query,
            "results": presenter.present_results(results, self.items_by_id),
            "total": len(results),
            "next_offset": window.next_offset,
            "suggestion": None,
            "cache_hit": False,
            "reasons": presenter.reason_summary(results),
        }
        self.cache.put_search_page(cache_key, payload)
        self.queries.record(query, "search", len(results))
        return payload

    def recommend(self, params):
        from .recommender import recommend as core_recommend

        limit = validation.parse_limit(params.get("limit"), default=10)
        profile = codecs.parse_profile_params(params)
        filters = codecs.parse_filter_params(params)
        seed_item_id = params.get("seed_item_id") or None
        with self.metrics.timed("recommend"):
            results = core_recommend(self.index, profile=profile, limit=limit,
                                     filters=filters,
                                     seed_item_id=seed_item_id)
        self.queries.record("", "recommend", len(results))
        return {"results": presenter.present_results(results, self.items_by_id),
                "total": len(results), "seed_item_id": seed_item_id}

    def discover(self, params):
        from .pipeline import discover as core_discover

        query = validation.clean_query(params.get("query", ""))
        limit = validation.parse_limit(params.get("limit"), default=10)
        offset = validation.parse_offset(params.get("offset"), default=0)
        profile = codecs.parse_profile_params(params)
        filters = codecs.parse_filter_params(params)
        with self.metrics.timed("discover"):
            page = core_discover(self.index, query=query, profile=profile,
                                 filters=filters, limit=limit, offset=offset)
        mode = "discover" if text.tokenize(query) else "recommend"
        self.queries.record(query, mode, page.total,
                            suggestion=page.suggestion)
        payload = presenter.present_page(page, self.items_by_id, query=query)
        payload["mode"] = mode
        payload["window"] = pagination.make_window(
            page.total, limit, offset).meta()
        return payload

    def item(self, item_id):
        found = self.items_by_id.get(item_id)
        if found is None:
            raise errors.NotFoundError("unknown item: " + str(item_id))
        return presenter.present_item(found)

    def event(self, payload):
        cleaned = validation.validate_event_payload(payload)
        marker = cleaned["marker"]
        replay = self.idempotency.lookup(marker)
        if replay is not None:
            replayed = dict(replay)
            replayed["replayed"] = True
            return replayed
        stored = self.pg.record_event(cleaned["kind"], marker,
                                      query=cleaned["query"],
                                      item_id=cleaned["item_id"],
                                      payload=cleaned)
        redis_key = self.cache.record_event_key(marker, cleaned)
        ledger = self.events.append(cleaned["kind"], marker,
                                    query=cleaned["query"],
                                    item_id=cleaned["item_id"])
        self.metrics.increment("events.accepted")
        response = {"accepted": True, "replayed": False, "marker": marker,
                    "kind": cleaned["kind"], "postgres": stored,
                    "redis_key": redis_key, "sequence": ledger["sequence"],
                    "at": timeutil.utc_now_iso()}
        return self.idempotency.remember(marker, response)

    def callbacks(self):
        return {"health": self.health, "search": self.search,
                "recommend": self.recommend, "discover": self.discover,
                "item": self.item, "event": self.event,
                "rate_check": self.rate_check}

    def exercise_all_modules(self):
        """Call one real function from every business module."""
        probe_items = self.items[:4]
        checks = {}
        checks["cache_client"] = self.cache.ping()["ok"]
        checks["catalog"] = len(catalog.seed_items()) == len(self.items)
        checks["catalog_stats"] = catalog_stats.summarize(probe_items)["items"] == 4
        checks["cli"] = cli.render_probe("trail", 2)["query"] == "trail"
        checks["codecs"] = codecs.decode_csv("a,b") == ("a", "b")
        checks["config"] = self.config.public_summary()["version"] == "3.0.0"
        checks["errors"] = errors.describe_error_types()["not_found"] == 404
        checks["event_log"] = self.events.snapshot()["capacity"] > 0
        checks["health"] = health.component_ok(self.health(), "catalog")
        checks["http_server"] = len(http_server.route_table()) == 6
        checks["idempotency"] = len(idempotency.fingerprint({"a": 1})) == 64
        checks["index"] = len(index.SearchIndex(probe_items)) == 4
        checks["metrics"] = self.metrics.snapshot()["counters"] is not None
        checks["models"] = models.normalized_tag("Rain Gear") == "rain_gear"
        checks["pagination"] = pagination.page_count(9, 4) == 3
        checks["pg_store"] = self.pg.snapshot()["mode"] in ("memory", "postgres")
        checks["pipeline"] = pipeline.suggest_query(self.index, "trail") is None \
            or isinstance(pipeline.suggest_query(self.index, "trail"), str)
        checks["presenter"] = presenter.present_item(self.items[0])["id"] == "item-001"
        checks["query_log"] = self.queries.snapshot()["capacity"] > 0
        checks["rate_limit"] = self.limiter.remaining("probe") >= 0
        checks["ranker"] = isinstance(
            ranker.rank_search(self.index, "trail", limit=2), list)
        checks["recommender"] = isinstance(
            recommender.recommend(self.index, limit=2), list)
        checks["seed_sync"] = seed_sync.verify_seed_counts(
            self.pg, catalog_stats.summarize(self.items))["counts"] is not None
        checks["serialization"] = serialization.loads_object('{"a": 1}') == {"a": 1}
        checks["service"] = len(business_module_names()) >= 14
        checks["text"] = isinstance(text.tokenize("Trail Shoes"), list)
        checks["timeutil"] = timeutil.freshness_label(3) == "new"
        checks["validation"] = validation.parse_limit("5") == 5
        return checks


def build_service(env=None):
    service = RecoService(config.ServiceConfig.from_env(env))
    service.bootstrap()
    return service


def main(argv=None):
    service = build_service()
    checks = service.exercise_all_modules()
    failed = [name for name, ok in checks.items() if not ok]
    if failed:
        print("module exercise failed: " + ",".join(sorted(failed)),
              file=sys.stderr)
        return 1
    print("reco service listening on %s:%d modules=%d catalog=%d" % (
        service.config.host, service.config.port,
        len(checks), len(service.items)), flush=True)
    return http_server.serve_forever(service.config.host,
                                     service.config.port,
                                     service.callbacks())


if __name__ == "__main__":
    raise SystemExit(main())
