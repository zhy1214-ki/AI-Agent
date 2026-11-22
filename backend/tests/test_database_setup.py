from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import MagicMock

import pytest
from pydantic import ValidationError
from pymysql.connections import Connection

from app.core.config import Settings
from local_db import assert_local
from seed_demo import build_dataset
import bootstrap
import seed_demo


def test_seed_relationships_amounts_states_and_90_day_coverage():
    today = date(2026, 11, 20)
    data = build_dataset(today)
    assert data == build_dataset(today)
    totals = defaultdict(lambda: Decimal("0"))
    product_ids = {row["id"] for row in data["products"]}
    customer_ids = {row["id"] for row in data["customers"]}
    order_ids = {row["id"] for row in data["orders"]}
    for item in data["order_items"]:
        assert item["product_id"] in product_ids and item["order_id"] in order_ids
        assert item["quantity"] > 0
        totals[item["order_id"]] += item["quantity"] * item["unit_price"]
    for order in data["orders"]:
        assert order["total_amount"] == totals[order["id"]]
        assert order["customer_id"] in customer_ids
    days = {row["created_at"].date() for row in data["orders"]}
    assert days == {today - timedelta(days=day) for day in range(90)}
    assert {row["status"] for row in data["orders"]} == {"paid", "completed", "cancelled", "pending"}
    assert len({row["category_id"] for row in data["products"]}) == 4


@pytest.mark.parametrize("host", ["production.example", "192.168.1.10", "mysql", "127.0.0.1.attacker.example"])
def test_writes_reject_non_loopback_hosts(host):
    with pytest.raises(ValueError, match="loopback"):
        assert_local(Settings(_env_file=None, mysql_host=host), True)


@pytest.mark.parametrize("module, function", [(bootstrap, bootstrap.bootstrap), (seed_demo, seed_demo.seed)])
def test_no_confirmation_means_no_database_access(module, function, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Database engine must not be created without explicit confirmation")
    monkeypatch.setattr(module, "create_engine", forbidden)
    with pytest.raises(ValueError, match="confirm-local-demo"):
        function(Settings(_env_file=None), False)


def test_database_names_cannot_target_existing_business_databases():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, demo_db_name="production")


def test_password_special_characters_are_safely_encoded():
    settings = Settings(_env_file=None, app_db_password="p@ss:/?#%word")
    url = settings.database_url("app")
    assert url.password == "p@ss:/?#%word"
    assert "p@ss" not in str(url)


def test_unowned_existing_database_is_rejected_before_any_mutation(monkeypatch):
    class ExistingSchemas:
        def scalars(self):
            return ["analyst_demo"]

    class ReadOnlyConnection:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def execute(self, statement):
            assert str(statement).lstrip().startswith("SELECT")
            return ExistingSchemas()

        def exec_driver_sql(self, *args):
            pytest.fail("Unowned databases must never receive DDL or writes")

    class Engine:
        def connect(self):
            return ReadOnlyConnection()

        def dispose(self):
            pass

    monkeypatch.setattr(bootstrap, "create_engine", lambda *args, **kwargs: Engine())
    monkeypatch.setattr(bootstrap, "has_project_marker", lambda *args: False)
    settings = Settings(_env_file=None, mysql_admin_password="admin", app_db_password="app", demo_db_password="reader", demo_seed_password="seed")
    with pytest.raises(ValueError, match="unowned database"):
        bootstrap.bootstrap(settings, True)


@pytest.mark.parametrize("container_accounts", [False, True])
def test_bootstrap_grants_preserve_privileges_with_pymysql(monkeypatch, container_accounts):
    dbapi_connection = Connection(defer_connect=True)
    dbapi_connection.server_status = 0
    cursor = dbapi_connection.cursor()
    grants = []

    def check_driver_sql(statement, parameters=None):
        rendered = cursor.mogrify(statement, {} if parameters is None else parameters)
        if rendered.startswith("GRANT "):
            grants.append(rendered)

    engine = MagicMock()
    connection = engine.connect.return_value.__enter__.return_value
    connection.execute.return_value.scalars.return_value = []
    connection.execute.return_value.scalar_one.return_value = 0
    connection.exec_driver_sql.side_effect = check_driver_sql
    monkeypatch.setattr(bootstrap, "create_engine", lambda *args, **kwargs: engine)
    settings = Settings(_env_file=None, mysql_admin_password="admin", app_db_password="app",
                        demo_db_password="reader", demo_seed_password="seed")

    bootstrap.bootstrap(settings, True, container_accounts=container_accounts)

    host = "%" if container_accounts else "localhost"
    assert len(grants) == 7
    assert set(grants) == {
        f"GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, INDEX, REFERENCES ON analyst_app.* TO 'analyst_app_user'@'{host}'",
        f"GRANT SELECT, INSERT ON analyst_demo.* TO 'analyst_seed'@'{host}'",
        *(f"GRANT SELECT ON analyst_demo.{table} TO 'analyst_reader'@'{host}'"
          for table in ("categories", "customers", "products", "orders", "order_items")),
    }
    engine.dispose.assert_called_once()
