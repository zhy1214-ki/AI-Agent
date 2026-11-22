from contextlib import contextmanager
from datetime import datetime
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api import routes
from app.core.config import Settings, get_settings
from app.main import create_app
from app.models.records import AnalysisRecord, Base, ChatSession


@pytest.fixture
def client():
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(_env_file=None, app_db_password="", demo_db_password="")
    with TestClient(app) as test_client:
        yield test_client


def test_health_and_openapi_without_database(client):
    assert client.get("/api/health").json()["ai_enabled"] is False
    paths = client.get("/openapi.json").json()["paths"]
    assert {"/api/health", "/api/database/status", "/api/database/schema", "/api/analyze", "/api/history", "/api/history/{analysis_id}"} <= set(paths)


def test_analyze_unconfigured_is_safely_rejected(client):
    response = client.post("/api/analyze", json={"request_id":str(uuid4()),"question":"分析销售额"})
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "DATABASE_NOT_CONFIGURED"


@pytest.mark.parametrize("body", [{}, {"question": "  "}, {"question": "x" * 2001}, {"question": "sales", "session_id": "invalid"}, {"question": "sales", "sql": "DELETE FROM orders"}])
def test_analyze_rejects_invalid_inputs(client, body):
    response = client.post("/api/analyze", json={**body,"request_id":str(uuid4())})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert "DELETE" not in response.text


def test_unconfigured_status_is_truthful_and_has_no_credentials(client):
    response = client.get("/api/database/status")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "not_configured"
    assert data["table_count"] is None
    assert set(data) == {"database_type", "database_name", "status", "table_count", "checked_at", "message"}


@pytest.mark.parametrize("path", ["/api/database/schema", "/api/history", f"/api/history/{uuid4()}"])
def test_missing_credentials_have_uniform_503(client, path):
    response = client.get(path)
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "DATABASE_NOT_CONFIGURED"


def test_database_failure_does_not_leak_driver_error(client, monkeypatch, caplog):
    def failure(*args):
        raise OperationalError("mysql://root:SECRET@localhost", {}, Exception("API_KEY_SECRET"))
    monkeypatch.setattr(routes, "read_schema", failure)
    response = client.get("/api/database/schema")
    assert response.status_code == 503
    assert "SECRET" not in response.text + caplog.text


def test_history_uses_saved_snapshot_search_and_order(client, monkeypatch):
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    ids = [str(uuid4()), str(uuid4())]
    with Session(engine) as session:
        for index, title in enumerate(["100% 销售", "1000 销售"]):
            session_id = str(uuid4())
            session.add(ChatSession(id=session_id, title=title))
            session.flush()
            session.add(AnalysisRecord(id=ids[index], session_id=session_id, question=title, generated_sql="SELECT 42 AS value", analysis_result={"summary": "已保存摘要", "metrics": []}, chart_config=None, query_result={"columns": ["value"], "rows": [{"value": 42}], "row_count": 1}, execution_status="success", execution_time_ms=8, created_at=datetime(2026, 1, index + 1)))
        session.commit()

    @contextmanager
    def connection(*args):
        with engine.connect() as conn:
            yield conn
    monkeypatch.setattr(routes, "database_connection", connection)
    all_reports = client.get("/api/history").json()["items"]
    assert [item["analysis_id"] for item in all_reports] == ids[::-1]
    matches = client.get("/api/history", params={"search": "100%"}).json()["items"]
    assert len(matches) == 1 and matches[0]["analysis_id"] == ids[0]
    detail = client.get(f"/api/history/{ids[0]}").json()
    assert detail["query_result"]["rows"] == [{"value": 42}]
    assert detail["summary"] == "已保存摘要"
    assert detail["created_at"].endswith("Z")
    assert client.get(f"/api/history/{uuid4()}").status_code == 404
    engine.dispose()


@pytest.mark.parametrize("path", ["/api/history?limit=101", "/api/history/not-a-uuid", "/api/history?search=" + "x" * 201])
def test_history_parameter_validation(client, path):
    assert client.get(path).status_code == 422


def test_cors_is_local_only(client):
    headers = {"Origin": "http://localhost:5174", "Access-Control-Request-Method": "POST"}
    assert client.options("/api/analyze", headers=headers).headers["access-control-allow-origin"] == "http://localhost:5174"
    for origin in ["http://localhost:5173", "https://untrusted.example"]:
        headers["Origin"] = origin
        assert "access-control-allow-origin" not in client.options("/api/analyze", headers=headers).headers


@pytest.mark.parametrize("rid", [None,"invalid",123])
def test_request_id_is_required_uuid(client,rid):
    response=client.post("/api/analyze",json={"question":"sales","request_id":rid})
    assert response.status_code==422


def test_stage2_status_and_response_contract(client,monkeypatch):
    from app.schemas.api import AnalysisResponse,QueryResult
    from datetime import timezone
    result=AnalysisResponse(analysis_id=str(uuid4()),request_id=str(uuid4()),question="sales",
        generated_sql="",summary="",metrics=[],chart_config=None,
        query_result=QueryResult(columns=[],rows=[],row_count=0),execution_time_ms=0,
        status="processing",created_at=datetime.now(timezone.utc))
    monkeypatch.setattr(routes.AnalysisService,"run",lambda self,request:result)
    monkeypatch.setattr(routes.AnalysisService,"read",lambda self,rid:result)
    response=client.post("/api/analyze",json={"request_id":result.request_id,"question":"sales"})
    assert response.status_code==202
    assert {"analysis_id","request_id","question","generated_sql","columns","rows","row_count","status","error"}<=set(response.json())
    assert client.get("/api/analysis-requests/"+result.request_id).status_code==200
    assert client.get("/api/analysis-requests/not-uuid").status_code==422
    assert client.get("/api/health").json()["stage"]==3


@pytest.mark.parametrize("status",["processing","failed","interrupted","partial"])
def test_old_cached_non_success_is_not_reported_as_complete(status):
    from app.schemas.api import AnalysisResponse
    from datetime import timezone
    response=AnalysisResponse(
        analysis_id=str(uuid4()),question="old report",generated_sql="",summary="",
        metrics=[],chart_config=None,query_result={"columns":[],"rows":[],"row_count":0},
        execution_time_ms=0,status=status,created_at=datetime.now(timezone.utc))
    assert response.is_complete is False
