"""Deterministic analysis over the bounded result of an approved SQL query."""
import math
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, localcontext

import pandas as pd

from app.core.errors import AppError
from app.schemas.api import Metric, QueryResult

NUMBER = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}(?:[ T].*)?$")


@dataclass
class AnalyzedData:
    result: QueryResult
    column_types: dict[str, str]
    statistics: dict[str, dict[str, str | int | None]]
    metrics: list[Metric]
    warnings: list[str]
    summary: str
    source_row_count: int


def decimal_value(value):
    if isinstance(value, bool) or value is None:
        return None
    if not isinstance(value, (str, int, float, Decimal)):
        return None
    text = str(value)
    if len(text) > 100 or not NUMBER.fullmatch(text):
        return None
    try:
        result = Decimal(text)
        if result.is_finite() and len(result.as_tuple().digits) <= 28 and -30 <= result.adjusted() <= 30:
            return result
    except InvalidOperation:
        pass
    return None


def decimal_text(value: Decimal) -> str:
    return format(value, "f")


def analyze_data(result: QueryResult, purpose: str = "general", top_n: int = 5) -> AnalyzedData:
    if (len(result.rows) > 1000 or len(result.columns) > 32 or result.row_count != len(result.rows)
            or len(set(result.columns)) != len(result.columns) or not 1 <= top_n <= 5):
        raise AppError(422, "ANALYSIS_DATA_LIMIT", "分析数据超出受限结果集或结构约定。")
    if any(set(row) != set(result.columns) for row in result.rows):
        raise AppError(422, "ANALYSIS_DATA_SHAPE", "查询结果字段不一致，无法分析。")
    cleaned = []
    for row in result.rows:
        normalized = {}
        for col, value in row.items():
            if value is not None and not isinstance(value, (str, int, float, bool)):
                raise AppError(422, "ANALYSIS_DATA_TYPE", "查询结果包含不支持的数据类型。")
            if isinstance(value, str) and len(value) > 200000:
                raise AppError(422, "ANALYSIS_DATA_LIMIT", "分析单元格超出限制。")
            normalized[col] = None if isinstance(value, float) and not math.isfinite(value) else value
        cleaned.append(normalized)
    if sum(len(str(v)) for row in cleaned for v in row.values()) > 1000000:
        raise AppError(422, "ANALYSIS_DATA_LIMIT", "分析数据超出大小限制。")
    frame = pd.DataFrame(cleaned, columns=result.columns, dtype=object)
    types, statistics, warnings = {}, {}, []
    numeric, temporal = [], []
    for col in result.columns:
        values = frame[col].dropna().tolist()
        name = col.casefold()
        if not values:
            types[col] = "empty"
        elif name == "id" or name.endswith(("_id", "_code")) or "编号" in col:
            types[col] = "identifier"
        elif name in {"name", "product", "category", "customer", "label", "商品", "类别", "分类", "商品名称"} or name.endswith("_name"):
            types[col] = "category"
        elif all(decimal_value(v) is not None for v in values):
            types[col] = "number"
            numeric.append(col)
            frame[col] = pd.Series([decimal_value(v) for v in frame[col]], dtype=object)
        elif all(isinstance(v, str) and DATE.fullmatch(v) for v in values):
            parsed = pd.to_datetime(frame[col], format="ISO8601", errors="coerce", utc=True)
            if parsed.notna().sum() == len(values):
                types[col] = "datetime"
                temporal.append((col, parsed))
            else:
                types[col] = "category"
                warnings.append(col + "包含无效日期，保留原值且不推断时间趋势。")
        else:
            types[col] = "category"
    if frame.isna().any().any():
        warnings.append("缺失值保留为null，统计忽略缺失项，不补零。")
    source_count = len(frame)
    if temporal:
        col, parsed = temporal[0]
        frame = frame.loc[parsed.sort_values(na_position="last", kind="stable").index]
        if parsed.dropna().duplicated().any():
            warnings.append("时间值存在重复，保留原始分组，不擅自聚合。")
        warnings.append("仅展示实际返回的时间点，未补造缺失日期。")
    if purpose == "ranking" and numeric:
        frame = frame.sort_values(numeric[0], ascending=False, na_position="last", kind="stable").head(top_n)
        warnings.append("排名仅基于SQL已返回数据，展示前" + str(len(frame)) + "项，不推断全库排名。")
    for col in numeric:
        values = frame[col].dropna()
        count = len(values)
        if not count:
            continue
        with localcontext() as context:
            context.prec = 38
            total = values.sum()
            statistics[col] = {
                "count": count, "null_count": int(frame[col].isna().sum()),
                "sum": decimal_text(total), "min": decimal_text(values.min()),
                "max": decimal_text(values.max()), "mean": decimal_text(total / Decimal(count)),
            }
    rows = []
    for record in frame.to_dict(orient="records"):
        rows.append({k: decimal_text(v) if isinstance(v, Decimal) else v for k, v in record.items()})
    data = QueryResult(columns=result.columns, rows=rows, row_count=len(rows))
    metrics = [Metric(label="展示行数", value=len(rows))]
    summary = "查询返回" + str(source_count) + "行，展示" + str(len(rows)) + "行。"
    if numeric and rows:
        first = numeric[0]
        stats = statistics.get(first)
        if stats:
            metrics.extend([
                Metric(label=first + "（展示结果合计）", value=stats["sum"]),
                Metric(label=first + "（展示结果均值）", value=stats["mean"]),
                Metric(label=first + "（展示结果最大值）", value=stats["max"]),
            ])
            summary += first + "合计" + str(stats["sum"]) + "；均值" + str(stats["mean"]) + "。"
        categories = [c for c in result.columns if types[c] == "category"]
        if purpose == "ranking" and categories and rows and rows[0][first] is not None:
            summary += "返回结果中排名首位为" + str(rows[0][categories[0]]) + "，数值" + str(rows[0][first]) + "。"
        if temporal and temporal[0][1].notna().all() and not temporal[0][1].duplicated().any() and len(rows) > 1 and rows[0][first] is not None and rows[-1][first] is not None:
            delta = decimal_value(rows[-1][first]) - decimal_value(rows[0][first])
            summary += "首末返回时间点差值" + decimal_text(delta) + "。"
        if purpose == "distribution" and categories and stats and Decimal(stats["sum"]) > 0:
            field = categories[0]
            labels = frame[field].tolist()
            values = frame[first].tolist()
            if all(v is not None and v >= 0 for v in values) and all(v is not None for v in labels) and len(set(map(str, labels))) == len(labels):
                top = max(range(len(values)), key=lambda i: values[i])
                with localcontext() as context:
                    context.prec = 38
                    percent = (values[top] / Decimal(stats["sum"]) * 100).quantize(Decimal("0.01"))
                summary += "返回数据中占比最高的是" + str(labels[top]) + "，占" + decimal_text(percent) + "%。"
    if not rows:
        summary = "查询没有返回数据，未生成业务统计或图表。"
        warnings.append("空结果不代表业务值为零。")
    return AnalyzedData(data, types, statistics, metrics, warnings, summary, source_count)
