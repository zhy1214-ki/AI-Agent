from datetime import timezone
from uuid import UUID

from fastapi import APIRouter, Depends, Query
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

router = APIRouter(prefix="/api")


@router.get("/health", tags=["基础"])
def health():
    return {"status": "ok", "service": "AI Data Analyst", "version": "0.1.0", "stage": 1, "ai_enabled": False}


@router.get("/database/status", response_model=DatabaseStatus, tags=["数据源"])
def database_status(settings: Settings = Depends(get_settings)):
    return read_status(settings)


@router.get("/database/schema", response_model=SchemaResponse, tags=["数据源"])
def database_schema(settings: Settings = Depends(get_settings)):
    return read_schema(settings)


@router.post("/analyze", response_model=AnalysisResponse, tags=["分析"])
def analyze(request: AnalyzeRequest):
    raise AppError(501, "ANALYSIS_NOT_AVAILABLE", "第一阶段已完成界面与工程基础，Qwen 与安全问数将在后续阶段接入。当前不会执行 SQL 或保存分析报告。")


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
        return AnalysisResponse(
            analysis_id=record.id, question=record.question, generated_sql=record.generated_sql,
            summary=record.analysis_result.get("summary", ""), metrics=record.analysis_result.get("metrics", []),
            chart_config=record.chart_config, query_result=record.query_result,
            execution_time_ms=record.execution_time_ms, status=record.execution_status,
            created_at=record.created_at.replace(tzinfo=timezone.utc),
        )
