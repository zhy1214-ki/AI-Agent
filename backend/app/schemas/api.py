from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class AnalyzeRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    request_id: UUID
    question: str = Field(min_length=1, max_length=2000)
    session_id: UUID | None = None


class DatabaseStatus(BaseModel):
    database_type: Literal["MySQL"] = "MySQL"
    database_name: str
    status: Literal["connected", "not_configured", "unavailable"]
    table_count: int | None = None
    checked_at: datetime
    message: str


class ColumnInfo(BaseModel):
    name: str
    data_type: str
    primary_key: bool
    nullable: bool
    comment: str


class TableInfo(BaseModel):
    name: str
    comment: str
    columns: list[ColumnInfo]


class SchemaResponse(BaseModel):
    database_name: str
    tables: list[TableInfo]


class Metric(BaseModel):
    label: str
    value: str | int | float
    unit: str = ""


class ChartSpec(BaseModel):
    type: Literal["line", "bar", "pie", "donut"]
    title: str
    x_field: str
    y_fields: list[str] = Field(min_length=1, max_length=4)


class QueryResult(BaseModel):
    columns: list[str]
    rows: list[dict[str, Any]]
    row_count: int


class AnalysisError(BaseModel):
    code: str
    message: str


class AnalysisResponse(BaseModel):
    analysis_id: str
    request_id: str | None = None
    question: str
    generated_sql: str
    summary: str
    metrics: list[Metric]
    chart_config: ChartSpec | None
    query_result: QueryResult
    execution_time_ms: int
    status: str
    created_at: datetime
    columns: list[str] = Field(default_factory=list)
    rows: list[dict[str, Any]] = Field(default_factory=list)
    row_count: int = 0
    error: AnalysisError | None = None
    # Additive extension point: stage 2 emits at most one query result.
    result_sets: list[QueryResult] = Field(default_factory=list, max_length=1)


class HistoryItem(BaseModel):
    analysis_id: str
    question: str
    title: str
    summary: str
    chart_config: ChartSpec | None
    query_result: QueryResult
    created_at: datetime


class HistoryResponse(BaseModel):
    items: list[HistoryItem]
