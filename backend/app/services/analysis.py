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
from app.services import query, qwen
from app.services.sql_safety import validate_sql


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
            execution_time_ms=0, status=status, error=error,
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
            schema = query.authorized_schema(self.settings)
            self.require_owner(request_id)
            proposal = qwen.generate_sql(request.question, schema, self.settings)
            if not proposal.answerable:
                raise AppError(422, "QUESTION_UNSUPPORTED", "该问题无法由当前授权数据和单条只读查询回答。")
            safe_sql = validate_sql(proposal.sql, schema, self.settings.query_max_rows)
            self.require_owner(request_id)
            generated_sql, result, elapsed = query.execute_query(safe_sql, self.settings)
            response = self.response(record, "success").model_copy(update={
                "generated_sql": generated_sql, "summary": "查询完成，共返回 " + str(result.row_count) + " 行。第三阶段将补充数据分析结论。",
                "query_result": result, "columns": result.columns, "rows": result.rows,
                "row_count": result.row_count, "result_sets": [result],
                "execution_time_ms": elapsed,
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
            if changed and response.status == "success":
                session_id = record.session_id or str(uuid4())
                if not record.session_id:
                    session.add(ChatSession(id=session_id, title=record.question[:200]))
                    session.flush()
                session.add(AnalysisRecord(
                    id=record.analysis_id, session_id=session_id, question=record.question,
                    generated_sql=response.generated_sql,
                    analysis_result={"summary": response.summary, "metrics": []},
                    chart_config=None, query_result=response.query_result.model_dump(mode="json"),
                    execution_status="success", execution_time_ms=response.execution_time_ms,
                ))
                # Result cache + history insert commit atomically, before HTTP response.
        if changed:
            return response
        return self.read(record.request_id)
