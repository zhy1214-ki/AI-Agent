from datetime import datetime, timezone

from sqlalchemy import inspect, text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import AUTHORIZED_TABLES, AUTHORIZED_COLUMNS, Settings
from app.db.connection import database_connection
from app.schemas.api import ColumnInfo, DatabaseStatus, SchemaResponse, TableInfo


def read_status(settings: Settings) -> DatabaseStatus:
    result = DatabaseStatus(
        database_name=settings.demo_db_name,
        status="not_configured", checked_at=datetime.now(timezone.utc),
        message="尚未配置只读数据源凭证。",
    )
    if not settings.configured("demo"):
        return result
    try:
        with database_connection(settings, "demo") as connection:
            connection.execute(text("SELECT 1"))
            visible = inspect(connection).get_table_names()
        result.status = "connected"
        result.table_count = len(set(visible).intersection(AUTHORIZED_TABLES))
        result.message = "只读数据源连接正常。"
    except SQLAlchemyError:
        result.status = "unavailable"
        result.message = "无法连接数据源，请检查 MySQL 服务、凭证和授权。"
    return result


def schema_from_connection(connection, settings: Settings) -> SchemaResponse:
    tables = []
    inspector = inspect(connection)
    visible = set(inspector.get_table_names())
    for name in AUTHORIZED_TABLES:
        if name not in visible:
            continue
        primary_keys = set(inspector.get_pk_constraint(name)["constrained_columns"])
        tables.append(TableInfo(
            name=name, comment=inspector.get_table_comment(name).get("text") or "",
            columns=[ColumnInfo(
                name=column["name"], data_type=str(column["type"]),
                primary_key=column["name"] in primary_keys,
                nullable=column["nullable"], comment=column.get("comment") or "",
            ) for column in inspector.get_columns(name) if column["name"] in AUTHORIZED_COLUMNS[name]],
        ))
    return SchemaResponse(database_name=settings.demo_db_name, tables=tables)


def read_schema(settings: Settings) -> SchemaResponse:
    with database_connection(settings, "demo") as connection:
        return schema_from_connection(connection, settings)
