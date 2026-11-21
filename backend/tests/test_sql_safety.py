import pytest
import sqlglot
from app.core.errors import AppError
from app.services.sql_safety import validate_sql


@pytest.mark.parametrize("sql", [
    "SELECT * FROM orders",
    "SELECT COUNT(*) AS count FROM orders",
    "SELECT p.name,SUM(i.quantity*i.unit_price) AS sales FROM products p JOIN order_items i ON i.product_id=p.id GROUP BY p.name ORDER BY sales DESC LIMIT 5",
    "SELECT DATE(created_at) AS day,SUM(total_amount) AS sales FROM orders WHERE status IN ('paid','completed') AND created_at>=CURDATE()-INTERVAL 29 DAY AND created_at<CURDATE()+INTERVAL 1 DAY GROUP BY DATE(created_at)",
    "SELECT id FROM orders WHERE id IN (SELECT order_id FROM order_items WHERE quantity>1)",
    "SELECT o.id FROM orders o WHERE EXISTS(SELECT 1 FROM order_items i WHERE i.order_id=o.id)",
    "WITH totals AS (SELECT customer_id,SUM(total_amount) AS total FROM orders GROUP BY customer_id) SELECT customer_id,total FROM totals ORDER BY total DESC",
    "SELECT ROUND(AVG(total_amount),2),CAST(MAX(total_amount) AS DECIMAL(12,2)) FROM orders",
    "SELECT CASE WHEN status='paid' THEN total_amount ELSE 0 END AS amount FROM orders",
    "SELECT id FROM analyst_demo.orders LIMIT 999999",
])
def test_allowed_mysql_queries(sql, schema):
    safe = validate_sql(sql, schema, 20)
    tree = sqlglot.parse_one(safe, read="mysql")
    assert int(tree.args["limit"].expression.this) <= 20
    assert ";" not in safe


@pytest.mark.parametrize("sql", [
    "INSERT INTO orders VALUES(1)", "UPDATE orders SET status='paid'",
    "DELETE FROM orders", "DROP TABLE orders", "ALTER TABLE orders ADD x INT",
    "TRUNCATE TABLE orders", "CALL unsafe_proc()", "SELECT id FROM orders; SELECT 2",
    "SELECT id INTO OUTFILE '/tmp/leak' FROM orders",
    "SELECT id INTO DUMPFILE '/tmp/leak' FROM orders", "SELECT id INTO @x FROM orders",
    "SELECT SLEEP(10)", "SELECT BENCHMARK(1000000,1)", "SELECT LOAD_FILE('/etc/passwd')",
    "SELECT CURRENT_USER()", "SELECT @@version", "SELECT @x:=1", "SELECT custom_udf(id) FROM orders",
    "SELECT * FROM analyst_app.analysis_records", "SELECT * FROM mysql.user",
    "SELECT * FROM unknown_table", "SELECT secret_column FROM orders",
    "SELECT p.secret FROM products p JOIN orders o ON o.id=p.id",
    "SELECT id FROM orders WHERE id IN (SELECT id FROM mysql.user)",
    "WITH x AS (SELECT * FROM mysql.user) SELECT * FROM x",
    "WITH RECURSIVE x AS (SELECT 1 UNION ALL SELECT 2) SELECT * FROM x",
    "SELECT id FROM orders FOR UPDATE", "SELECT id FROM orders LOCK IN SHARE MODE",
    "SELECT id FROM orders UNION SELECT id FROM products",
    "SELECT /*+ MAX_EXECUTION_TIME(999999) */ id FROM orders",
    "SELECT /* comment */ id FROM orders",
    "SELECT id FROM orders LIMIT @n", "SELECT id FROM orders LIMIT -1",
    "SELECT o.id FROM orders o CROSS JOIN products p",
    "SELECT ROW_NUMBER() OVER() FROM orders",
    "SELECT * FROM orders o JOIN products p",
])
def test_unsafe_or_unknown_sql_fails_closed(sql, schema):
    with pytest.raises(AppError) as e:
        validate_sql(sql, schema)
    assert e.value.code == "SQL_NOT_ALLOWED"


def test_unknown_schema_is_rejected(schema):
    schema.database_name = "other"
    with pytest.raises(AppError):
        validate_sql("SELECT * FROM orders", schema)


def test_new_physical_columns_are_not_implicitly_authorized(schema):
    from app.schemas.api import ColumnInfo
    orders=next(t for t in schema.tables if t.name=="orders")
    orders.columns.append(ColumnInfo(name="unexpected_private_field",data_type="VARCHAR",primary_key=False,nullable=True,comment=""))
    safe=validate_sql("SELECT * FROM orders",schema)
    assert "unexpected_private_field" not in safe
    with pytest.raises(AppError):
        validate_sql("SELECT unexpected_private_field FROM orders",schema)
