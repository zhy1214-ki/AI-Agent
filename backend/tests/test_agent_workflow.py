import pytest
from langsmith import get_tracing_context
from app.agent import workflow
from app.core.errors import AppError
from app.schemas.api import QueryResult
from app.services.qwen import SQLProposal

TREND="SELECT DATE(created_at) AS day,SUM(total_amount) AS sales FROM orders WHERE status IN ('paid','completed') GROUP BY DATE(created_at)"
RANK="SELECT p.name AS product,SUM(i.quantity*i.unit_price) AS sales FROM order_items i JOIN products p ON p.id=i.product_id JOIN orders o ON o.id=i.order_id WHERE o.status IN ('paid','completed') GROUP BY p.id,p.name ORDER BY sales DESC LIMIT 5"


@pytest.fixture
def tools(monkeypatch,schema):
    calls=[]
    def authorized(settings):
        calls.append("schema")
        return schema
    def generate(question,schema_arg,settings):
        assert schema_arg==schema
        assert get_tracing_context()["enabled"] is False
        calls.append("model")
        return SQLProposal(answerable=True,sql=RANK if "排名" in question else TREND,explanation="fixture")
    def execute(sql,settings):
        assert "LIMIT" in sql
        calls.append("query")
        if "products" in sql:
            return sql,QueryResult(columns=["product","sales"],rows=[{"product":"A","sales":"30.30"},{"product":"B","sales":"10.10"}],row_count=2),4
        return sql,QueryResult(columns=["day","sales"],rows=[{"day":"2026-11-21","sales":"20.20"},{"day":"2026-11-19","sales":"10.10"}],row_count=2),3
    monkeypatch.setattr(workflow.query,"authorized_schema",authorized)
    monkeypatch.setattr(workflow.qwen,"generate_sql",generate)
    monkeypatch.setattr(workflow.query,"execute_query",execute)
    return calls


def run(settings,question="最近30天销售趋势"):
    return workflow.run_agent("offline-request",question,settings,lambda rid:None)


def test_single_graph_state_and_node_order(tools,settings):
    state=run(settings)
    assert state["status"]=="success" and state["error"] is None
    assert state["request_id"]=="offline-request" and state["schema_context"] is not None
    assert state["agent_steps"]==["plan","schema","generate_sql","validate_sql","execute_query","analyze_data","build_chart","summarize"]
    assert tools==["schema","model","query"]
    assert state["analysis_sections"][0].chart_spec.type=="line"
    assert state["analysis_sections"][0].statistics["sales"]["sum"]=="30.30"


def test_two_queries_share_state_and_hard_budgets(tools,settings):
    state=run(settings,"最近30天销售趋势和Top5商品")
    assert state["status"]=="success" and len(state["analysis_sections"])==2
    assert state["tool_counts"]=={"schema_calls":1,"model_calls":2,"query_calls":2}
    assert tools==["schema","model","query","model","query"]
    assert len(state["agent_steps"])==13 and len(state["agent_steps"])<=workflow.MAX_STEPS
    assert [s.chart_spec.type for s in state["analysis_sections"]]==["line","bar"]
    assert len(state["query_results"])==len(state["chart_specs"])==2


def test_planner_rejects_three_intents_before_tools(tools,settings):
    state=run(settings,"销售趋势、Top5商品和分类占比")
    assert state["status"]=="failed" and state["error"].code=="PLAN_QUERY_LIMIT"
    assert state["error"].stage=="plan" and tools==[]


def test_model_failure_stops_without_query(tools,settings,monkeypatch):
    def fail(*a):raise AppError(504,"QWEN_TIMEOUT","timeout")
    monkeypatch.setattr(workflow.qwen,"generate_sql",fail)
    state=run(settings)
    assert state["error"].stage=="generate_sql" and state["status"]=="failed"
    assert tools==["schema"] and state["tool_counts"]["model_calls"]==1


def test_unsafe_sql_stops_at_ast_gate(tools,settings,monkeypatch):
    monkeypatch.setattr(workflow.qwen,"generate_sql",lambda *a:SQLProposal(answerable=True,sql="SELECT * FROM mysql.user",explanation="untrusted"))
    state=run(settings)
    assert state["status"]=="failed" and state["error"].stage=="validate_sql"
    assert state["error"].code=="SQL_NOT_ALLOWED" and state["tool_counts"]["query_calls"]==0
    assert state["analysis_sections"][0].generated_sql==""


def test_query_failure_has_explicit_stage(tools,settings,monkeypatch):
    def fail(*a):raise AppError(504,"QUERY_TIMEOUT","timeout")
    monkeypatch.setattr(workflow.query,"execute_query",fail)
    state=run(settings)
    assert state["status"]=="failed" and state["error"].stage=="execute_query"
    assert state["tool_counts"]["query_calls"]==1


def test_second_query_failure_preserves_first_and_no_third_attempt(tools,settings,monkeypatch):
    original=workflow.query.execute_query
    def execute(sql,*args):
        if "products" in sql:raise AppError(503,"QUERY_FAILED","safe failure")
        return original(sql,*args)
    monkeypatch.setattr(workflow.query,"execute_query",execute)
    state=run(settings,"趋势和Top5商品")
    assert state["status"]=="partial" and state["error"].stage=="execute_query"
    assert [s.status for s in state["analysis_sections"]]==["success","failed"]
    assert state["analysis_sections"][0].statistics["sales"]["sum"]=="30.30"
    assert "不完整" in state["summary"] and state["tool_counts"]["model_calls"]==2
    assert state["tool_counts"]["query_calls"]==2


def test_second_model_failure_does_not_reuse_previous_sql(tools,settings,monkeypatch):
    original=workflow.qwen.generate_sql
    def generate(question,*args):
        if "排名" in question:raise AppError(502,"QWEN_UNAVAILABLE","failure")
        return original(question,*args)
    monkeypatch.setattr(workflow.qwen,"generate_sql",generate)
    state=run(settings,"趋势和Top5商品")
    assert state["status"]=="partial"
    assert state["analysis_sections"][1].generated_sql==""


def test_owner_guard_failure_prevents_model(tools,settings):
    def denied(rid):raise AppError(409,"ANALYSIS_INTERRUPTED","expired")
    state=workflow.run_agent("request","趋势",settings,denied)
    assert state["status"]=="failed" and tools==[]


def test_permission_failure_prevents_model(tools,settings,monkeypatch):
    def denied(*a):raise AppError(503,"READONLY_PERMISSION_UNVERIFIED","denied")
    monkeypatch.setattr(workflow.query,"authorized_schema",denied)
    state=run(settings)
    assert state["error"].stage=="schema" and state["tool_counts"]["model_calls"]==0


def test_empty_query_result_is_successful_but_has_no_chart(tools,settings,monkeypatch):
    monkeypatch.setattr(workflow.query,"execute_query",lambda sql,s:(sql,QueryResult(columns=["day","sales"],rows=[],row_count=0),1))
    state=run(settings)
    assert state["status"]=="success" and state["analysis_sections"][0].chart_spec is None
    assert "没有返回数据" in state["summary"]


def test_environment_tracing_cannot_export_data(tools,settings,monkeypatch):
    monkeypatch.setenv("LANGSMITH_TRACING","true")
    monkeypatch.setenv("LANGCHAIN_TRACING_V2","true")
    state=run(settings)
    assert state["status"]=="success"


def test_step_limit_is_terminal_not_processing(tools,settings,monkeypatch):
    monkeypatch.setattr(workflow,"MAX_STEPS",4)
    state=run(settings)
    assert state["status"]=="failed" and state["error"].code=="AGENT_STEP_LIMIT"
    assert state["tool_counts"]["query_calls"]==0


def test_planner_does_not_misclassify_laptop_as_top_ranking():
    plan=workflow.make_plan("laptop sales")
    assert len(plan)==1 and plan[0].purpose=="general"


def test_top_n_limit_is_explicit_without_silent_truncation(tools,settings):
    state=run(settings,"销售趋势和Top10商品")
    assert state["status"]=="failed" and state["error"].code=="PLAN_TOPN_LIMIT"
    assert tools==[]


def test_smaller_top_n_is_carried_in_the_plan():
    task=workflow.make_plan("前三名商品")[0]
    assert task.top_n==3 and "LIMIT 3" in task.question


def test_sdk_recursion_failure_keeps_completed_sections_without_resume(settings,monkeypatch):
    from langgraph.errors import GraphRecursionError
    from app.schemas.api import AnalysisSection
    calls=[]
    class Exhausted:
        def stream(self,initial,**kwargs):
            calls.append("stream")
            state=dict(initial)
            state["analysis_sections"]=[AnalysisSection(id="query-1",title="completed",columns=["value"],rows=[{"value":1}],row_count=1)]
            yield state
            raise GraphRecursionError("synthetic limit")
    monkeypatch.setattr(workflow,"build_graph",lambda *a:Exhausted())
    state=run(settings)
    assert calls==["stream"] and state["status"]=="partial"
    assert state["analysis_sections"][0].rows==[{"value":1}]
    assert state["error"].stage=="workflow_limit"
    assert state["error"].code=="AGENT_STEP_LIMIT"


def test_rejection_capture_is_not_called_by_default(tools,settings,monkeypatch):
    monkeypatch.setattr(workflow.qwen,"generate_sql",lambda *a:SQLProposal(answerable=True,sql="SELECT SLEEP(1)",explanation="fixture"))
    monkeypatch.setattr(workflow,"capture_rejection",lambda *a:pytest.fail("Diagnostics must be opt-in"))
    state=run(settings,"趋势和Top5商品")
    assert state["error"].code=="SQL_NOT_ALLOWED" and state["error"].stage=="validate_sql"
    assert state["tool_counts"]["model_calls"]==1 and state["tool_counts"]["query_calls"]==0


def test_enabled_diagnostics_do_not_capture_or_change_valid_queries(tools,settings,monkeypatch):
    settings.sql_rejection_diagnostics=True
    monkeypatch.setattr(workflow,"capture_rejection",lambda *a:pytest.fail("Valid SQL must not be captured"))
    state=run(settings)
    assert state["status"]=="success" and tools==["schema","model","query"]


def test_rejection_capture_receives_request_section_and_original_candidate(tools,settings,schema,monkeypatch):
    settings.sql_rejection_diagnostics=True
    sql="SELECT secret_column FROM orders"
    captured=[]
    monkeypatch.setattr(workflow.qwen,"generate_sql",lambda *a:SQLProposal(answerable=True,sql=sql,explanation="fixture"))
    monkeypatch.setattr(workflow,"capture_rejection",lambda *a:captured.append(a))
    state=run(settings)
    assert len(captured)==1
    assert captured[0][1:7]==("offline-request","query-1","时间趋势","validate_sql",sql,schema)
    assert captured[0][7].diagnostic["rule_code"]=="COLUMN_RESOLUTION_FAILED"
    assert state["analysis_sections"][0].generated_sql==""
    assert sql not in state["analysis_sections"][0].model_dump_json()


def test_capture_failure_preserves_rejection_and_stops_next_block(tools,settings,monkeypatch,caplog):
    settings.sql_rejection_diagnostics=True
    sql="SELECT SLEEP(1)"
    def unavailable(*a):
        raise OSError("private-diagnostic-failure "+sql)
    monkeypatch.setattr(workflow.qwen,"generate_sql",lambda *a:SQLProposal(answerable=True,sql=sql,explanation="fixture"))
    monkeypatch.setattr(workflow,"capture_rejection",unavailable)
    state=run(settings,"趋势和Top5商品")
    assert state["status"]=="failed" and state["error"].code=="SQL_NOT_ALLOWED"
    assert state["error"].stage=="validate_sql" and state["tool_counts"]["query_calls"]==0
    assert state["tool_counts"]["model_calls"]==1 and len(state["analysis_sections"])==1
    assert sql not in caplog.text and "private-diagnostic-failure" not in caplog.text
