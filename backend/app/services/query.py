"""Query privileges are proved on the same dedicated connection that executes SQL."""
import math
import re
from datetime import date, datetime
from decimal import Decimal
from time import perf_counter

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import AUTHORIZED_TABLES, Settings
from app.core.errors import AppError
from app.db.connection import database_connection
from app.schemas.api import QueryResult, SchemaResponse
from app.services.database import schema_from_connection
from app.services.sql_safety import validate_sql


def denied():
    return AppError(503, "READONLY_PERMISSION_UNVERIFIED", "无法确认专用账户仅具有批准的只读权限，已拒绝执行。")


def verify_readonly(connection, settings: Settings):
    if settings.demo_db_user != "analyst_reader" or settings.demo_db_user in {settings.app_db_user, settings.mysql_admin_user}:
        raise denied()
    row = connection.execute(text(
        "SELECT CURRENT_USER(), DATABASE(), CURRENT_ROLE(), @@GLOBAL.mandatory_roles, @@SESSION.sql_mode"
    )).one()
    account, database, active_roles, mandatory_roles, sql_mode = row
    if (account.split("@", 1)[0] != settings.demo_db_user or database != settings.demo_db_name
            or active_roles != "NONE" or mandatory_roles or "NO_BACKSLASH_ESCAPES" in sql_mode.split(",")):
        raise denied()
    covered = set()
    # This is a narrow grammar for server-generated SHOW GRANTS metadata, not model SQL.
    # All roles (even inactive), global SELECT, database-wide/column/proxy/dynamic grants,
    # partial revokes and WITH GRANT OPTION fail closed.
    for row in connection.execute(text("SHOW GRANTS FOR CURRENT_USER")):
        grant = row[0]
        if re.fullmatch(r"GRANT USAGE ON \*\.\* TO .+", grant) and " WITH " not in grant:
            continue
        match = re.fullmatch(r"GRANT SELECT ON [\x60]analyst_demo[\x60]\.[\x60]([a-z_]+)[\x60] TO .+", grant)
        if not match or " WITH " in grant or match[1] not in AUTHORIZED_TABLES:
            raise denied()
        covered.add(match[1])
    if covered != set(AUTHORIZED_TABLES):
        raise denied()
    types = connection.execute(text(
        "SELECT TABLE_NAME, TABLE_TYPE FROM information_schema.tables WHERE TABLE_SCHEMA=:database"
    ), {"database": settings.demo_db_name}).all()
    if any(kind != "BASE TABLE" for name, kind in types if name in AUTHORIZED_TABLES):
        raise denied()
    if not covered.issubset({name for name, kind in types}):
        raise denied()


def authorized_schema(settings: Settings) -> SchemaResponse:
    try:
        with database_connection(settings, "demo") as connection:
            verify_readonly(connection, settings)
            return schema_from_connection(connection, settings)
    except AppError:
        raise
    except SQLAlchemyError:
        raise denied() from None


def json_cell(value):
    if isinstance(value, Decimal):
        # Exact money values remain strings; no fabricated rounding or NaN JSON.
        return str(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise AppError(422, "QUERY_RESULT_UNSUPPORTED", "查询结果包含不支持的数据类型。")


def execute_query(sql: str, settings: Settings) -> tuple[str, QueryResult, int]:
    try:
        with database_connection(settings, "demo") as connection:
            verify_readonly(connection, settings)
            schema = schema_from_connection(connection, settings)
            safe_sql = validate_sql(sql, schema, settings.query_max_rows)
            connection.execute(text("SET SESSION MAX_EXECUTION_TIME = " + str(settings.query_timeout_ms)))
            connection.execute(text("SET SESSION TRANSACTION READ ONLY"))
            connection.commit()
            start = perf_counter()
            try:
                result = connection.exec_driver_sql(safe_sql)
                columns = list(result.keys())
                if len(columns) != len(set(columns)):
                    raise AppError(422, "DUPLICATE_RESULT_COLUMNS", "查询结果列名重复，请明确指定别名。")
                rows = result.fetchmany(settings.query_max_rows + 1)
                if len(rows) > settings.query_max_rows:
                    raise AppError(422, "QUERY_ROW_LIMIT", "查询结果超过行数限制。")
                values = [dict(zip(columns, (json_cell(v) for v in row))) for row in rows]
                if sum(len(str(v)) for row in values for v in row.values()) > settings.query_max_result_chars:
                    raise AppError(422, "QUERY_RESULT_TOO_LARGE", "查询结果超出大小限制。")
                return safe_sql, QueryResult(columns=columns, rows=values, row_count=len(values)), round((perf_counter() - start) * 1000)
            finally:
                connection.rollback()
    except AppError:
        raise
    except SQLAlchemyError as exc:
        code = getattr(exc.orig, "args", (None,))[0]
        if code in (3024, 1317, 2013, 2006):
            raise AppError(504, "QUERY_TIMEOUT", "只读查询超时或连接中断，未自动重试。") from None
        raise AppError(503, "QUERY_FAILED", "只读查询失败，未自动重试。") from None
