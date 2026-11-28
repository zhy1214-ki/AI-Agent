"""Fail-closed MySQL query policy. Only regenerated, qualified SQL is executable."""
import logging

import sqlglot
from sqlglot import exp
from sqlglot.errors import OptimizeError, ParseError, SqlglotError, TokenError, UnsupportedError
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


def _omit_sqlglot_details(record):
    # Parser fallback warnings can contain raw SQL, even when parsing ultimately fails closed.
    record.msg = "SQLGlot diagnostic details omitted from application logs."
    record.args = ()
    record.exc_info = record.exc_text = record.stack_info = None
    return True


logging.getLogger("sqlglot").addFilter(_omit_sqlglot_details)


class SQLRejection(AppError):
    """Internal reason codes; the public AppError contract stays unchanged."""
    def __init__(self, rule_code, node_type=None, exception_type=None):
        super().__init__(422, "SQL_NOT_ALLOWED", "生成的 SQL 不符合只读查询白名单，未执行查询。")
        self.args = (self.status_code, self.code, self.message)
        self.diagnostic = {"rule_code": rule_code, "node_type": node_type, "exception_type": exception_type}


def unsafe(rule_code="POLICY_REJECTED", node=None, exception=None):
    return SQLRejection(rule_code, type(node).__name__ if node is not None else None,
                        type(exception).__name__ if exception is not None else None)


def validate_sql(sql: str, schema: SchemaResponse, max_rows: int = 200) -> str:
    if not sql.strip() or len(sql) > 12000 or not 1 <= max_rows <= 1000:
        rule = "EMPTY_SQL" if not sql.strip() else "SQL_TOO_LONG" if len(sql) > 12000 else "INVALID_ROW_LIMIT"
        raise unsafe(rule)
    tree = None
    try:
        statements = sqlglot.parse(sql, read="mysql")
        if len(statements) != 1:
            raise unsafe("STATEMENT_COUNT_NOT_ALLOWED")
        if not isinstance(statements[0], exp.Select):
            raise unsafe("STATEMENT_TYPE_NOT_ALLOWED", statements[0])
        tree = statements[0]
        for node in tree.walk():
            if type(node).__name__ not in ALLOWED_NODES:
                raise unsafe("FUNCTION_NOT_ALLOWED" if isinstance(node, exp.Func) else "AST_NODE_NOT_ALLOWED", node)
            if node.comments:
                raise unsafe("SQL_COMMENTS_NOT_ALLOWED", node)
            if isinstance(node, exp.Var) and node.name.upper() not in UNITS:
                raise unsafe("VAR_NOT_ALLOWED", node)
            if isinstance(node, exp.With) and node.args.get("recursive"):
                raise unsafe("RECURSIVE_CTE_NOT_ALLOWED", node)
            if isinstance(node, exp.Join):
                if node.args.get("method"):
                    raise unsafe("JOIN_METHOD_NOT_ALLOWED", node)
                if node.args.get("kind", "").upper() == "CROSS":
                    raise unsafe("CROSS_JOIN_NOT_ALLOWED", node)
                if not node.args.get("on") and not node.args.get("using"):
                    raise unsafe("JOIN_CONDITION_REQUIRED", node)
            if isinstance(node, exp.Table):
                if node.catalog:
                    raise unsafe("CATALOG_NOT_ALLOWED", node)
                if node.db and node.db != schema.database_name:
                    raise unsafe("DATABASE_NOT_ALLOWED", node)
            if isinstance(node, exp.Limit):
                value = node.expression
                if not isinstance(value, exp.Literal) or not value.is_int or int(value.this) < 0:
                    raise unsafe("INVALID_LIMIT", node)
        allowed = {
            table.name: {column.name: column.data_type for column in table.columns if column.name in AUTHORIZED_COLUMNS[table.name]}
            for table in schema.tables if table.name in AUTHORIZED_TABLES
        }
        if not allowed:
            raise unsafe("NO_AUTHORIZED_TABLES")
        if schema.database_name != "analyst_demo":
            raise unsafe("SCHEMA_DATABASE_NOT_ALLOWED")
        # Resolve physical sources in every scope; CTE/subquery aliases are not base tables.
        for scope in traverse_scope(tree):
            for source in scope.sources.values():
                if isinstance(source, exp.Table) and source.name not in allowed:
                    raise unsafe("TABLE_NOT_AUTHORIZED", source)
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
    except (ParseError, TokenError) as exc:
        raise unsafe("SQL_PARSE_ERROR", tree, exc) from None
    except OptimizeError as exc:
        # Qualification can fail for unknown or ambiguous columns; do not guess which.
        raise unsafe("COLUMN_RESOLUTION_FAILED", tree, exc) from None
    except UnsupportedError as exc:
        raise unsafe("SQL_DIALECT_UNSUPPORTED", tree, exc) from None
    except (SqlglotError, ValueError, TypeError, RecursionError) as exc:
        raise unsafe("SQL_VALIDATION_ERROR", tree, exc) from None
