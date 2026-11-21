"""Trusted, data-driven ChartSpec only; never accept executable model options."""
from pydantic import BaseModel, ConfigDict, model_validator

from app.schemas.api import ChartSpec, QueryResult
from app.services.data_analysis import AnalyzedData, decimal_value


class ChartBinding(BaseModel):
    model_config = ConfigDict(extra="forbid")
    spec: ChartSpec
    data: QueryResult

    @model_validator(mode="after")
    def valid_data(self):
        spec, data = self.spec, self.data
        if not data.rows or not {spec.x_field, *spec.y_fields}.issubset(data.columns):
            raise ValueError("Chart fields absent")
        labels = [r[spec.x_field] for r in data.rows]
        if any(label is None for label in labels) or len(set(map(str, labels))) != len(labels):
            raise ValueError("Missing or duplicate labels")
        for field in spec.y_fields:
            for row in data.rows:
                value = row[field]
                number = decimal_value(value)
                if value is not None and (number is None or abs(number) > 10**15 or len(number.as_tuple().digits) > 15):
                    raise ValueError("Invalid numeric series")
                if spec.type in {"pie", "donut"} and (number is None or number < 0):
                    raise ValueError("Invalid distribution")
        if spec.type in {"pie", "donut"}:
            if len(spec.y_fields) != 1 or sum(decimal_value(r[spec.y_fields[0]]) for r in data.rows) <= 0:
                raise ValueError("Invalid distribution total")
        return self


def build_chart(data: AnalyzedData, title: str, hint: str = "auto") -> tuple[ChartSpec | None, list[str]]:
    numbers = [c for c, kind in data.column_types.items() if kind == "number"]
    dates = [c for c, kind in data.column_types.items() if kind == "datetime"]
    categories = [c for c, kind in data.column_types.items() if kind == "category"]
    if hint == "table" or not numbers or not data.result.rows or not (dates or categories):
        return None, ["无法为当前结果生成可信图表，显示数据表格。"]
    if len(data.result.rows) > 200:
        return None, ["图表超过200个数据点，保留完整数据表格。"]
    x = dates[0] if dates else categories[0]
    kind = "line" if dates else "bar"
    if hint in {"line", "bar", "pie", "donut"}:
        kind = hint
    if kind in {"pie", "donut"} and not 2 <= len(data.result.rows) <= 8:
        return None, ["占比图需要2至8个有效分类，保留表格。"]
    if kind in {"bar", "pie", "donut"} and len(data.result.rows) > 30:
        return None, ["分类过多，保留完整数据表格。"]
    try:
        spec = ChartSpec(type=kind, title=title, x_field=x, y_fields=numbers[:1] if kind in {"pie","donut"} else numbers[:4])
        ChartBinding(spec=spec, data=data.result)
        return spec, []
    except ValueError:
        return None, ["字段、标签或数值无法通过图表校验，保留数据表格。"]
