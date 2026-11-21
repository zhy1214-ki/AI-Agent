"""Shared guard for explicitly requested local demo writes, never imported by API."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.core.config import Settings  # noqa: E402

PROJECT_MARKER = "ai-data-analyst-v1-local-demo"


def assert_local(settings: Settings, confirmed: bool):
    if not confirmed:
        raise ValueError("Refusing database writes: pass --confirm-local-demo after verifying the local target.")
    if settings.mysql_host not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("Only a loopback MySQL host is permitted.")
    if (settings.app_db_name, settings.demo_db_name) != ("analyst_app", "analyst_demo"):
        raise ValueError("Only analyst_app / analyst_demo are permitted.")
    names = [settings.app_db_user, settings.demo_db_user, settings.demo_seed_user]
    if names != ["analyst_app_user", "analyst_reader", "analyst_seed"]:
        raise ValueError("Only the project's dedicated account names are permitted.")


def has_project_marker(connection, database: str) -> bool:
    from sqlalchemy import text

    present = connection.execute(text(
        "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema=:db AND table_name='_analyst_project'"
    ), {"db": database}).scalar_one()
    if not present:
        return False
    return connection.execute(text(
        f"SELECT project FROM `{database}`._analyst_project WHERE id=1"
    )).scalar_one_or_none() == PROJECT_MARKER
