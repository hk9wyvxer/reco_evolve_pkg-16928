"""Runtime configuration for the recommendation service process.

Values come from environment variables so the same image runs in the
offline unit suite, the api container and the verify container. The
parser never invents credentials: a database password is read only
when the operator supplies one through the environment.
"""

import os
from dataclasses import dataclass


def _int_env(env, name, fallback):
    raw = env.get(name)
    if raw is None or str(raw).strip() == "":
        return fallback
    try:
        return int(str(raw).strip())
    except ValueError:
        return fallback


def _flag_env(env, name):
    return str(env.get(name, "")).strip().lower() in ("1", "true", "yes", "on")


@dataclass(frozen=True)
class ServiceConfig:
    """Immutable snapshot of every knob the service reads at boot."""

    host: str = "0.0.0.0"
    port: int = 8080
    pg_host: str = ""
    pg_port: int = 5432
    pg_database: str = "reco"
    pg_user: str = "reco"
    pg_password: str = ""
    redis_host: str = ""
    redis_port: int = 6379
    require_live_infra: bool = False
    fixtures_dir: str = "fixtures"
    cache_ttl_seconds: int = 1800
    search_cache_ttl_seconds: int = 120
    rate_limit_per_minute: int = 600
    service_name: str = "reco-service"
    version: str = "3.0.0"

    @classmethod
    def from_env(cls, env=None):
        source = os.environ if env is None else env
        return cls(
            host=source.get("API_HOST", "0.0.0.0"),
            port=_int_env(source, "API_PORT", 8080),
            pg_host=source.get("PGHOST", "").strip(),
            pg_port=_int_env(source, "PGPORT", 5432),
            pg_database=source.get("PGDATABASE", "reco").strip() or "reco",
            pg_user=source.get("PGUSER", "reco").strip() or "reco",
            pg_password=source.get("PGPASSWORD", ""),
            redis_host=source.get("REDIS_HOST", "").strip(),
            redis_port=_int_env(source, "REDIS_PORT", 6379),
            require_live_infra=_flag_env(source, "REQUIRE_LIVE_INFRA"),
            fixtures_dir=source.get("FIXTURES_DIR", "fixtures"),
            cache_ttl_seconds=_int_env(source, "RECO_CACHE_TTL", 1800),
            search_cache_ttl_seconds=_int_env(source, "RECO_SEARCH_TTL", 120),
            rate_limit_per_minute=_int_env(source, "RECO_RATE_LIMIT", 600),
        )

    @property
    def postgres_configured(self):
        return bool(self.pg_host)

    @property
    def redis_configured(self):
        return bool(self.redis_host)

    @property
    def live_infra_expected(self):
        return self.require_live_infra or self.postgres_configured

    def missing_live_parts(self):
        missing = []
        if self.require_live_infra and not self.pg_host:
            missing.append("postgres")
        if self.require_live_infra and not self.redis_host:
            missing.append("redis")
        return tuple(missing)

    def public_summary(self):
        """Operator facing view with the password value withheld."""
        return {
            "service": self.service_name,
            "version": self.version,
            "host": self.host,
            "port": self.port,
            "postgres_host": self.pg_host or None,
            "postgres_database": self.pg_database,
            "postgres_user": self.pg_user,
            "postgres_password_set": bool(self.pg_password),
            "redis_host": self.redis_host or None,
            "redis_port": self.redis_port,
            "require_live_infra": self.require_live_infra,
            "fixtures_dir": self.fixtures_dir,
        }

    def with_port(self, port):
        values = dict(self.__dict__)
        values["port"] = int(port)
        return ServiceConfig(**values)
