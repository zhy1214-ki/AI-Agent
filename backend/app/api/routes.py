from datetime import timezone
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.db.connection import database_connection
from app.models.records import AnalysisRecord, ChatSession
from app.schemas.api import (
    AnalysisResponse, AnalyzeRequest, DatabaseStatus, HistoryItem, HistoryResponse, SchemaResponse,
)
from app.services.database import read_schema, read_status
from app.services.analysis import AnalysisService

router = APIRouter(prefix="/api")


@router.get("/health", tags=["基础"])
def health():
    settings = get_settings()
    return {"status": "ok", "service": "AI Data Analyst", "version": "0.3.0", "stage": 3, "ai_enabled": bool(settings.qwen_api_key.get_secret_value() and settings.configured("app") and settings.configured("demo"))}


@router.get("/database/status", response_model=DatabaseStatus, tags=["数据源"])
def database_status(settings: Settings = Depends(get_settings)):
    return read_status(settings)


@router.get("/database/schema", response_model=SchemaResponse, tags=["数据源"])
def database_schema(settings: Settings = Depends(get_settings)):
    return read_schema(settings)


@router.post("/analyze", response_model=AnalysisResponse, tags=["分析"])
def analyze(request: AnalyzeRequest, response: Response, settings: Settings = Depends(get_settings)):
    result = AnalysisService(settings).run(request)
    response.status_code = 202 if result.status == "processing" else 200
    return result


@router.get("/analysis-requests/{request_id}", response_model=AnalysisResponse, tags=["分析"])
def analysis_request(request_id: UUID, settings: Settings = Depends(get_settings)):
    # GET only reads/reconciles expired ownership; it never starts model/SQL work.
    return AnalysisService(settings).read(str(request_id))


@router.get("/history", response_model=HistoryResponse, tags=["历史"])
def history(
    search: str = Query(default="", max_length=200),
    limit: int = Query(default=30, ge=1, le=100),
    settings: Settings = Depends(get_settings),
):
    statement = select(AnalysisRecord, ChatSession.title).join(ChatSession)
    if search.strip():
        statement = statement.where(ChatSession.title.contains(search.strip(), autoescape=True))
    statement = statement.order_by(AnalysisRecord.created_at.desc()).limit(limit)
    with database_connection(settings, "app") as connection, Session(bind=connection) as session:
        items = [HistoryItem(
            analysis_id=record.id, question=record.question, title=title,
            status=record.execution_status, is_complete=record.execution_status == "success",
            summary=record.analysis_result.get("summary", ""), chart_config=record.chart_config,
            query_result=record.query_result, created_at=record.created_at.replace(tzinfo=timezone.utc),
        ) for record, title in session.execute(statement)]
    return HistoryResponse(items=items)


@router.get("/history/{analysis_id}", response_model=AnalysisResponse, tags=["历史"])
def history_detail(analysis_id: UUID, settings: Settings = Depends(get_settings)):
    with database_connection(settings, "app") as connection, Session(bind=connection) as session:
        record = session.get(AnalysisRecord, str(analysis_id))
        if record is None:
            raise AppError(404, "REPORT_NOT_FOUND", "未找到该报告。")
        if "analysis_sections" in record.analysis_result:
            return AnalysisResponse.model_validate(record.analysis_result)
        return AnalysisResponse(
            analysis_id=record.id, question=record.question, generated_sql=record.generated_sql,
            summary=record.analysis_result.get("summary", ""), metrics=record.analysis_result.get("metrics", []),
            chart_config=record.chart_config, query_result=record.query_result,
            execution_time_ms=record.execution_time_ms, status=record.execution_status,
            created_at=record.created_at.replace(tzinfo=timezone.utc),
            columns=record.query_result["columns"], rows=record.query_result["rows"],
            row_count=record.query_result["row_count"], result_sets=[record.query_result],
        )
