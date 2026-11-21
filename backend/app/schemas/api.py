from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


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
    model_config = ConfigDict(extra="forbid", strict=True)
    type: Literal["line", "bar", "pie", "donut"]
    title: str = Field(min_length=1, max_length=200)
    x_field: str = Field(min_length=1, max_length=200)
    y_fields: list[str] = Field(min_length=1, max_length=4)

    @model_validator(mode="after")
    def unique_series(self):
        if len(self.y_fields) != len(set(self.y_fields)) or self.x_field in self.y_fields:
            raise ValueError("Invalid chart series")
        return self


class QueryResult(BaseModel):
    columns: list[str]
    rows: list[dict[str, Any]]
    row_count: int


class AnalysisError(BaseModel):
    code: str
    message: str
    stage: str | None = None


class AnalysisSection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    title: str = Field(max_length=200)
    generated_sql: str = ""
    columns: list[str] = Field(default_factory=list)
    rows: list[dict[str, Any]] = Field(default_factory=list, max_length=1000)
    row_count: int = 0
    source_row_count: int = 0
    metrics: list[Metric] = Field(default_factory=list)
    chart_spec: ChartSpec | None = None
    execution_time_ms: int = 0
    status: Literal["success", "failed"] = "success"
    summary: str = ""
    column_types: dict[str, str] = Field(default_factory=dict)
    statistics: dict[str, dict[str, str | int | None]] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    error: AnalysisError | None = None

    @model_validator(mode="after")
    def chart_fields_exist(self):
        if self.chart_spec and not {self.chart_spec.x_field, *self.chart_spec.y_fields}.issubset(self.columns):
            raise ValueError("Chart references absent fields")
        if self.row_count != len(self.rows) or len(set(self.columns)) != len(self.columns):
            raise ValueError("Invalid section shape")
        return self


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
    result_sets: list[QueryResult] = Field(default_factory=list, max_length=2)
    analysis_sections: list[AnalysisSection] = Field(default_factory=list, max_length=2)
    is_complete: bool = True
    planned_queries: int = 1
    completed_queries: int = 0
    total_execution_time_ms: int = 0
    current_step: str | None = None
    agent_steps: list[str] = Field(default_factory=list, max_length=16)
    tool_counts: dict[str, int] = Field(default_factory=dict)

    @model_validator(mode="after")
    def terminal_completeness(self):
        # Stage-2 cached failures did not carry this newly introduced field.
        if self.status not in {"success", "example"}:
            self.is_complete = False
        return self


class HistoryItem(BaseModel):
    status: str = "success"
    is_complete: bool = True
    analysis_id: str
    question: str
    title: str
    summary: str
    chart_config: ChartSpec | None
    query_result: QueryResult
    created_at: datetime


class HistoryResponse(BaseModel):
    items: list[HistoryItem]
