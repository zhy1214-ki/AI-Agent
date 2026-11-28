"""A bounded single StateGraph, executed only by a durable AnalysisService owner."""
import logging
import re
from collections.abc import Callable
from typing import Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.errors import GraphRecursionError
from langsmith import tracing_context
from pydantic import BaseModel, ConfigDict, Field

from app.core.config import Settings
from app.core.errors import AppError
from app.schemas.api import AnalysisError, AnalysisSection, ChartSpec, Metric, QueryResult, SchemaResponse
from app.services import query, qwen
from app.services.charts import build_chart
from app.services.data_analysis import AnalyzedData, analyze_data
from app.services.sql_safety import SQLRejection, validate_sql
from app.services.sql_diagnostics import capture_rejection

MAX_QUERIES = 2
MAX_STEPS = 16
logger = logging.getLogger("analyst.sql_diagnostics")


class AnalysisTask(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    title: str = Field(max_length=80)
    question: str = Field(max_length=2500)
    purpose: Literal["general", "trend", "ranking", "distribution"]
    chart_hint: Literal["auto", "line", "bar", "pie", "donut", "table"] = "auto"
    top_n: int = Field(default=5, ge=1, le=5)


class AgentState(TypedDict):
    request_id: str
    question: str
    schema_context: SchemaResponse | None
    analysis_plan: list[AnalysisTask]
    query_results: list[QueryResult]
    metrics: list[Metric]
    chart_specs: list[ChartSpec | None]
    summary: str
    current_step: str
    error: AnalysisError | None
    analysis_sections: list[AnalysisSection]
    query_index: int
    candidate_sql: str
    safe_sql: str
    current_result: QueryResult | None
    execution_time_ms: int
    analyzed_data: AnalyzedData | None
    agent_steps: list[str]
    tool_counts: dict[str, int]
    status: str


def make_plan(question: str) -> list[AnalysisTask]:
    text = question.casefold()
    trend = any(word in text for word in ("趋势", "走势", "trend", "按天", "时间序列"))
    rank_match = re.search(r"(?<![a-z])top\s*(\d+)|前\s*(\d+)|最高(?:的)?\s*(\d+)", text)
    top_n = int(next(value for value in rank_match.groups() if value)) if rank_match else 5
    if not 1 <= top_n <= 5:
        raise AppError(422, "PLAN_TOPN_LIMIT", "本版本排名最多支持Top5，请缩小范围。")
    ranking = bool(rank_match or re.search(r"排名|前[一二三四五]|最高|五个", text))
    chinese_n = re.search(r"前([一二三四五])", text)
    if chinese_n:
        top_n = {"一":1,"二":2,"三":3,"四":4,"五":5}[chinese_n[1]]
    distribution = any(word in text for word in ("占比", "饼图", "环形", "比例", "distribution"))
    intents = [("trend", "时间趋势", "line", trend),
               ("ranking", "Top" + str(top_n) + "排名", "bar", ranking),
               ("distribution", "分类占比", "donut" if "环形" in text else "pie", distribution)]
    selected = [(purpose, title, hint) for purpose, title, hint, present in intents if present]
    if len(selected) > MAX_QUERIES:
        raise AppError(422, "PLAN_QUERY_LIMIT", "本版本最多支持两个分析查询，请缩小问题范围。")
    if not selected:
        selected = [("general", "数据查询", "bar" if "柱状" in text else "auto")]
    tasks = []
    for index, (purpose, title, hint) in enumerate(selected):
        instruction = ""
        if len(selected) > 1:
            instruction = "\n仅回答本区块：" + title + "；保留原问题的对象、时间范围和过滤条件。"
        if purpose == "ranking":
            instruction += "\n返回明确分类标签和数值，数值降序排序，LIMIT " + str(top_n) + "。"
        tasks.append(AnalysisTask(id="query-" + str(index + 1), title=title,
                                  question=question + instruction, purpose=purpose, chart_hint=hint, top_n=top_n))
    return tasks


def build_graph(settings: Settings, require_owner: Callable[[str], None]):
    def plan(state):
        tasks = make_plan(state["question"])
        if not 1 <= len(tasks) <= MAX_QUERIES:
            raise AppError(422, "PLAN_QUERY_LIMIT", "分析计划超出查询数量上限。")
        return {"analysis_plan": tasks}

    def schema(state):
        state["tool_counts"]["schema_calls"] += 1
        if state["tool_counts"]["schema_calls"] > 1:
            raise AppError(422, "AGENT_TOOL_LIMIT", "授权结构读取次数超限。")
        return {"schema_context": query.authorized_schema(settings)}

    def generate(state):
        state["tool_counts"]["model_calls"] += 1
        if state["tool_counts"]["model_calls"] > MAX_QUERIES:
            raise AppError(422, "AGENT_TOOL_LIMIT", "模型调用次数超限。")
        task = state["analysis_plan"][state["query_index"]]
        proposal = qwen.generate_sql(task.question, state["schema_context"], settings)
        if not proposal.answerable:
            raise AppError(422, "QUESTION_UNSUPPORTED", "该分析区块无法由授权数据回答。")
        return {"candidate_sql": proposal.sql}

    def validate(state):
        try:
            return {"safe_sql": validate_sql(state["candidate_sql"], state["schema_context"], settings.query_max_rows)}
        except SQLRejection as exc:
            if settings.sql_rejection_diagnostics:
                try:
                    task = state["analysis_plan"][state["query_index"]]
                    capture_rejection(settings, state["request_id"], task.id, task.title,
                                      "validate_sql", state["candidate_sql"], state["schema_context"], exc)
                except Exception:
                    # Optional evidence must never replace the original rejection or allow execution.
                    logger.warning("SQL rejection diagnostics could not be saved.")
            raise

    def execute(state):
        state["tool_counts"]["query_calls"] += 1
        if state["tool_counts"]["query_calls"] > MAX_QUERIES:
            raise AppError(422, "AGENT_TOOL_LIMIT", "数据库查询次数超限。")
        # Existing executor independently rechecks privileges, current schema and AST.
        sql, result, elapsed = query.execute_query(state["safe_sql"], settings)
        return {"safe_sql": sql, "current_result": result, "execution_time_ms": elapsed,
                "query_results": [*state["query_results"], result]}

    def analyze(state):
        task = state["analysis_plan"][state["query_index"]]
        data = analyze_data(state["current_result"], task.purpose, task.top_n)
        return {"analyzed_data": data}

    def chart(state):
        task = state["analysis_plan"][state["query_index"]]
        data = state["analyzed_data"]
        spec, warnings = build_chart(data, task.title, task.chart_hint)
        section = AnalysisSection(
            id=task.id, title=task.title, generated_sql=state["safe_sql"],
            columns=data.result.columns, rows=data.result.rows, row_count=data.result.row_count,
            source_row_count=data.source_row_count, metrics=data.metrics, chart_spec=spec,
            execution_time_ms=state["execution_time_ms"], summary=data.summary,
            column_types=data.column_types, statistics=data.statistics,
            warnings=[*data.warnings, *warnings],
        )
        return {"analysis_sections": [*state["analysis_sections"], section],
                "query_index": state["query_index"] + 1,
                "metrics": [*state["metrics"], *data.metrics],
                "chart_specs": [*state["chart_specs"], spec]}

    def summarize(state):
        sections = [s for s in state["analysis_sections"] if s.status == "success"]
        status = "partial" if sections and state["error"] else "failed" if state["error"] else "success"
        summary = "\n".join(section.title + "：" + section.summary for section in sections)
        if state["error"]:
            summary = "报告不完整：计划" + str(len(state["analysis_plan"])) + "项，完成" + str(len(sections)) + "项；失败阶段" + str(state["error"].stage) + "。\n" + summary
        if sections:
            summary += "\n指标仅基于查询返回及明确展示的数据，不代表未查询的全量业务数据。"
        return {"summary": summary, "status": status}

    def guarded(name, handler):
        def step(state: AgentState):
            current = dict(state)
            current["tool_counts"] = dict(state["tool_counts"])
            # Reserve one trace slot for pure terminal summarization.
            limit_hit = name != "summarize" and len(state["agent_steps"]) >= MAX_STEPS - 1
            current["agent_steps"] = list(state["agent_steps"]) if limit_hit else [*state["agent_steps"], name]
            current["current_step"] = name
            if name == "generate_sql":
                current.update(candidate_sql="", safe_sql="", current_result=None, analyzed_data=None, execution_time_ms=0)
            base = {key: current[key] for key in ("tool_counts", "agent_steps", "current_step")}
            if name == "generate_sql":
                base.update(candidate_sql="", safe_sql="", current_result=None, analyzed_data=None, execution_time_ms=0)
            try:
                if limit_hit or len(current["agent_steps"]) > MAX_STEPS:
                    raise AppError(422, "AGENT_STEP_LIMIT", "Agent执行步骤超出上限。")
                if name != "summarize":
                    require_owner(current["request_id"])
                updates = handler(current)
                return {**base, **updates}
            except AppError as exc:
                error = AnalysisError(code=exc.code, message=exc.message, stage=name)
            except Exception:
                error = AnalysisError(code="AGENT_STEP_FAILED", message="分析节点执行失败，未自动重试。", stage=name)
            sections = list(state["analysis_sections"])
            if state["analysis_plan"] and name not in {"plan", "schema", "summarize"}:
                task = state["analysis_plan"][state["query_index"]]
                sections.append(AnalysisSection(id=task.id, title=task.title,
                                                generated_sql=current["safe_sql"], status="failed", error=error))
            failure = {**base, "error": error, "analysis_sections": sections}
            if name == "summarize":
                failure.update(status="partial" if any(s.status == "success" for s in sections) else "failed",
                               summary="报告未能完成，失败阶段summarize；结果不完整。")
            return failure
        return step

    graph = StateGraph(AgentState)
    handlers = {"plan": plan, "schema": schema, "generate_sql": generate,
                "validate_sql": validate, "execute_query": execute,
                "analyze_data": analyze, "build_chart": chart, "summarize": summarize}
    for name, handler in handlers.items():
        graph.add_node(name, guarded(name, handler))
    graph.add_edge(START, "plan")
    chain = ["plan", "schema", "generate_sql", "validate_sql", "execute_query", "analyze_data", "build_chart"]
    for name, next_step in zip(chain, chain[1:]):
        graph.add_conditional_edges(name, lambda state, target=next_step: "summarize" if state["error"] else target,
                                    {next_step: next_step, "summarize": "summarize"})
    graph.add_conditional_edges("build_chart", lambda state: "generate_sql" if not state["error"] and state["query_index"] < len(state["analysis_plan"]) else "summarize",
                                {"generate_sql": "generate_sql", "summarize": "summarize"})
    graph.add_edge("summarize", END)
    return graph.compile()  # No checkpoint store, network service or replay mechanism.


def run_agent(request_id: str, question: str, settings: Settings, require_owner: Callable[[str], None]) -> AgentState:
    initial = AgentState(
        request_id=request_id, question=question, schema_context=None,
        analysis_plan=[], query_results=[], metrics=[], chart_specs=[], summary="",
        current_step="plan", error=None, analysis_sections=[], query_index=0,
        candidate_sql="", safe_sql="", current_result=None, execution_time_ms=0,
        analyzed_data=None, agent_steps=[],
        tool_counts={"schema_calls": 0, "model_calls": 0, "query_calls": 0}, status="processing",
    )
    # Disable environment-driven LangSmith export without changing global environment.
    latest = initial
    with tracing_context(enabled=False):
        try:
            for state in build_graph(settings, require_owner).stream(
                initial, config={"recursion_limit": MAX_STEPS + 2, "callbacks": []}, stream_mode="values"
            ):
                latest = state
        except GraphRecursionError:
            # Do not resume or repeat nodes. Preserve any already completed sections.
            latest = dict(latest)
            latest.update(
                error=AnalysisError(code="AGENT_STEP_LIMIT", message="工作流达到步数上限，未自动重试。", stage="workflow_limit"),
                status="partial" if any(s.status == "success" for s in latest["analysis_sections"]) else "failed",
                current_step="workflow_limit", summary="报告不完整：工作流达到步数上限，保留已完成区块。",
            )
    return latest
