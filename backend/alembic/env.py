from alembic import context
from sqlalchemy import create_engine, pool

from app.core.config import get_settings
from app.models.records import Base

settings = get_settings()
target_metadata = Base.metadata

if context.is_offline_mode():
    context.configure(url=settings.database_url("app"), target_metadata=target_metadata, literal_binds=True, dialect_opts={"paramstyle": "named"})
    with context.begin_transaction():
        context.run_migrations()
else:
    if not settings.configured("app"):
        raise RuntimeError("APP_DB_PASSWORD is required. No database migration was attempted.")
    engine = create_engine(settings.database_url("app"), poolclass=pool.NullPool, connect_args={"connect_timeout": 3})
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()
