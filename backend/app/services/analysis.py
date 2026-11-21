"""One durable request owner; no automatic replay after failure, expiry or restart."""
from contextlib import contextmanager
from datetime import timedelta, timezone
from uuid import uuid4

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AppError
from app.db.connection import database_connection
from app.models.records import AnalysisRecord, AnalysisRequestRecord, ChatSession, utc_now
from app.schemas.api import AnalysisError, AnalysisResponse, AnalyzeRequest, QueryResult
from app.agent.workflow import run_agent


class AnalysisService:
    def __init__(self, settings: Settings):
        self.settings = settings

    @contextmanager
    def transaction(self):
        with database_connection(self.settings, "app") as connection, Session(bind=connection, expire_on_commit=False) as session:
            with session.begin():
                yield session

    def response(self, record, status="processing", error=None):
        return AnalysisResponse(
            analysis_id=record.analysis_id, request_id=record.request_id,
            question=record.question, generated_sql="", summary="", metrics=[],
            chart_config=None, query_result=QueryResult(columns=[], rows=[], row_count=0),
            execution_time_ms=0, status=status, error=error, is_complete=status == "success",
            created_at=record.created_at.replace(tzinfo=timezone.utc),
        )

    def read(self, request_id: str) -> AnalysisResponse:
        with self.transaction() as session:
            record = session.get(AnalysisRequestRecord, request_id)
            if record is None:
                raise AppError(404, "REQUEST_NOT_FOUND", "未找到该分析请求；页面加载不会创建分析。")
            if record.status == "processing" and record.lease_until <= utc_now():
                response = self.response(record, "interrupted", AnalysisError(
                    code="ANALYSIS_INTERRUPTED",
                    message="请求执行已中断或结果未确认，不会自动重跑；请先核对原请求状态。",
                ))
                session.execute(update(AnalysisRequestRecord).where(
                    AnalysisRequestRecord.request_id == request_id,
                    AnalysisRequestRecord.status == "processing",
                    AnalysisRequestRecord.lease_until <= utc_now(),
                ).values(status="interrupted", response=response.model_dump(mode="json")))
                session.flush()
                session.refresh(record)
            if record.response:
                return AnalysisResponse.model_validate(record.response)
            return self.response(record)

    def require_owner(self, request_id):
        response = self.read(request_id)
        if response.status != "processing":
            raise AppError(409, "ANALYSIS_INTERRUPTED", "请求已结束或中断，不能继续执行。")

    def run(self, request: AnalyzeRequest) -> AnalysisResponse:
        request_id = str(request.request_id)
        # Consult existing ownership before checking configuration: completed requests
        # remain recoverable after credentials/configuration change.
        with self.transaction() as session:
            existing = session.get(AnalysisRequestRecord, request_id)
            if existing is not None:
                if existing.question != request.question or existing.session_id != (str(request.session_id) if request.session_id else None):
                    raise AppError(409, "REQUEST_ID_CONFLICT", "request_id 已绑定其他请求内容。")
        if existing is not None:
            return self.read(request_id)
        if not self.settings.qwen_api_key.get_secret_value():
            raise AppError(503, "QWEN_NOT_CONFIGURED", "尚未配置 Qwen API Key，未启动分析。")
        try:
            with self.transaction() as session:
                if request.session_id and session.get(ChatSession, str(request.session_id)) is None:
                    raise AppError(404, "SESSION_NOT_FOUND", "指定会话不存在。")
                record = AnalysisRequestRecord(
                    request_id=request_id, analysis_id=str(uuid4()),
                    question=request.question,
                    session_id=str(request.session_id) if request.session_id else None,
                    status="processing", response=None, created_at=utc_now(),
                    lease_until=utc_now() + timedelta(seconds=self.settings.analysis_lease_seconds),
                )
                session.add(record)
                session.flush()  # Database PK/UNIQUE owns concurrency across workers.
        except IntegrityError:
            # Another transaction won. Never start a second model/SQL invocation.
            with self.transaction() as session:
                existing = session.get(AnalysisRequestRecord, request_id)
                if existing is None:
                    raise AppError(503, "REQUEST_RESERVATION_FAILED", "无法确认请求预留结果，未自动重试。") from None
                if existing.question != request.question or existing.session_id != (str(request.session_id) if request.session_id else None):
                    raise AppError(409, "REQUEST_ID_CONFLICT", "request_id 已绑定其他请求内容。") from None
            return self.read(request_id)

        try:
            state = run_agent(request_id, request.question, self.settings, self.require_owner)
            sections = state["analysis_sections"]
            completed = [section for section in sections if section.status == "success"]
            primary = completed[0] if completed else None
            result = QueryResult(columns=primary.columns, rows=primary.rows, row_count=primary.row_count) if primary else QueryResult(columns=[], rows=[], row_count=0)
            response = self.response(record, state["status"]).model_copy(update={
                "generated_sql": primary.generated_sql if primary else "",
                "summary": state["summary"], "metrics": primary.metrics if primary else [],
                "chart_config": primary.chart_spec if primary else None,
                "query_result": result, "columns": result.columns, "rows": result.rows,
                "row_count": result.row_count, "analysis_sections": sections,
                "result_sets": [QueryResult(columns=s.columns, rows=s.rows, row_count=s.row_count) for s in completed],
                "execution_time_ms": primary.execution_time_ms if primary else 0,
                "total_execution_time_ms": sum(s.execution_time_ms or 0 for s in completed),
                "error": state["error"], "is_complete": state["status"] == "success",
                "planned_queries": len(state["analysis_plan"]), "completed_queries": len(completed),
                "current_step": state["current_step"], "agent_steps": state["agent_steps"],
                "tool_counts": state["tool_counts"],
            })
        except AppError as exc:
            response = self.response(record, "failed", AnalysisError(code=exc.code, message=exc.message))
        except Exception:
            response = self.response(record, "failed", AnalysisError(
                code="ANALYSIS_FAILED", message="分析执行失败，未自动重试，请查看原请求状态。"))
        return self.finish(record, response)

    def finish(self, record, response):
        with self.transaction() as session:
            changed = session.execute(update(AnalysisRequestRecord).where(
                AnalysisRequestRecord.request_id == record.request_id,
                AnalysisRequestRecord.status == "processing",
                AnalysisRequestRecord.lease_until > utc_now(),
            ).values(status=response.status, response=response.model_dump(mode="json"))).rowcount
            if changed and response.status in {"success", "partial"}:
                session_id = record.session_id or str(uuid4())
                if not record.session_id:
                    session.add(ChatSession(id=session_id, title=record.question[:200]))
                    session.flush()
                session.add(AnalysisRecord(
                    id=record.analysis_id, session_id=session_id, question=record.question,
                    generated_sql=response.generated_sql,
                    analysis_result=response.model_dump(mode="json"),
                    chart_config=response.chart_config.model_dump() if response.chart_config else None,
                    query_result=response.query_result.model_dump(mode="json"),
                    execution_status=response.status, execution_time_ms=response.execution_time_ms,
                    created_at=record.created_at,
                ))
                # Result cache + history insert commit atomically, before HTTP response.
        if changed:
            return response
        return self.read(record.request_id)
