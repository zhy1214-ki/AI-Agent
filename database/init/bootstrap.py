"""Non-destructive local-only setup. Run separately; API never provisions databases."""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from local_db import PROJECT_MARKER, Settings, assert_local, has_project_marker
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError


def bootstrap(settings: Settings, confirmed: bool, container_accounts: bool = False):
    assert_local(settings, confirmed)
    secrets = [settings.mysql_admin_password, settings.app_db_password, settings.demo_db_password, settings.demo_seed_password]
    if any(not secret.get_secret_value() for secret in secrets):
        raise ValueError("MYSQL_ADMIN_PASSWORD, APP_DB_PASSWORD, DEMO_DB_PASSWORD and DEMO_SEED_PASSWORD are required.")
    if len({secret.get_secret_value() for secret in secrets}) != 4:
        raise ValueError("Use four different passwords for administrator, app, reader and seed accounts.")
    engine = create_engine(settings.database_url("admin"), connect_args={"connect_timeout": 3}, isolation_level="AUTOCOMMIT")
    account_host = "%" if container_accounts else "localhost"
    try:
        with engine.connect() as connection:
            existing = set(connection.execute(text(
                "SELECT schema_name FROM information_schema.schemata WHERE schema_name IN ('analyst_app','analyst_demo')"
            )).scalars())
            for database in existing:
                if not has_project_marker(connection, database):
                    raise ValueError(f"Refusing to modify existing unowned database: {database}")
            # Never adopt or change a pre-existing user's password/permissions.
            accounts = [settings.app_db_user, settings.demo_db_user, settings.demo_seed_user]
            for account in accounts:
                exists = connection.execute(text("SELECT COUNT(*) FROM mysql.user WHERE User=:name"), {"name": account}).scalar_one()
                if exists and len(existing) != 2:
                    raise ValueError(f"Dedicated account already exists; manual review required: {account}")
            for database in ("analyst_app", "analyst_demo"):
                connection.exec_driver_sql(f"CREATE DATABASE IF NOT EXISTS `{database}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
                connection.exec_driver_sql(f"CREATE TABLE IF NOT EXISTS `{database}`._analyst_project (id INT PRIMARY KEY, project VARCHAR(80) NOT NULL)")
                connection.execute(text(f"INSERT IGNORE INTO `{database}`._analyst_project VALUES (1,:project)"), {"project": PROJECT_MARKER})
            connection.exec_driver_sql("USE analyst_demo")
            for statement in Path(__file__).with_name("demo_schema.sql").read_text(encoding="utf-8").split(";"):
                if statement.strip():
                    connection.exec_driver_sql(statement)
            for user, password in zip(accounts, secrets[1:]):
                exists = connection.execute(text("SELECT COUNT(*) FROM mysql.user WHERE User=:name AND Host=:host"), {"name": user, "host": account_host}).scalar_one()
                if not exists:
                    connection.exec_driver_sql("CREATE USER %s@%s IDENTIFIED BY %s", (user, account_host, password.get_secret_value()))
            connection.exec_driver_sql("GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, INDEX, REFERENCES ON analyst_app.* TO %s@%s", ("analyst_app_user", account_host))
            for table in ("categories", "customers", "products", "orders", "order_items"):
                connection.exec_driver_sql(f"GRANT SELECT ON analyst_demo.{table} TO %s@%s", ("analyst_reader", account_host))
            connection.exec_driver_sql("GRANT SELECT, INSERT ON analyst_demo.* TO %s@%s", ("analyst_seed", account_host))
        print("Local databases and dedicated accounts are ready. Next: Alembic upgrade, then seed.")
    finally:
        engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-local-demo", action="store_true")
    parser.add_argument("--container-accounts", action="store_true", help="Create dedicated accounts usable inside the isolated Docker Compose network.")
    args = parser.parse_args()
    try:
        bootstrap(Settings(), args.confirm_local_demo, args.container_accounts)
    except (ValueError, SQLAlchemyError) as exc:
        print(str(exc) if isinstance(exc, ValueError) else f"Setup failed ({type(exc).__name__}); no credentials are printed.", file=sys.stderr)
        sys.exit(1)
