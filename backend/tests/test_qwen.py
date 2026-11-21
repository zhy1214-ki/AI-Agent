import httpx
import pytest
from app.core.errors import AppError
from app.services import qwen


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
