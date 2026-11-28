import asyncio
import hashlib
import json
import os
import subprocess
import traceback

import pytest
from sqlglot.errors import OptimizeError, SqlglotError, UnsupportedError

from app.core.config import Settings
from app.core.errors import AppError
from app.schemas.api import ColumnInfo, SchemaResponse, TableInfo
from app.services import sql_diagnostics, sql_safety
from app.services.sql_safety import SQLRejection, validate_sql


@pytest.mark.parametrize("sql,rule,node,exception", [
    ("", "EMPTY_SQL", None, None),
    ("SELECT " + "1" * 12000, "SQL_TOO_LONG", None, None),
    ("SELECT (", "SQL_PARSE_ERROR", None, "ParseError"),
    ("SELECT 'unterminated", "SQL_PARSE_ERROR", None, "TokenError"),
    ("SELECT 1; SELECT 2", "STATEMENT_COUNT_NOT_ALLOWED", None, None),
    ("UPDATE orders SET status='paid'", "STATEMENT_TYPE_NOT_ALLOWED", "Update", None),
    ("SELECT SLEEP(1)", "FUNCTION_NOT_ALLOWED", "Anonymous", None),
    ("SELECT ROW_NUMBER() OVER() FROM orders", "AST_NODE_NOT_ALLOWED", "Window", None),
    ("SELECT /* private note */ id FROM orders", "SQL_COMMENTS_NOT_ALLOWED", "Select", None),
    ("SELECT * FROM other.orders", "DATABASE_NOT_ALLOWED", "Table", None),
    ("SELECT * FROM catalog.analyst_demo.orders", "CATALOG_NOT_ALLOWED", "Table", None),
    ("SELECT * FROM unknown_table", "TABLE_NOT_AUTHORIZED", "Table", None),
    ("SELECT secret_column FROM orders", "COLUMN_RESOLUTION_FAILED", "Select", "OptimizeError"),
    ("SELECT id FROM orders o JOIN order_items i ON o.id=i.order_id", "COLUMN_RESOLUTION_FAILED", "Select", "OptimizeError"),
    ("SELECT o.id FROM orders o CROSS JOIN products p", "CROSS_JOIN_NOT_ALLOWED", "Join", None),
    ("SELECT o.id FROM orders o NATURAL JOIN products p", "JOIN_METHOD_NOT_ALLOWED", "Join", None),
    ("SELECT o.id FROM orders o JOIN products p", "JOIN_CONDITION_REQUIRED", "Join", None),
    ("SELECT id FROM orders LIMIT -1", "INVALID_LIMIT", "Limit", None),
    ("WITH RECURSIVE x AS (SELECT 1) SELECT * FROM x", "RECURSIVE_CTE_NOT_ALLOWED", "With", None),
    ("SELECT DATE_ADD(CURDATE(), INTERVAL 1 MICROSECOND)", "VAR_NOT_ALLOWED", "Var", None),
])
def test_rejection_rules_are_specific_but_public_error_is_unchanged(sql, rule, node, exception, schema):
    with pytest.raises(SQLRejection) as raised:
        validate_sql(sql, schema)
    error = raised.value
    assert error.diagnostic == {"rule_code": rule, "node_type": node, "exception_type": exception}
    assert (error.status_code, error.code, error.message) == (
        422, "SQL_NOT_ALLOWED", "生成的 SQL 不符合只读查询白名单，未执行查询。")
    assert str(error) == str(AppError(error.status_code, error.code, error.message))
    assert not hasattr(error, "candidate_sql")


def test_schema_and_resource_rejections_remain_distinct(schema):
    cases = [(schema, 0, "INVALID_ROW_LIMIT"),
             (SchemaResponse(database_name="analyst_demo", tables=[]), 200, "NO_AUTHORIZED_TABLES"),
             (schema.model_copy(update={"database_name": "other"}), 200, "SCHEMA_DATABASE_NOT_ALLOWED")]
    for source, limit, rule in cases:
        with pytest.raises(SQLRejection) as raised:
            validate_sql("SELECT id FROM orders", source, limit)
        assert raised.value.diagnostic["rule_code"] == rule


@pytest.mark.parametrize("exception,rule", [
    (OptimizeError("sensitive context"), "COLUMN_RESOLUTION_FAILED"),
    (UnsupportedError("sensitive context"), "SQL_DIALECT_UNSUPPORTED"),
    (SqlglotError("sensitive context"), "SQL_VALIDATION_ERROR"),
    (ValueError("sensitive context"), "SQL_VALIDATION_ERROR"),
    (TypeError("sensitive context"), "SQL_VALIDATION_ERROR"),
    (RecursionError("sensitive context"), "SQL_VALIDATION_ERROR"),
])
def test_wrapped_exception_messages_do_not_leak(exception, rule, schema, monkeypatch):
    def failed_qualification(*args, **kwargs):
        raise exception
    monkeypatch.setattr(sql_safety, "qualify", failed_qualification)
    with pytest.raises(SQLRejection) as raised:
        validate_sql("SELECT id FROM orders", schema)
    assert raised.value.diagnostic["rule_code"] == rule
    assert raised.value.diagnostic["exception_type"] == type(exception).__name__
    assert "sensitive context" not in "".join(traceback.format_exception(raised.value))


def test_parser_fallback_never_logs_candidate_sql(schema, caplog):
    sql = "EXPLAIN SELECT 'fictional-private-marker'"
    with pytest.raises(SQLRejection):
        validate_sql(sql, schema)
    assert "fictional-private-marker" not in caplog.text
    assert sql not in caplog.text


def test_diagnostics_default_off_does_no_io(settings, schema, monkeypatch):
    monkeypatch.delenv("SQL_REJECTION_DIAGNOSTICS", raising=False)
    assert Settings(_env_file=None).sql_rejection_diagnostics is False
    assert settings.sql_rejection_diagnostics is False
    monkeypatch.setattr(sql_diagnostics.tempfile, "mkdtemp", lambda **kw: pytest.fail("Unexpected capture"))
    assert sql_diagnostics.capture_rejection(settings, "offline", "query-1", "趋势", "validate_sql",
                                           "SELECT SLEEP(1)", schema, SQLRejection("FUNCTION_NOT_ALLOWED")) is None


def test_diagnostics_can_be_enabled_only_in_the_process_environment(monkeypatch):
    monkeypatch.setenv("SQL_REJECTION_DIAGNOSTICS", "true")
    assert Settings(_env_file=None).sql_rejection_diagnostics is True


@pytest.fixture
def capture_root(tmp_path, monkeypatch):
    monkeypatch.setattr(sql_diagnostics, "PROJECT_ROOT", tmp_path)
    original_run = subprocess.run
    def local_commands(arguments, **kwargs):
        if arguments[:2] == ["git", "check-ignore"]:
            return subprocess.CompletedProcess(arguments, 0)
        return original_run(arguments, **kwargs)
    monkeypatch.setattr(sql_diagnostics.subprocess, "run", local_commands)
    return tmp_path


def test_opt_in_capture_correlates_and_replays_without_database(settings, schema, capture_root):
    settings.sql_rejection_diagnostics = True
    sql = "SELECT secret_column FROM orders"
    with pytest.raises(SQLRejection) as rejected:
        validate_sql(sql, schema)
    target = sql_diagnostics.capture_rejection(settings, "offline-new-request", "query-1", "时间趋势",
                                              "validate_sql", sql, schema, rejected.value)
    saved = json.loads(target.read_text(encoding="utf-8"))
    assert saved["request_id"] == "offline-new-request"
    assert (saved["section_id"], saved["section_title"], saved["stage"]) == ("query-1", "时间趋势", "validate_sql")
    assert saved["candidate_sql"] == sql and saved["replay_exact"] is True
    assert saved["candidate_sql_sha256"] == hashlib.sha256(sql.encode()).hexdigest()
    replay_schema = SchemaResponse(database_name=saved["schema"]["database_name"], tables=[
        TableInfo(name=name, comment="", columns=[ColumnInfo(name=column, data_type=kind,
                  primary_key=False, nullable=False, comment="") for column, kind in columns.items()])
        for name, columns in saved["schema"]["tables"].items()
    ])
    with pytest.raises(SQLRejection) as replayed:
        validate_sql(saved["candidate_sql"], replay_schema)
    assert replayed.value.diagnostic == saved["rejection"]
    if os.name != "nt":
        assert target.stat().st_mode & 0o077 == 0
        assert target.parent.stat().st_mode & 0o077 == 0


def test_capture_removes_configured_secrets_tokens_urls_and_unrelated_data(settings, schema, capture_root):
    settings.sql_rejection_diagnostics = True
    secrets = [getattr(settings, name).get_secret_value() for name in
               ["qwen_api_key", "app_db_password", "demo_db_password"]]
    token = "sk-" + "x" * 32
    sql = "SELECT '" + " ".join(secrets + [token, "mysql+pymysql://person:other-password@host/db"]) + "'"
    schema.tables[0].comment = "unrelated-comment-not-for-capture"
    target = sql_diagnostics.capture_rejection(settings, "offline", "query-1", "趋势", "validate_sql",
                                              sql, schema, SQLRejection("FUNCTION_NOT_ALLOWED"))
    raw = target.read_text(encoding="utf-8")
    saved = json.loads(raw)
    assert all(secret not in raw for secret in secrets)
    assert token not in raw and "other-password" not in raw and "unrelated-comment-not-for-capture" not in raw
    assert saved["redacted"] is True and saved["replay_exact"] is False
    assert "question" not in saved and "rows" not in saved


def test_long_capture_is_bounded_and_never_claims_exact_replay(settings, schema, capture_root):
    settings.sql_rejection_diagnostics = True
    target = sql_diagnostics.capture_rejection(settings, "offline", "query-1", "趋势", "validate_sql",
                                              "SELECT " + "1" * 13000, schema, SQLRejection("SQL_TOO_LONG"))
    saved = json.loads(target.read_text(encoding="utf-8"))
    assert len(saved["candidate_sql"]) == 12000 and saved["truncated"] is True
    assert saved["replay_exact"] is False


@pytest.mark.parametrize("failure", ["gitignore", "permissions"])
def test_no_candidate_file_is_written_without_ignore_and_permission_guards(settings, schema, capture_root, monkeypatch, failure):
    settings.sql_rejection_diagnostics = True
    if failure == "gitignore":
        def denied(*args, **kwargs):
            raise subprocess.CalledProcessError(1, args[0])
        monkeypatch.setattr(sql_diagnostics.subprocess, "run", denied)
    else:
        monkeypatch.setattr(sql_diagnostics, "_protect_directory", lambda p: (_ for _ in ()).throw(PermissionError()))
    with pytest.raises((PermissionError, subprocess.CalledProcessError)):
        sql_diagnostics.capture_rejection(settings, "offline", "query-1", "趋势", "validate_sql",
                                          "SELECT SLEEP(1)", schema, SQLRejection("FUNCTION_NOT_ALLOWED"))
    assert list(capture_root.rglob("rejection.json")) == []


def test_real_local_capture_is_git_ignored_and_private(settings, schema):
    settings.sql_rejection_diagnostics = True
    target = sql_diagnostics.capture_rejection(settings, "offline-diagnostic-permission-probe", "query-1", "离线样本",
                                              "validate_sql", "SELECT SLEEP(1)", schema,
                                              SQLRejection("FUNCTION_NOT_ALLOWED", "Anonymous"))
    result = subprocess.run(["git", "check-ignore", "--quiet", "--", str(target)], cwd=sql_diagnostics.PROJECT_ROOT)
    assert result.returncode == 0
    assert json.loads(target.read_text(encoding="utf-8"))["request_id"] == "offline-diagnostic-permission-probe"


def test_existing_api_exception_handler_does_not_expose_internal_diagnostics(settings, monkeypatch):
    from app import main
    monkeypatch.setattr(main, "get_settings", lambda: settings)
    app = main.create_app()
    error = SQLRejection("TABLE_NOT_AUTHORIZED", "Table", "OptimizeError")
    response = asyncio.run(app.exception_handlers[AppError](None, error))
    assert response.status_code == 422
    assert json.loads(response.body) == {"error": {
        "code": "SQL_NOT_ALLOWED", "message": "生成的 SQL 不符合只读查询白名单，未执行查询。"}}
    assert "rule_code" not in response.body.decode() and "node_type" not in response.body.decode()
