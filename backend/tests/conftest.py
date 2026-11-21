import socket
from threading import local
import pytest
from app.core.config import Settings
from app.schemas.api import ColumnInfo, TableInfo, SchemaResponse


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    original_connect, original_pair = socket.socket.connect, socket.socketpair
    context = local()
    def internal_pair(*args, **kwargs):
        context.socketpair = True
        try:
            return original_pair(*args, **kwargs)
        finally:
            context.socketpair = False
    def blocked(sock, *args, **kwargs):
        # Windows asyncio implements its internal wake-up pipe with socketpair.
        # Only that stdlib operation can connect; DB/HTTP calls remain forbidden.
        if getattr(context, "socketpair", False):
            return original_connect(sock, *args, **kwargs)
        raise AssertionError("Offline tests must not access network or real databases")
    monkeypatch.setattr(socket, "socketpair", internal_pair)
    monkeypatch.setattr(socket.socket, "connect", blocked)


@pytest.fixture
def settings():
    return Settings(_env_file=None, qwen_api_key="fictional-test-key",
                    app_db_password="fixture-app", demo_db_password="fixture-reader")


@pytest.fixture
def schema():
    fields = {
        "categories": {"id": "INT", "name": "VARCHAR"},
        "customers": {"id": "INT", "name": "VARCHAR", "created_at": "DATETIME"},
        "products": {"id": "INT", "name": "VARCHAR", "category_id": "INT", "price": "DECIMAL"},
        "orders": {"id": "INT", "customer_id": "INT", "total_amount": "DECIMAL", "status": "VARCHAR", "created_at": "DATETIME"},
        "order_items": {"id": "INT", "order_id": "INT", "product_id": "INT", "quantity": "INT", "unit_price": "DECIMAL"},
    }
    return SchemaResponse(database_name="analyst_demo", tables=[
        TableInfo(name=table, comment="", columns=[
            ColumnInfo(name=name, data_type=kind, primary_key=name=="id", nullable=False, comment="")
            for name, kind in columns.items()
        ]) for table, columns in fields.items()
    ])
