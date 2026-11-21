from contextlib import contextmanager
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy.exc import OperationalError
from app.core.errors import AppError
from app.core.config import AUTHORIZED_TABLES
from app.services import query


class Result:
    def __init__(self, rows, columns=()):
        self.rows, self.columns = rows, columns
    def one(self): return self.rows[0]
    def all(self): return self.rows
    def keys(self): return self.columns
    def fetchmany(self, n): return self.rows[:n]
    def __iter__(self): return iter(self.rows)


class Connection:
    def __init__(self):
        self.account = "analyst_reader@localhost"
        self.database = "analyst_demo"
        self.roles, self.mandatory = "NONE", ""
        self.sql_mode = "STRICT_TRANS_TABLES,ONLY_FULL_GROUP_BY"
        self.grants = ["GRANT USAGE ON *.* TO 'analyst_reader'@'localhost'"] + [
            "GRANT SELECT ON "+chr(96)+"analyst_demo"+chr(96)+"."+chr(96)+t+chr(96)+" TO 'analyst_reader'@'localhost'"
            for t in AUTHORIZED_TABLES]
        self.types = [(t,"BASE TABLE") for t in AUTHORIZED_TABLES]
        self.calls=[];self.driver_queries=[];self.rollback_count=0;self.failure=None
        self.rows=[(Decimal("12.30"),date(2026,11,21))]
    def execute(self, sql, params=None):
        sql=str(sql);self.calls.append(sql)
        if sql.startswith("SELECT CURRENT_USER"):return Result([(self.account,self.database,self.roles,self.mandatory,self.sql_mode)])
        if sql.startswith("SHOW GRANTS"):return Result([(g,) for g in self.grants])
        if "information_schema.tables" in sql:return Result(self.types)
        if sql.startswith("SET SESSION"):return Result([])
        if self.failure:raise self.failure
        return Result(self.rows,["amount","day"])
    def exec_driver_sql(self,sql):
        self.driver_queries.append(sql)
        return self.execute(sql)
    def commit(self):pass
    def rollback(self):self.rollback_count+=1


@pytest.fixture
def connection(monkeypatch, schema):
    c=Connection()
    @contextmanager
    def connect(settings, role):
        assert role == "demo"
        yield c
    monkeypatch.setattr(query,"database_connection",connect)
    monkeypatch.setattr(query,"schema_from_connection",lambda c,s:schema)
    return c


def test_real_query_boundary_and_limits(connection, settings):
    sql,result,elapsed=query.execute_query("SELECT total_amount,created_at FROM orders", settings)
    assert "LIMIT 200" in sql
    assert result.rows==[{"amount":"12.30","day":"2026-11-21"}]
    assert connection.calls.index("SET SESSION TRANSACTION READ ONLY") < len(connection.calls)-1
    assert any("MAX_EXECUTION_TIME = 3000" in call for call in connection.calls)
    assert connection.rollback_count == 1


@pytest.mark.parametrize("grant", [
    "GRANT SELECT ON *.* TO 'analyst_reader'@'localhost'",
    "GRANT SELECT, UPDATE ON analyst_demo.* TO 'analyst_reader'@'localhost'",
    "GRANT SELECT ON "+chr(96)+"analyst_demo"+chr(96)+".* TO 'analyst_reader'@'localhost'",
    "GRANT SELECT ON "+chr(96)+"other"+chr(96)+"."+chr(96)+"orders"+chr(96)+" TO 'analyst_reader'@'localhost'",
    "GRANT 'inactive_role'@'%' TO 'analyst_reader'@'localhost'",
    "GRANT PROXY ON 'root'@'localhost' TO 'analyst_reader'@'localhost'",
    "GRANT SELECT ON "+chr(96)+"analyst_demo"+chr(96)+"."+chr(96)+"orders"+chr(96)+" TO 'analyst_reader'@'localhost' WITH GRANT OPTION",
])
def test_extra_privileges_or_roles_are_denied(connection,settings,grant):
    connection.grants.append(grant)
    with pytest.raises(AppError) as e:query.execute_query("SELECT id FROM orders",settings)
    assert e.value.code=="READONLY_PERMISSION_UNVERIFIED"
    assert not any("LIMIT" in q for q in connection.calls)


@pytest.mark.parametrize("field,value", [
    ("roles","'role'@'%'"),("mandatory","forced_role"),("account","root@localhost"),
    ("database","analyst_app"),("sql_mode","NO_BACKSLASH_ESCAPES"),("grants",[]),("types",[("orders","VIEW")]),
])
def test_identity_global_roles_missing_grants_and_views(connection,settings,field,value):
    setattr(connection,field,value)
    with pytest.raises(AppError):query.execute_query("SELECT id FROM orders",settings)


def test_executor_revalidates_sql(connection,settings):
    with pytest.raises(AppError):query.execute_query("SELECT secret FROM orders",settings)
    assert not any("LIMIT" in q for q in connection.calls)


def test_query_timeout_rolls_back_without_retry(connection,settings):
    connection.failure=OperationalError("PRIVATE SQL",{},Exception(3024,"PRIVATE_DRIVER"))
    with pytest.raises(AppError) as e:query.execute_query("SELECT id FROM orders",settings)
    assert e.value.code=="QUERY_TIMEOUT"
    assert connection.rollback_count==1
    assert sum("LIMIT" in q for q in connection.calls)==1


def test_result_bound(connection,settings):
    connection.rows=[(1,2)]*201
    with pytest.raises(AppError) as e:query.execute_query("SELECT id FROM orders",settings)
    assert e.value.code=="QUERY_ROW_LIMIT"


def test_never_uses_app_or_admin_account(connection,settings):
    settings.demo_db_user=settings.app_db_user
    with pytest.raises(AppError):query.execute_query("SELECT id FROM orders",settings)
    assert connection.calls==[]


def test_schema_hides_unapproved_new_columns(monkeypatch,settings):
    from app.services import database
    class Inspector:
        def get_table_names(self):return ["orders"]
        def get_pk_constraint(self,name):return {"constrained_columns":["id"]}
        def get_table_comment(self,name):return {"text":""}
        def get_columns(self,name):return [
            {"name":n,"type":"INT","nullable":False} for n in ["id","unexpected_private_field"]]
    monkeypatch.setattr(database,"inspect",lambda connection:Inspector())
    result=database.schema_from_connection(None,settings)
    assert [c.name for c in result.tables[0].columns]==["id"]


def test_approved_literal_colon_is_not_treated_as_sqlalchemy_bind(connection,settings):
    sql,_,_=query.execute_query("SELECT name FROM products WHERE name='label:value'",settings)
    assert connection.driver_queries==[sql]
    assert "label:value" in sql
