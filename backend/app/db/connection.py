from contextlib import contextmanager
from typing import Literal

from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

from app.core.config import Settings
from app.core.errors import AppError


@contextmanager
def database_connection(settings: Settings, role: Literal["app", "demo"]):
    if not settings.configured(role):
        raise AppError(503, "DATABASE_NOT_CONFIGURED", "尚未配置数据库凭证，请按运行文档配置 backend/.env。")
    engine = create_engine(
        settings.database_url(role), poolclass=NullPool,
        connect_args={"connect_timeout": 3, "read_timeout": 5, "write_timeout": 5},
    )
    try:
        with engine.connect() as connection:
            yield connection
    finally:
        engine.dispose()
