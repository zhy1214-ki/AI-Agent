"""Generate coherent e-commerce data relative to the initialization day."""
import argparse
import random
import sys
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from local_db import Settings, assert_local, has_project_marker
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError


def build_dataset(today: date):
    rng = random.Random(42)
    start = datetime.combine(today - timedelta(days=89), time(0))
    categories = [{"id": i + 1, "name": name} for i, name in enumerate(["数码电子", "家居生活", "运动户外", "食品饮料"])]
    catalog = [("无线降噪耳机", 1, "399.00"), ("智能手表", 1, "699.00"), ("便携音箱", 1, "259.00"), ("桌面氛围灯", 2, "129.00"), ("保温杯", 2, "89.00"), ("轻量跑鞋", 3, "329.00"), ("瑜伽垫", 3, "119.00"), ("冷萃咖啡礼盒", 4, "79.00")]
    products = [{"id": i + 1, "name": name, "category_id": category, "price": Decimal(price), "created_at": start - timedelta(days=30)} for i, (name, category, price) in enumerate(catalog)]
    customers = [{"id": i, "name": f"演示客户{i:03d}", "created_at": start - timedelta(days=rng.randint(1, 200))} for i in range(1, 81)]
    orders, items = [], []
    for day in range(90):
        for _ in range(rng.randint(5, 11) + day // 30):
            order_id = len(orders) + 1
            total = Decimal("0.00")
            for product in rng.sample(products, rng.randint(1, 3)):
                quantity = rng.randint(1, 3)
                total += product["price"] * quantity
                items.append({"id": len(items) + 1, "order_id": order_id, "product_id": product["id"], "quantity": quantity, "unit_price": product["price"]})
            orders.append({"id": order_id, "customer_id": rng.randint(1, 80), "total_amount": total, "status": rng.choices(["paid", "completed", "cancelled", "pending"], [35, 45, 12, 8])[0], "created_at": start + timedelta(days=day, hours=rng.randint(0, 23), minutes=rng.randint(0, 59))})
    return {"categories": categories, "customers": customers, "products": products, "orders": orders, "order_items": items}


def seed(settings: Settings, confirmed: bool):
    assert_local(settings, confirmed)
    if not settings.demo_seed_password.get_secret_value():
        raise ValueError("DEMO_SEED_PASSWORD is required.")
    engine = create_engine(settings.database_url("seed"), connect_args={"connect_timeout": 3})
    try:
        with engine.begin() as connection:
            if not has_project_marker(connection, "analyst_demo"):
                raise ValueError("Refusing to seed an unowned database. Run local bootstrap first.")
            # Seed once. Subsequent runs never clear, overwrite or append to existing data.
            for table in ("categories", "customers", "products", "orders", "order_items"):
                if connection.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar_one():
                    print("Demo data already exists; skipped without changes. Dates reflect the original seed day.")
                    return
            dataset = build_dataset(date.today())
            for table, rows in dataset.items():
                columns = list(rows[0])
                statement = text(f"INSERT INTO {table} ({','.join(columns)}) VALUES ({','.join(':' + column for column in columns)})")
                connection.execute(statement, rows)
        print(f"Seed complete: {len(dataset['orders'])} orders over 90 days. Cancelled/pending orders are excluded from sales.")
    finally:
        engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-local-demo", action="store_true")
    args = parser.parse_args()
    try:
        seed(Settings(), args.confirm_local_demo)
    except (ValueError, SQLAlchemyError) as exc:
        print(str(exc) if isinstance(exc, ValueError) else f"Seed failed ({type(exc).__name__}); no credentials are printed.", file=sys.stderr)
        sys.exit(1)
