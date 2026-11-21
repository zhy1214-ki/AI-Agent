import pytest
from pydantic import ValidationError
from app.schemas.api import ChartSpec
from app.services.charts import ChartBinding,build_chart
from app.services.data_analysis import analyze_data
from test_data_analysis import result


@pytest.mark.parametrize("hint,labels,expected",[
    ("auto",["2026-11-19","2026-11-21"],"line"),
    ("auto",["A","B"],"bar"),
    ("pie",["A","B"],"pie"),
    ("donut",["A","B"],"donut"),
])
def test_trusted_chart_selection(hint,labels,expected):
    data=analyze_data(result(["x","sales"],[(labels[0],"1.10"),(labels[1],"2.20")]))
    spec,warnings=build_chart(data,"report",hint)
    assert spec.type==expected and spec.x_field=="x" and spec.y_fields==["sales"]
    assert warnings==[]


@pytest.mark.parametrize("bad",[
    {"type":"scatter","title":"x","x_field":"label","y_fields":["sales"]},
    {"type":"bar","title":"x","x_field":"absent","y_fields":["sales"]},
    {"type":"bar","title":"x","x_field":"label","y_fields":["absent"]},
    {"type":"bar","title":"x","x_field":"label","y_fields":["sales","sales"]},
    {"type":"bar","title":"x","x_field":"label","y_fields":["sales"],"formatter":"eval(code)"},
    {"type":"bar","title":"x","x_field":"label","y_fields":[]},
])
def test_unsafe_chart_config_and_series_rejected(bad):
    data=result(["label","sales"],[("A","1"),("B","2")])
    with pytest.raises(ValidationError):ChartBinding(spec=bad,data=data)


@pytest.mark.parametrize("rows,hint",[
    ([],"auto"),([("A",None),("B",None)],"auto"),
    ([("A","-1"),("B","2")],"pie"),
    ([("A","0"),("B","0")],"donut"),
    ([("A","1"),("A","2")],"auto"),
    ([(None,"1"),("B","2")],"auto"),
    ([("A","10000000000000000"),("B","2")],"auto"),
])
def test_cannot_plot_falls_back_without_fabrication(rows,hint):
    data=analyze_data(result(["label","sales"],rows))
    spec,warnings=build_chart(data,"report",hint)
    assert spec is None and warnings


def test_missing_numeric_values_are_preserved_in_line_data():
    data=analyze_data(result(["day","sales"],[("2026-11-19","1"),("2026-11-20",None)]))
    spec,_=build_chart(data,"trend")
    assert spec.type=="line" and data.result.rows[1]["sales"] is None


def test_plot_cannot_silently_truncate_a_large_time_series():
    from datetime import date,timedelta
    rows=[((date(2026,1,1)+timedelta(days=i)).isoformat(),str(i)) for i in range(201)]
    data=analyze_data(result(["day","sales"],rows))
    spec,warnings=build_chart(data,"trend")
    assert spec is None and any("200" in text for text in warnings)


def test_high_precision_values_stay_in_table_instead_of_lossy_chart():
    data=analyze_data(result(["category","sales"],[("A","0.1234567890123456"),("B","1")]))
    spec,warnings=build_chart(data,"report")
    assert spec is None and warnings
    assert data.result.rows[0]["sales"]=="0.1234567890123456"
