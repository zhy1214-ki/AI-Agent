import json

import httpx
import pytest
import sqlglot
from sqlglot import exp
from app.core.errors import AppError
from app.schemas.api import QueryResult
from app.services import qwen
from app.services.data_analysis import analyze_data
from app.services.sql_safety import validate_sql


def install_transport(monkeypatch, handler):
    attempts = []
    def transport(**kwargs):
        assert kwargs == {"retries": 0}
        def handle(request):
            attempts.append(request)
            return handler(request)
        return httpx.MockTransport(handle)
    monkeypatch.setattr(qwen.httpx, "HTTPTransport", transport)
    return attempts


def payload(content='{"answerable":true,"sql":"SELECT id FROM orders","explanation":"ok"}', reason="stop"):
    return {"choices": [{"finish_reason": reason, "message": {"content": content}}]}


def test_qwen_structured_output_and_business_prompt(monkeypatch, schema, settings):
    calls = install_transport(monkeypatch, lambda r: httpx.Response(200, json=payload()))
    result = qwen.generate_sql("sales", schema, settings)
    assert result.sql == "SELECT id FROM orders"
    assert len(calls) == 1
    assert b"paid" in calls[0].content and b"cancelled" in calls[0].content
    assert calls[0].url.path.endswith("/chat/completions")


@pytest.mark.parametrize("top_n", [3, 5])
def test_product_sales_topn_prompt_and_mock_response(monkeypatch, schema, settings, top_n):
    sql = (
        "SELECT p.id AS product_id,p.name AS product_name,"
        "SUM(i.quantity*i.unit_price) AS sales_amount "
        "FROM orders o JOIN order_items i ON i.order_id=o.id "
        "JOIN products p ON p.id=i.product_id "
        "WHERE o.status IN ('paid','completed') "
        "AND o.created_at>='2026-10-24' AND o.created_at<'2026-11-23' "
        "GROUP BY p.id,p.name ORDER BY sales_amount DESC,product_id ASC "
        f"LIMIT {top_n}"
    )
    response = json.dumps({"answerable": True, "sql": sql, "explanation": "mock ranking"})
    calls = install_transport(monkeypatch, lambda r: httpx.Response(200, json=payload(response)))
    question = f"统计2026年10月24日至11月22日销售额最高的{top_n}个商品，仅统计paid和completed订单"

    proposal = qwen.generate_sql(question, schema, settings)

    assert len(calls) == 1
    request = json.loads(calls[0].content)
    prompt = request["messages"][0]["content"]
    assert "For product sales TopN queries only" in prompt
    assert "products.id AS product_id" in prompt and "products.name AS product_name" in prompt
    assert "SUM(order_items.quantity * order_items.unit_price) AS sales_amount" in prompt
    assert "Group by products.id and products.name" in prompt
    assert "Order by sales_amount DESC, product_id ASC" in prompt
    assert "LIMIT the requested N" in prompt
    assert "Preserve the requested date range and valid order filters" in prompt
    assert request["messages"][1]["content"].endswith("QUESTION:\n" + question)
    assert request["response_format"] == {"type": "json_object"}
    assert proposal.sql == sql
    tree = sqlglot.parse_one(validate_sql(proposal.sql, schema), read="mysql")
    assert [item.alias_or_name for item in tree.expressions] == ["product_id", "product_name", "sales_amount"]
    assert {column.name for column in tree.args["group"].expressions} == {"id", "name"}
    order = tree.args["order"].expressions
    assert order[0].this.name == "sales_amount" and order[0].args.get("desc")
    assert order[1].this.name == "product_id" and not order[1].args.get("desc")
    assert int(tree.args["limit"].expression.this) == top_n
    output = analyze_data(QueryResult(columns=["product_id", "product_name", "sales_amount"], rows=[
        {"product_id": 2, "product_name": "mock A", "sales_amount": "10.00"},
        {"product_id": 9, "product_name": "mock B", "sales_amount": "10.00"},
    ], row_count=2), "ranking", top_n)
    assert output.column_types["product_id"] == "identifier"
    assert set(output.statistics) == {"sales_amount"}
    assert [row["product_id"] for row in output.result.rows] == [2, 9]


def test_ordinary_aggregate_response_is_not_forced_into_product_ranking(monkeypatch, schema, settings):
    sql = "SELECT COUNT(*) AS order_count,SUM(total_amount) AS sales_amount FROM orders WHERE status IN ('paid','completed')"
    response = json.dumps({"answerable": True, "sql": sql, "explanation": "mock aggregate"})
    calls = install_transport(monkeypatch, lambda r: httpx.Response(200, json=payload(response)))

    proposal = qwen.generate_sql("统计有效订单数量和销售总额", schema, settings)

    assert len(calls) == 1 and proposal.sql == sql
    prompt = json.loads(calls[0].content)["messages"][0]["content"]
    assert "For other query types, preserve their requested output columns, grouping and ordering" in prompt
    assert "do not force product identifiers or ranking rules" in prompt
    tree = sqlglot.parse_one(validate_sql(proposal.sql, schema), read="mysql")
    assert {table.name for table in tree.find_all(exp.Table)} == {"orders"}
    assert [item.alias_or_name for item in tree.expressions] == ["order_count", "sales_amount"]
    assert tree.args.get("group") is None and tree.args.get("order") is None


@pytest.mark.parametrize("sql", [
    "UPDATE products SET price=0",
    "SELECT * FROM analyst_app.analysis_records",
    "SELECT secret_column FROM products",
    "SELECT id FROM products; DROP TABLE products",
])
def test_ranking_mock_response_keeps_existing_sql_safety(monkeypatch, schema, settings, sql):
    response = json.dumps({"answerable": True, "sql": sql, "explanation": "unsafe mock"})
    calls = install_transport(monkeypatch, lambda r: httpx.Response(200, json=payload(response)))
    proposal = qwen.generate_sql("销售额Top5商品", schema, settings)

    with pytest.raises(AppError) as error:
        validate_sql(proposal.sql, schema)
    assert error.value.code == "SQL_NOT_ALLOWED" and len(calls) == 1


@pytest.mark.parametrize("status,code", [(401,"QWEN_AUTH_FAILED"),(403,"QWEN_AUTH_FAILED"),(429,"QWEN_UNAVAILABLE"),(500,"QWEN_UNAVAILABLE")])
def test_model_errors_are_redacted_and_not_retried(monkeypatch, schema, settings, status, code):
    calls = install_transport(monkeypatch, lambda r: httpx.Response(status, text="PRIVATE_RAW_PROVIDER_ERROR"))
    with pytest.raises(AppError) as e:
        qwen.generate_sql("sales", schema, settings)
    assert e.value.code == code and "PRIVATE" not in e.value.message
    assert len(calls) == 1


@pytest.mark.parametrize("failure,code", [(httpx.ReadTimeout,"QWEN_TIMEOUT"),(httpx.ConnectError,"QWEN_NETWORK_ERROR")])
def test_transport_failure_is_single_attempt(monkeypatch, schema, settings, failure, code):
    def handler(request):
        raise failure("PRIVATE_DETAILS", request=request)
    calls = install_transport(monkeypatch, handler)
    with pytest.raises(AppError) as e:
        qwen.generate_sql("sales", schema, settings)
    assert e.value.code == code and len(calls) == 1


@pytest.mark.parametrize("body", [
    payload("not json"), payload('{"answerable":true,"sql":"","explanation":""}'),
    payload('{"answerable":"yes","sql":"SELECT 1","explanation":""}'),
    payload('{"answerable":true,"sql":"SELECT 1","explanation":"","extra":"bad"}'),
    payload(reason="length"), {}, {"choices":[]},
])
def test_invalid_model_result_is_rejected(monkeypatch, schema, settings, body):
    install_transport(monkeypatch, lambda r: httpx.Response(200, json=body))
    with pytest.raises(AppError) as e:
        qwen.generate_sql("sales", schema, settings)
    assert e.value.code == "QWEN_INVALID_RESPONSE"


def test_missing_key_stops_before_client(monkeypatch, schema, settings):
    from pydantic import SecretStr
    settings.qwen_api_key = SecretStr("")
    monkeypatch.setattr(qwen.httpx, "Client", lambda **k: pytest.fail("Must not initialize client"))
    with pytest.raises(AppError) as e:
        qwen.generate_sql("sales", schema, settings)
    assert e.value.code == "QWEN_NOT_CONFIGURED"
