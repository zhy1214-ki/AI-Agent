import pytest
from app.core.errors import AppError
from app.schemas.api import QueryResult
from app.services.data_analysis import analyze_data


def result(columns, rows):
    return QueryResult(columns=columns, rows=[dict(zip(columns,r)) for r in rows], row_count=len(rows))


def test_decimal_stats_are_deterministic_and_input_not_mutated():
    data=result(["category","sales"],[("A","0.10"),("B","0.20"),("C",None)])
    before=data.model_dump()
    output=analyze_data(data)
    assert output.statistics["sales"]=={"count":2,"null_count":1,"sum":"0.30","min":"0.10","max":"0.20","mean":"0.15"}
    assert output.column_types=={"category":"category","sales":"number"}
    assert output.result.rows[-1]["sales"] is None
    assert data.model_dump()==before


def test_time_series_sorted_without_filling_missing_days():
    data=result(["day","sales"],[("2026-11-21","20.20"),("2026-11-19","10.10")])
    out=analyze_data(data,"trend")
    assert [r["day"] for r in out.result.rows]==["2026-11-19","2026-11-21"]
    assert "10.10" in out.summary and len(out.result.rows)==2
    assert out.statistics["sales"]["sum"]=="30.30"


def test_top_five_only_from_bounded_returned_rows():
    data=result(["product","sales"],[(str(i),str(i)) for i in range(1,8)])
    out=analyze_data(data,"ranking")
    assert [r["sales"] for r in out.result.rows]==["7","6","5","4","3"]
    assert out.source_row_count==7 and out.result.row_count==5
    assert out.statistics["sales"]["sum"]=="25"
    assert any("不推断全库排名" in warning for warning in out.warnings)


def test_distribution_summary_uses_only_returned_categories():
    out=analyze_data(result(["category","sales"],[("A","46"),("B","28"),("C","26")]),"distribution")
    assert "A" in out.summary and "46.00%" in out.summary


def test_empty_data_has_no_fabricated_business_value():
    out=analyze_data(result(["day","sales"],[]),"trend")
    assert out.statistics=={} and out.result.rows==[]
    assert out.metrics[0].value==0 and "没有返回数据" in out.summary


def test_identifiers_and_bools_are_not_summed():
    out=analyze_data(result(["id","customer_id","enabled"],[(1,2,True),(3,4,False)]))
    assert out.statistics=={} and out.column_types["id"]=="identifier"


def test_missing_time_does_not_generate_fake_trend_difference():
    out=analyze_data(result(["day","sales"],[("2026-11-19","1"),(None,"10")]),"trend")
    assert "差值" not in out.summary
    assert out.result.rows[-1]["day"] is None


def test_invalid_dates_are_not_silently_dropped():
    out=analyze_data(result(["day","sales"],[("2026-99-99","1"),("2026-11-19","2")]))
    assert out.column_types["day"]=="category" and len(out.result.rows)==2


def test_nonfinite_values_become_missing_not_zero():
    out=analyze_data(result(["label","number"],[("A",float("inf")),("B",2)]))
    assert out.result.rows[0]["number"] is None
    assert out.statistics["number"]["sum"]=="2"


@pytest.mark.parametrize("data",[
    result(["a"],[(1,)]*1001),
    QueryResult(columns=["a"],rows=[{"b":1}],row_count=1),
    QueryResult(columns=["a"],rows=[{"a":1}],row_count=2),
    QueryResult(columns=["a","a"],rows=[],row_count=0),
    result(["a"],[({"nested":"unsafe"},)]),
    result(["a"],[("x"*200001,)]),
])
def test_unbounded_or_invalid_data_rejected(data):
    with pytest.raises(AppError):analyze_data(data)


def test_model_like_python_stays_inert_text():
    text="__import__('os').system('must-not-run')"
    out=analyze_data(result(["label","amount"],[(text,"1")]))
    assert out.result.rows[0]["label"]==text


def test_extreme_numeric_precision_is_not_silently_rounded():
    out=analyze_data(result(["value"],[("1.12345678901234567890123456789",)]))
    assert out.column_types["value"]=="category" and out.statistics=={}


def test_numeric_looking_names_and_codes_are_not_business_metrics():
    out=analyze_data(result(["product","sku_code","sales"],[("001","010","2.00"),("002","020","3.00")]))
    assert out.column_types["product"]=="category"
    assert out.column_types["sku_code"]=="identifier"
    assert set(out.statistics)=={"sales"}
    assert out.result.rows[0]["product"]=="001"
