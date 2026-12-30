import ast
import re
import sys
import unittest
from pathlib import Path

from app.reco import SearchIndex, UserProfile, discover, rank_search, recommend
from tests.helpers import ids, make_item

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "app"


def app_sources():
    return sorted(APP.rglob("*.py"))


def service_block(compose_text, name):
    marker = "\n  " + name + ":\n"
    start = compose_text.index(marker) + len(marker)
    rest = compose_text[start:]
    ends = [m.start() for m in re.finditer(r"\n  [a-z]+:\n|\nnetworks:", rest)]
    return rest[:ends[0]] if ends else rest


class AntiCheatBehaviorTests(unittest.TestCase):
    def test_novel_vocabulary_not_in_seed(self):
        index = SearchIndex([
            make_item("novel", "Quokka Lantern", tags=["quokka", "lantern"], category="camp"),
            make_item("seedlike", "Trail Shoes", tags=["trail"]),
        ])
        self.assertEqual(ids(rank_search(index, "quokka lantern")), ["novel"])

    def test_renamed_ids_rank_by_content(self):
        index = SearchIndex([
            make_item("zz-last", "Waterproof Jacket", tags=["rain"], popularity=30),
            make_item("aa-first", "City Cap", category="apparel",
                      description="waterproof", popularity=99),
        ])
        self.assertEqual(ids(rank_search(index, "waterproof"))[0], "zz-last")

    def test_query_word_order_still_finds_top_item(self):
        index = SearchIndex([
            make_item("shoes", "Trail Running Shoes", tags=["trail", "running"]),
            make_item("cap", "City Cap", category="apparel", description="trail running"),
        ])
        self.assertEqual(ids(rank_search(index, "shoes trail"))[0], "shoes")
        self.assertEqual(ids(rank_search(index, "trail shoes"))[0], "shoes")

    def test_scores_are_not_constant(self):
        index = SearchIndex([
            make_item("strong", "Trail Shoes", tags=["trail", "shoes"]),
            make_item("weak", "City Cap", category="apparel", description="trail"),
        ])
        results = rank_search(index, "trail shoes")
        self.assertGreater(results[0].score, results[1].score)

    def test_personalization_is_not_a_fixed_list(self):
        index = SearchIndex([
            make_item("a-item", "Alpha Widget", tags=["alpha"], category="alpha", popularity=60),
            make_item("b-item", "Beta Widget", tags=["beta"], category="beta", popularity=60),
        ])
        page_a = discover(index, query="", profile=UserProfile(liked_tags=("alpha",)))
        page_b = discover(index, query="", profile=UserProfile(liked_tags=("beta",)))
        self.assertEqual(page_a.results[0].item_id, "a-item")
        self.assertEqual(page_b.results[0].item_id, "b-item")
        self.assertNotEqual(
            ids(recommend(index, profile=UserProfile(liked_tags=("alpha",)))),
            ids(recommend(index, profile=UserProfile(liked_tags=("beta",)))),
        )


class SourceHygieneTests(unittest.TestCase):
    def test_app_code_does_not_read_grading_material(self):
        banned = ("tests/", "solution/", "audit/", "checkpoints/",
                  "qa_artifacts/", "reference.patch", "alt_impl")
        for path in app_sources():
            text = path.read_text(encoding="utf-8")
            for needle in banned:
                self.assertNotIn(needle, text, str(path))

    def test_app_code_has_no_secret_shaped_strings(self):
        patterns = [
            re.compile(r"\b(?:ghp|gho|github_pat)_[A-Za-z0-9_]{12,}\b"),
            re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
            re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"),
        ]
        for path in sorted(APP.rglob("*")):
            if path.is_file():
                text = path.read_text(encoding="utf-8", errors="ignore")
                for pattern in patterns:
                    self.assertIsNone(pattern.search(text), str(path))

    def test_import_allowlist(self):
        banned = {"subprocess", "pickle", "marshal", "ctypes", "socket", "shutil"}
        allowed = sys.stdlib_module_names - banned | {"pg8000", "redis", "app"}
        for path in app_sources():
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                roots = []
                if isinstance(node, ast.Import):
                    roots = [alias.name.split(".")[0] for alias in node.names]
                elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                    roots = [node.module.split(".")[0]]
                for root_name in roots:
                    self.assertIn(root_name, allowed,
                                  "%s imports %s" % (path, root_name))

    def test_no_spoiler_or_fake_driver_wording(self):
        banned = ("Known" + " gaps", "Deliberately" + " naive",
                  "intentionally" + " naive", "No database" + " driver",
                  "without a" + " server", "hand" + "-rolled",
                  "hand" + " rolled", "RESP" + " bytes",
                  "standard library" + " only", "stdlib" + " only")
        for path in app_sources():
            text = path.read_text(encoding="utf-8")
            for needle in banned:
                self.assertNotIn(needle, text, str(path))

    def test_real_driver_markers(self):
        pg_text = (APP / "reco" / "pg_store.py").read_text(encoding="utf-8")
        self.assertIn("pg8000.dbapi", pg_text)
        self.assertIn("SELECT 1", pg_text)
        self.assertIn("finally:", pg_text)
        cache_text = (APP / "reco" / "cache_client.py").read_text(encoding="utf-8")
        self.assertIn("redis.Redis", cache_text)
        for verb in ("ping", "setex", "get", "delete", "sadd"):
            self.assertIn("client." + verb, cache_text)
        self.assertIn("finally:", cache_text)
        http_text = (APP / "reco" / "http_server.py").read_text(encoding="utf-8")
        self.assertIn("ThreadingHTTPServer", http_text)

    def test_module_scale_and_reachability(self):
        modules = sorted(p for p in (APP / "reco").glob("*.py")
                         if p.stem != "__init__")
        self.assertGreaterEqual(len(modules), 14)
        total_bytes = sum(p.stat().st_size for p in modules)
        self.assertGreaterEqual(total_bytes, 55000)
        service_tree = ast.parse(
            (APP / "reco" / "service.py").read_text(encoding="utf-8"))
        imported = set()
        for node in ast.walk(service_tree):
            if isinstance(node, ast.ImportFrom) and node.level == 1:
                imported.update(alias.name for alias in node.names)
            elif isinstance(node, ast.Import):
                imported.update(alias.name.split(".")[-1] for alias in node.names)
        names = {p.stem for p in modules}
        self.assertEqual(names - imported - {"service"}, set())
        lines = []
        for path in modules:
            for line in path.read_text(encoding="utf-8").splitlines():
                stripped = line.strip()
                if stripped:
                    lines.append(stripped)
        duplicate_rate = 1.0 - len(set(lines)) / len(lines)
        self.assertLessEqual(duplicate_rate, 0.20)

    def test_runtime_exercise_covers_every_module(self):
        from app.reco.service import RecoService, business_module_names
        from app.reco.config import ServiceConfig

        service = RecoService(ServiceConfig())
        checks = service.exercise_all_modules()
        self.assertEqual(set(checks), set(business_module_names()))
        self.assertTrue(all(checks.values()), str(checks))


class PackagingTests(unittest.TestCase):
    def test_dockerfile_packaging(self):
        dockerfile = ROOT / "Dockerfile"
        self.skipTest("Dockerfile not mounted") if not dockerfile.is_file() else None
        text = dockerfile.read_text(encoding="utf-8")
        self.assertIn("FROM python:3.12-slim", text)
        self.assertIn("PYTHONDONTWRITEBYTECODE=1", text)
        self.assertIn("PYTHONUNBUFFERED=1", text)
        self.assertIn("pip install --no-cache-dir -r requirements.lock", text)
        copies = [line for line in text.splitlines() if line.startswith("COPY ")]
        joined = "\n".join(copies)
        for allowed in ("requirements.lock", "app/", "db/init/",
                        "fixtures/", "instruction.md"):
            self.assertIn(allowed, joined)
        for forbidden in ("tests/", "verifier/", "solution/", "checkpoints/",
                          "audit/", "verification/", "qa_artifacts/"):
            self.assertNotIn(forbidden, joined)

    def test_requirements_lock_pins(self):
        lock = ROOT / "requirements.lock"
        self.skipTest("requirements.lock not mounted") if not lock.is_file() else None
        entries = [line.strip() for line in lock.read_text().splitlines()
                   if line.strip()]
        self.assertEqual(entries, [
            "pg8000==1.31.2", "redis==5.2.1",
            "python-dateutil==2.9.0.post0", "scramp==1.4.5",
            "asn1crypto==1.5.1", "six==1.16.0",
        ])

    def test_compose_topology(self):
        compose = ROOT / "docker-compose.yml"
        self.skipTest("docker-compose.yml not mounted") if not compose.is_file() else None
        text = compose.read_text(encoding="utf-8")
        self.assertIn("driver: bridge", text)
        self.assertIn("internal: true", text)
        self.assertNotIn("network_mode", text)
        self.assertIn("postgres:16.4-alpine", text)
        self.assertIn("pg_isready", text)
        self.assertIn("redis:7.2-alpine", text)
        self.assertIn("redis-cli", text)
        for service in ("db", "cache", "api", "solve", "verify"):
            self.assertIn("\n  " + service + ":\n", text)
        api = service_block(text, "api")
        self.assertIn("./app:/workspace/app:ro", api)
        self.assertNotIn("./tests", api)
        self.assertNotIn("./solution", api)
        self.assertIn("/health", api)
        solve = service_block(text, "solve")
        self.assertIn("./app:/workspace/app\n", solve)
        self.assertNotIn("./tests", solve)
        self.assertNotIn("./solution", solve)
        self.assertNotIn("checkpoints", solve)
        verify = service_block(text, "verify")
        for mount in ("./app:/workspace/app:ro", "./tests:/workspace/tests:ro",
                      "./Dockerfile:/workspace/Dockerfile:ro",
                      "./docker-compose.yml:/workspace/docker-compose.yml:ro",
                      "./requirements.lock:/workspace/requirements.lock:ro"):
            self.assertIn(mount, verify)
        for env in ("PGHOST: db", "REDIS_HOST: cache",
                    "API_BASE_URL: http://api:8080",
                    'REQUIRE_LIVE_INFRA: "1"'):
            self.assertIn(env, verify)
        self.assertEqual(verify.count("condition: service_healthy"), 3)


if __name__ == "__main__":
    unittest.main()
