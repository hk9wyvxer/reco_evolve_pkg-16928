"""Postgres persistence for the catalog mirror and event rows.

When PGHOST is configured every call opens a real connection through
the pg8000 DB-API driver and executes SQL against the schema in
db/init. Without that variable the store keeps counts in memory so
offline unit runs stay hermetic. Cursors and connections are always
closed in finally blocks, and catalog sync runs as one transaction.
"""

import json

from .timeutil import utc_now_iso

UPSERT_ITEM = (
    "INSERT INTO items (id, title, description, category, brand, "
    "price_cents, popularity, quality, freshness_days, in_stock, locale) "
    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) "
    "ON CONFLICT (id) DO UPDATE SET title = EXCLUDED.title, "
    "description = EXCLUDED.description, category = EXCLUDED.category, "
    "brand = EXCLUDED.brand, price_cents = EXCLUDED.price_cents, "
    "popularity = EXCLUDED.popularity, quality = EXCLUDED.quality, "
    "freshness_days = EXCLUDED.freshness_days, "
    "in_stock = EXCLUDED.in_stock, locale = EXCLUDED.locale, "
    "updated_at = now()"
)


class PgStore:
    """Catalog mirror plus append only event tables."""

    def __init__(self, config):
        self.config = config
        self._memory_items = {}
        self._memory_events = []

    @property
    def live(self):
        return bool(self.config.pg_host)

    def _connect(self):
        import pg8000.dbapi

        return pg8000.dbapi.connect(
            host=self.config.pg_host,
            port=self.config.pg_port,
            database=self.config.pg_database,
            user=self.config.pg_user,
            password=self.config.pg_password,
            timeout=5,
        )

    def health(self):
        if not self.live:
            return {"mode": "memory", "ok": True}
        connection = self._connect()
        cursor = None
        try:
            cursor = connection.cursor()
            cursor.execute("SELECT 1")
            row = cursor.fetchone()
            return {"mode": "postgres", "ok": bool(row and row[0] == 1)}
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

    def sync_catalog(self, items):
        items = list(items)
        if not self.live:
            self._memory_items = {item.id: item for item in items}
            return {"mode": "memory", "items": len(items),
                    "tag_rows": sum(len(i.tags) for i in items)}
        connection = self._connect()
        cursor = None
        try:
            cursor = connection.cursor()
            tag_rows = 0
            for item in items:
                cursor.execute(UPSERT_ITEM, (
                    item.id, item.title, item.description, item.category,
                    item.brand, item.price_cents, float(item.popularity),
                    float(item.quality), item.freshness_days,
                    bool(item.in_stock), item.locale,
                ))
                cursor.execute("DELETE FROM item_tags WHERE item_id = %s",
                               (item.id,))
                for tag in item.tags:
                    cursor.execute(
                        "INSERT INTO item_tags (item_id, tag) VALUES (%s, %s) "
                        "ON CONFLICT (item_id, tag) DO NOTHING",
                        (item.id, tag))
                    tag_rows += 1
            connection.commit()
            return {"mode": "postgres", "items": len(items),
                    "tag_rows": tag_rows}
        except Exception:
            connection.rollback()
            raise
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

    def record_event(self, kind, marker, query="", item_id="", payload=None):
        body = json.dumps(payload or {}, sort_keys=True)
        table = ("recommendation_events" if kind == "recommend"
                 else "search_events")
        if not self.live:
            row = {"kind": kind, "marker": marker, "query": query,
                   "item_id": item_id, "at": utc_now_iso(), "table": table}
            self._memory_events.append(row)
            return {"mode": "memory", "table": table, "marker": marker}
        connection = self._connect()
        cursor = None
        try:
            cursor = connection.cursor()
            cursor.execute(
                "INSERT INTO " + table +
                " (kind, marker, query, item_id, payload) "
                "VALUES (%s, %s, %s, %s, %s::jsonb) RETURNING id",
                (kind, marker, query, item_id, body))
            new_id = cursor.fetchone()[0]
            connection.commit()
            return {"mode": "postgres", "table": table,
                    "marker": marker, "id": int(new_id)}
        except Exception:
            connection.rollback()
            raise
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

    def counts(self):
        if not self.live:
            return {"mode": "memory", "items": len(self._memory_items),
                    "tag_rows": sum(len(i.tags)
                                    for i in self._memory_items.values()),
                    "search_events": len(self._memory_events)}
        connection = self._connect()
        cursor = None
        try:
            cursor = connection.cursor()
            totals = {"mode": "postgres"}
            for label, table in (("items", "items"),
                                 ("tag_rows", "item_tags"),
                                 ("search_events", "search_events"),
                                 ("recommendation_events",
                                  "recommendation_events")):
                cursor.execute("SELECT count(*) FROM " + table)
                totals[label] = int(cursor.fetchone()[0])
            return totals
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

    def snapshot(self):
        return {"mode": "postgres" if self.live else "memory",
                "host": self.config.pg_host or None,
                "database": self.config.pg_database}
