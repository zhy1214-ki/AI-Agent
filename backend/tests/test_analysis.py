from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
from contextlib import contextmanager
from datetime import timedelta
from threading import Barrier, Event
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, event, select, update
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models.records import Base, AnalysisRequestRecord, AnalysisRecord, ChatSession, utc_now
from app.schemas.api import AnalyzeRequest, QueryResult
from app.services import analysis
from app.agent import workflow
from app.services.analysis import AnalysisService
from app.services.qwen import SQLProposal


@pytest.fixture
def runtime(tmp_path, monkeypatch, settings, schema):
    engine = create_engine("sqlite:///" + (tmp_path / "stage2-only.sqlite").as_posix(),
                           connect_args={"check_same_thread":False,"timeout":10})
    Base.metadata.create_all(engine)
    @contextmanager
    def connect(settings,role):
        assert role == "app"
        with engine.connect() as connection:
            yield connection
    monkeypatch.setattr(analysis,"database_connection",connect)
    counts={"model":0,"query":0}
    def model(*args):
        counts["model"]+=1
        return SQLProposal(answerable=True,sql="SELECT id FROM orders",explanation="ok")
    def execute(*args):
        counts["query"]+=1
        return "SELECT id FROM analyst_demo.orders LIMIT 200",QueryResult(columns=["id"],rows=[{"id":42}],row_count=1),7
    monkeypatch.setattr(workflow.query,"authorized_schema",lambda s:schema)
    monkeypatch.setattr(workflow.qwen,"generate_sql",model)
    monkeypatch.setattr(workflow.query,"execute_query",execute)
    yield AnalysisService(settings),engine,counts,model
    engine.dispose()


def request(**kwargs):
    return AnalyzeRequest(request_id=uuid4(),question="sales",**kwargs)


def test_result_cache_and_history_are_persistent(runtime,settings):
    service,engine,counts,_=runtime; req=request()
    result=service.run(req)
    assert result.status=="success" and result.columns==["id"] and result.rows==[{"id":42}]
    assert result.request_id==str(req.request_id) and len(result.result_sets)==1
    assert AnalysisService(settings).run(req)==result
    with Session(engine) as session:
        assert len(session.scalars(select(AnalysisRecord)).all())==1
        assert len(session.scalars(select(ChatSession)).all())==1
    assert counts=={"model":1,"query":1}


def test_concurrent_first_insert_has_one_durable_owner(runtime,monkeypatch):
    service,engine,counts,model=runtime; req=request()
    inserted=Barrier(2); started=Event(); release=Event()
    @event.listens_for(engine,"before_cursor_execute")
    def race(conn,cursor,statement,parameters,context,many):
        if statement.startswith("INSERT INTO analysis_requests"):
            inserted.wait(timeout=5)
    def blocked(*args):
        started.set()
        assert release.wait(5)
        return model(*args)
    monkeypatch.setattr(workflow.qwen,"generate_sql",blocked)
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures=[pool.submit(service.run,req) for _ in range(2)]
        assert started.wait(5)
        done,_=wait(futures,timeout=5,return_when=FIRST_COMPLETED)
        assert len(done)==1
        assert next(iter(done)).result().status=="processing"
        release.set()
        results=[f.result(timeout=5) for f in futures]
    assert sorted(r.status for r in results)==["processing","success"]
    assert counts=={"model":1,"query":1}


def test_same_id_different_content_is_conflict(runtime):
    service,_,counts,_=runtime;req=request();service.run(req)
    with pytest.raises(AppError) as e:
        service.run(req.model_copy(update={"question":"another question"}))
    assert e.value.code=="REQUEST_ID_CONFLICT" and counts["model"]==1


def test_failed_model_is_cached_without_retry(runtime,monkeypatch):
    service,_,counts,_=runtime;req=request()
    def fail(*args):
        counts["model"]+=1
        raise AppError(504,"QWEN_TIMEOUT","safe timeout")
    monkeypatch.setattr(workflow.qwen,"generate_sql",fail)
    response=service.run(req)
    assert response.status=="failed" and response.error.code=="QWEN_TIMEOUT"
    assert service.run(req)==response
    assert counts=={"model":1,"query":0}


def test_invalid_sql_never_reaches_executor(runtime,monkeypatch):
    service,_,counts,_=runtime
    monkeypatch.setattr(workflow.qwen,"generate_sql",lambda *a:SQLProposal(answerable=True,sql="DELETE FROM orders",explanation="bad"))
    result=service.run(request())
    assert result.status=="failed" and result.error.code=="SQL_NOT_ALLOWED" and counts["query"]==0


def test_unknown_question_is_explicit(runtime,monkeypatch):
    service,_,counts,_=runtime
    monkeypatch.setattr(workflow.qwen,"generate_sql",lambda *a:SQLProposal(answerable=False,sql="",explanation="unsupported"))
    result=service.run(request())
    assert result.error.code=="QUESTION_UNSUPPORTED" and counts["query"]==0


def test_no_permissions_stops_before_model(runtime,monkeypatch):
    service,_,counts,_=runtime
    def deny(*a):raise AppError(503,"READONLY_PERMISSION_UNVERIFIED","denied")
    monkeypatch.setattr(workflow.query,"authorized_schema",deny)
    assert service.run(request()).error.code=="READONLY_PERMISSION_UNVERIFIED"
    assert counts=={"model":0,"query":0}


def test_restart_reconciles_expired_owner_without_reexecution(runtime,settings):
    service,engine,counts,_=runtime;req=request();rid=str(req.request_id)
    with Session(engine) as session:
        session.add(AnalysisRequestRecord(request_id=rid,analysis_id=str(uuid4()),question=req.question,
                    status="processing",lease_until=utc_now()-timedelta(seconds=1),created_at=utc_now()))
        session.commit()
    recovered=AnalysisService(settings).run(req)
    assert recovered.status=="interrupted" and recovered.error.code=="ANALYSIS_INTERRUPTED"
    assert AnalysisService(settings).read(rid)==recovered
    assert counts=={"model":0,"query":0}


def test_late_worker_cannot_publish_after_lease_expires(runtime,monkeypatch):
    service,engine,counts,model=runtime;req=request()
    def expired(*args):
        with Session(engine) as session:
            session.execute(update(AnalysisRequestRecord).values(lease_until=utc_now()-timedelta(seconds=1)))
            session.commit()
        return model(*args)
    monkeypatch.setattr(workflow.qwen,"generate_sql",expired)
    result=service.run(req)
    assert result.status=="interrupted" and counts["query"]==0


def test_history_write_failure_rolls_back_terminal_cache(runtime):
    service,engine,_,_=runtime;req=request()
    @event.listens_for(engine,"before_cursor_execute")
    def failure(conn,cursor,statement,parameters,context,many):
        if statement.startswith("INSERT INTO analysis_records"):raise RuntimeError("test transaction abort")
    with pytest.raises(RuntimeError):service.run(req)
    with Session(engine) as session:
        r=session.get(AnalysisRequestRecord,str(req.request_id))
        assert r.status=="processing" and r.response is None
        assert session.scalars(select(ChatSession)).all()==[]
        assert session.scalars(select(AnalysisRecord)).all()==[]


def test_status_get_never_starts_new_work(runtime):
    service,_,counts,_=runtime
    with pytest.raises(AppError) as e:service.read(str(uuid4()))
    assert e.value.code=="REQUEST_NOT_FOUND" and counts=={"model":0,"query":0}


def test_missing_model_key_is_explicit_without_claim(runtime,settings):
    from pydantic import SecretStr
    service,engine,counts,_=runtime; settings.qwen_api_key=SecretStr("")
    with pytest.raises(AppError) as e:service.run(request())
    assert e.value.code=="QWEN_NOT_CONFIGURED"
    with Session(engine) as session:
        assert session.scalars(select(AnalysisRequestRecord)).all()==[]
    assert counts=={"model":0,"query":0}


def test_query_timeout_is_terminal_and_not_replayed(runtime,monkeypatch):
    service,_,counts,_=runtime;req=request()
    def fail(*args):
        counts["query"]+=1
        raise AppError(504,"QUERY_TIMEOUT","safe timeout")
    monkeypatch.setattr(workflow.query,"execute_query",fail)
    response=service.run(req)
    assert response.status=="failed" and response.error.code=="QUERY_TIMEOUT"
    assert service.run(req)==response and counts=={"model":1,"query":1}


def test_api_analysis_to_history_offline_pipeline(runtime,settings,monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import create_app
    from app.core.config import get_settings
    from app.api import routes
    service,engine,counts,_=runtime
    monkeypatch.setattr(routes,"database_connection",analysis.database_connection)
    app=create_app()
    app.dependency_overrides[get_settings]=lambda:settings
    req=request()
    with TestClient(app) as client:
        body={"request_id":str(req.request_id),"question":req.question}
        result=client.post("/api/analyze",json=body)
        assert result.status_code==200 and result.json()["status"]=="success"
        saved=result.json()
        assert client.post("/api/analyze",json=body).json()==saved
        assert client.get("/api/analysis-requests/"+body["request_id"]).json()==saved
        history=client.get("/api/history").json()["items"]
        assert len(history)==1 and history[0]["analysis_id"]==saved["analysis_id"]
        detail=client.get("/api/history/"+saved["analysis_id"]).json()
        assert detail["rows"]==[{"id":42}] and detail["columns"]==["id"]
    assert counts=={"model":1,"query":1}


def test_two_query_task_cache_is_one_logical_request(runtime,settings):
    service,engine,counts,_=runtime
    req=AnalyzeRequest(request_id=uuid4(),question="最近30天趋势和Top5商品")
    response=service.run(req)
    assert response.status=="success" and response.is_complete
    assert len(response.analysis_sections)==response.completed_queries==response.planned_queries==2
    assert response.execution_time_ms==7 and response.total_execution_time_ms==14
    assert AnalysisService(settings).run(req)==response and counts=={"model":2,"query":2}
    with Session(engine) as session:
        saved=session.scalars(select(AnalysisRecord)).one()
        assert len(saved.analysis_result["analysis_sections"])==2


def test_partial_report_and_error_are_cached_in_history(runtime,monkeypatch):
    service,engine,counts,_=runtime
    original=workflow.query.execute_query
    def fail_second(*args):
        if counts["query"]==1:
            counts["query"]+=1
            raise AppError(504,"QUERY_TIMEOUT","safe failure")
        return original(*args)
    monkeypatch.setattr(workflow.query,"execute_query",fail_second)
    req=AnalyzeRequest(request_id=uuid4(),question="趋势和Top5商品")
    response=service.run(req)
    assert response.status=="partial" and not response.is_complete
    assert response.completed_queries==1 and response.planned_queries==2
    assert response.error.stage=="execute_query"
    assert service.run(req)==response and counts=={"model":2,"query":2}
    with Session(engine) as session:
        record=session.scalars(select(AnalysisRecord)).one()
        assert record.execution_status=="partial"
        assert record.analysis_result["error"]["stage"]=="execute_query"
        assert record.analysis_result["is_complete"] is False


def test_concurrent_two_query_request_is_executed_only_once(runtime,monkeypatch):
    service,engine,counts,model=runtime
    req=AnalyzeRequest(request_id=uuid4(),question="趋势和Top5商品")
    started=Event();release=Event()
    def pause_first(*args):
        started.set()
        assert release.wait(5)
        return model(*args)
    monkeypatch.setattr(workflow.qwen,"generate_sql",pause_first)
    with ThreadPoolExecutor(max_workers=2) as pool:
        owner=pool.submit(service.run,req)
        assert started.wait(5)
        duplicate=pool.submit(service.run,req).result(timeout=5)
        assert duplicate.status=="processing"
        release.set()
        result=owner.result(timeout=5)
    assert result.status=="success" and counts=={"model":2,"query":2}
    assert service.run(req)==result and counts=={"model":2,"query":2}


def test_partial_api_and_saved_history_never_hide_incompleteness(runtime,settings,monkeypatch):
    from fastapi.testclient import TestClient
    from app.api import routes
    from app.core.config import get_settings
    from app.main import create_app
    service,engine,counts,_=runtime
    original=workflow.query.execute_query
    def fail_second(*args):
        if counts["query"]==1:
            counts["query"]+=1
            raise AppError(504,"QUERY_TIMEOUT","safe failure")
        return original(*args)
    monkeypatch.setattr(workflow.query,"execute_query",fail_second)
    monkeypatch.setattr(routes,"database_connection",analysis.database_connection)
    app=create_app();app.dependency_overrides[get_settings]=lambda:settings
    body={"request_id":str(uuid4()),"question":"趋势和Top5商品"}
    with TestClient(app) as client:
        response=client.post("/api/analyze",json=body).json()
        assert response["status"]=="partial" and response["is_complete"] is False
        assert response["analysis_sections"][0]["status"]=="success"
        assert response["analysis_sections"][1]["error"]["stage"]=="execute_query"
        assert client.get("/api/analysis-requests/"+body["request_id"]).json()==response
        assert client.get("/api/history/"+response["analysis_id"]).json()==response
        item=client.get("/api/history").json()["items"][0]
        assert item["status"]=="partial" and item["is_complete"] is False
        assert client.post("/api/analyze",json=body).json()==response
    assert counts=={"model":2,"query":2}
