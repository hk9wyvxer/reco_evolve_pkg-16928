"""Composite health view across Postgres, Redis and the catalog.

The api container healthcheck reads this payload. A component that
is configured but unreachable marks the service degraded, while an
unconfigured component in an offline run reports its memory mode.
"""

from .timeutil import utc_now_iso


def _component(name, probe, configured, required):
    try:
        outcome = probe()
        ok = bool(outcome.get("ok"))
        return {"name": name, "ok": ok, "mode": outcome.get("mode"),
                "configured": configured, "required": required}
    except Exception as exc:  # probe failures are health data, not crashes
        return {"name": name, "ok": False, "mode": "error",
                "configured": configured, "required": required,
                "error": type(exc).__name__}


def build_health(config, pg_store, cache, catalog_items, metrics=None):
    components = {
        "postgres": _component("postgres", pg_store.health,
                               config.postgres_configured,
                               config.require_live_infra),
        "redis": _component("redis", cache.ping,
                            config.redis_configured,
                            config.require_live_infra),
        "catalog": {"name": "catalog", "ok": catalog_items > 0,
                    "mode": "seed", "configured": True, "required": True},
    }
    missing = config.missing_live_parts()
    degraded = bool(missing) or any(
        not part["ok"] for part in components.values()
        if part["configured"] or part["required"])
    health = {
        "status": "degraded" if degraded else "ok",
        "service": config.service_name,
        "version": config.version,
        "components": components,
        "catalog_items": catalog_items,
        "missing_live_parts": list(missing),
        "checked_at": utc_now_iso(),
    }
    if metrics is not None:
        health["metrics"] = metrics.snapshot()
    return health


def health_http_status(health):
    return 200 if health.get("status") == "ok" else 503


def component_ok(health, name):
    part = health.get("components", {}).get(name, {})
    return bool(part.get("ok"))
