"""Static configuration checks; stdlib only, no app import or database access."""
import ast
import json
import os
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[2]


class EnvironmentIsolationTests(unittest.TestCase):
    def test_native_database_defaults_match_template(self):
        tree = ast.parse((ROOT / "backend/app/core/config.py").read_text(encoding="utf-8"))
        settings = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "Settings")
        defaults = {node.target.id: node.value for node in settings.body if isinstance(node, ast.AnnAssign)}
        port = next(keyword.value for keyword in defaults["mysql_port"].keywords if keyword.arg == "default")
        template = dict(line.split("=", 1) for line in (ROOT / "backend/.env.example").read_text(encoding="utf-8").splitlines() if line and not line.startswith("#"))
        self.assertEqual(ast.literal_eval(port), 3307)
        self.assertEqual(int(template["MYSQL_PORT"]), ast.literal_eval(port))
        self.assertEqual(template["MYSQL_HOST"], ast.literal_eval(defaults["mysql_host"]))
        for name, expected in [("app_db_name", "analyst_app"), ("demo_db_name", "analyst_demo")]:
            self.assertEqual(ast.literal_eval(defaults[name]), expected)
            self.assertEqual(template[name.upper()], expected)

    def test_native_cors_and_launch_documentation_agree(self):
        tree = ast.parse((ROOT / "backend/app/core/config.py").read_text(encoding="utf-8"))
        cors = next(node.value for node in ast.walk(tree) if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.target.id == "cors_origins")
        expected = ["http://localhost:5174", "http://127.0.0.1:5174"]
        self.assertEqual(ast.literal_eval(cors), expected)
        template = (ROOT / "backend/.env.example").read_text(encoding="utf-8")
        self.assertEqual(json.loads(next(line.split("=", 1)[1] for line in template.splitlines() if line.startswith("CORS_ORIGINS="))), expected)
        for relative in ["README.md", "docs/windows-setup.md", "frontend/playwright.config.ts"]:
            content = (ROOT / relative).read_text(encoding="utf-8")
            self.assertIn("--port 8002", content)
            self.assertNotIn("--port 8000", content)

    def test_compose_host_ports_and_internal_connections_are_separate(self):
        # `compose config` only renders configuration; no daemon or database connection.
        environment = dict(os.environ, MYSQL_ADMIN_PASSWORD="config-only-admin", APP_DB_PASSWORD="config-only-app", DEMO_DB_PASSWORD="config-only-reader", QWEN_API_KEY="")
        result = subprocess.run(
            ["docker", "compose", "-f", str(ROOT / "docker-compose.yml"), "config", "--format", "json"],
            cwd=ROOT, env=environment, capture_output=True, text=True, encoding="utf-8", check=True,
        )
        config = json.loads(result.stdout)
        self.assertEqual(config["name"], "ai-data-analyst")
        services = config["services"]
        for service, published, internal in [("frontend", 8082, 80), ("mysql", 3307, 3306)]:
            ports = services[service]["ports"]
            self.assertEqual(len(ports), 1)
            self.assertEqual(ports[0]["host_ip"], "127.0.0.1")
            self.assertEqual(int(ports[0]["published"]), published)
            self.assertEqual(ports[0]["target"], internal)
        backend = services["backend"]
        self.assertEqual(backend["environment"]["MYSQL_HOST"], "mysql")
        self.assertEqual(int(backend["environment"]["MYSQL_PORT"]), 3306)
        self.assertEqual(json.loads(backend["environment"]["CORS_ORIGINS"]), ["http://localhost:8082", "http://127.0.0.1:8082"])
        self.assertFalse(backend.get("ports"))
        self.assertIn("proxy_pass http://backend:8000;", (ROOT / "frontend/nginx.conf").read_text())
        self.assertIn('"--port", "8000"', (ROOT / "backend/Dockerfile").read_text())


if __name__ == "__main__":
    unittest.main()
