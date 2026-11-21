"""Fail-closed MySQL query policy. Only regenerated, qualified SQL is executable."""
import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError
from sqlglot.optimizer.qualify import qualify
from sqlglot.optimizer.scope import traverse_scope

from app.core.config import AUTHORIZED_TABLES, AUTHORIZED_COLUMNS
from app.core.errors import AppError
from app.schemas.api import SchemaResponse

ALLOWED_NODES = set("""
Select Column Identifier Table TableAlias From Join Where Group Order Ordered Limit
Literal Star Alias Distinct Paren And Or Not EQ NEQ GT GTE LT LTE Between In Is Null
Boolean Add Sub Mul Div Mod Neg Case If Coalesce Nullif Count Sum Avg Min Max Round Abs
Date DateAdd DateSub CurrentDate CurrentTimestamp DateDiff Extract Year Month Day
TimeToStr StrToDate TsOrDsToDate Interval Var Cast DataType DataTypeParam
CTE With Subquery Exists Having Like
""".split())
UNITS = {"DAY", "WEEK", "MONTH", "QUARTER", "YEAR", "HOUR", "MINUTE", "SECOND"}


def unsafe():
    return AppError(422, "SQL_NOT_ALLOWED", "生成的 SQL 不符合只读查询白名单，未执行查询。")


def validate_sql(sql: str, schema: SchemaResponse, max_rows: int = 200) -> str:
    if not sql.strip() or len(sql) > 12000 or not 1 <= max_rows <= 1000:
        raise unsafe()
    try:
        statements = sqlglot.parse(sql, read="mysql")
        if len(statements) != 1 or not isinstance(statements[0], exp.Select):
            raise unsafe()
        tree = statements[0]
        for node in tree.walk():
            if type(node).__name__ not in ALLOWED_NODES or node.comments:
                raise unsafe()
            if isinstance(node, exp.Var) and node.name.upper() not in UNITS:
                raise unsafe()
            if isinstance(node, exp.With) and node.args.get("recursive"):
                raise unsafe()
            if isinstance(node, exp.Join):
                if node.args.get("method") or node.args.get("kind", "").upper() == "CROSS":
                    raise unsafe()
                if not node.args.get("on") and not node.args.get("using"):
                    raise unsafe()
            if isinstance(node, exp.Table):
                if node.catalog or (node.db and node.db != schema.database_name):
                    raise unsafe()
            if isinstance(node, exp.Limit):
                value = node.expression
                if not isinstance(value, exp.Literal) or not value.is_int or int(value.this) < 0:
                    raise unsafe()
        allowed = {
            table.name: {column.name: column.data_type for column in table.columns if column.name in AUTHORIZED_COLUMNS[table.name]}
            for table in schema.tables if table.name in AUTHORIZED_TABLES
        }
        if not allowed or schema.database_name != "analyst_demo":
            raise unsafe()
        # Resolve physical sources in every scope; CTE/subquery aliases are not base tables.
        for scope in traverse_scope(tree):
            for source in scope.sources.values():
                if isinstance(source, exp.Table) and source.name not in allowed:
                    raise unsafe()
        tree = qualify(
            tree, dialect="mysql", schema={schema.database_name: allowed},
            db=schema.database_name, validate_qualify_columns=True,
            allow_partial_qualification=False, expand_stars=True,
        )
        limit = tree.args.get("limit")
        requested = int(limit.expression.this) if limit else max_rows
        tree = tree.limit(min(requested, max_rows))
        return tree.sql(dialect="mysql", comments=False, unsupported_level=sqlglot.ErrorLevel.RAISE)
    except AppError:
        raise
    except (SqlglotError, ValueError, TypeError, RecursionError):
        raise unsafe() from None
