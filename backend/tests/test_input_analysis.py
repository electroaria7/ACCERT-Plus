from itertools import permutations
from pathlib import Path
from decimal import Decimal
import json
import subprocess

import pytest
from fastapi.testclient import TestClient
from backend.api_server import app
from backend.common.core import CSVProcessor, CostCalculator, HierarchyBuilder, ChartDataGenerator
from backend.common.cost_data import AccountIndex, analyze_cost_data, decimal_value

FIXTURES = Path(__file__).parent / "fixtures"
CLIENT = TestClient(app)
HEADER = "Account No.,Item,Materials,Labor,Total\n"


def sample(kind):
    return CSVProcessor.process_csv_data((FIXTURES / (kind.upper() + ".csv")).read_text(encoding="utf-8"), kind)


@pytest.mark.parametrize("kind,count,cost", [("msbr",96,1090795690), ("ahtr",45,2945939425)])
def test_actual_files_preserve_rows_and_cost(kind, count, cost):
    rows = sample(kind)
    assert len(rows) == count
    metrics = CostCalculator.calculate_totals(rows)
    assert metrics["total_cost"] == cost
    chart = ChartDataGenerator.generate_chart_data(rows)
    assert chart["total"] == cost
    assert sum(chart["data"]) == cost


def test_msbr_source_total_discrepancy_remains_visible_and_blocks_prediction():
    rows = sample("msbr")
    analysis = analyze_cost_data(rows)
    assert analysis["controls"][0]["reported_total"] == 1196092290
    assert analysis["controls"][0]["difference"] == 105296600
    assert not analysis["prediction_ready"]
    response = CLIENT.post("/api/estimate-scenario", json={"data":rows, "currency":"USD"})
    assert response.status_code == 400
    assert "not reconciled" in response.json()["detail"]


def test_uncoded_detail_control_and_heading_have_distinct_roles():
    rows = sample("msbr")
    assert len([r for r in rows if r["Row Type"] == "detail"]) == 14
    assert sum(r["Total"] for r in rows if r["Row Type"] == "detail") == 104966820
    assert len([r for r in rows if r["Row Type"] == "subtotal"]) == 2
    assert rows[-1]["Row Type"] == "source_total"
    assert all(r["Account No."] == "" for r in rows if r["Row Type"] == "detail")


def test_source_specific_ahtr_taxonomy_and_factory_chart():
    rows = sample("ahtr")
    row = next(r for r in rows if r["Account No."] == "264")
    assert row["Subcategory"] == "Furnishings and Fixtures"
    assert row["Category"] == "Account Group 26"
    chart = ChartDataGenerator.generate_chart_data(rows, cost_type="factory")
    assert chart["total"] == 1692767844
    assert CostCalculator.calculate_totals(rows)["total_factory"] == chart["total"]


@pytest.mark.parametrize("value,expected", [("1.5e3",1500),("(100)",-100),("$1,000.50",1000.5),("0",0),("-",None),(None,None)])
def test_money_notation_and_missing_values(value, expected):
    actual = decimal_value(value)
    assert actual == (None if expected is None else Decimal(str(expected)))


@pytest.mark.parametrize("value", ["broken", "1,23", "NaN", "Infinity", True, "1e100"])
def test_malformed_money_is_not_zero(value):
    with pytest.raises(ValueError): decimal_value(value)


def test_header_reordering_quotes_multiline_and_bom():
    text = '\ufeffItem,Total,Labor,Account No.,Materials\n"Reactor ""A""\nVessel",120,20,211,100'
    row = CSVProcessor.process_csv_data(text)[0]
    assert row["Item"] == 'Reactor "A"\nVessel'
    assert (row["Materials"],row["Labor"],row["Total"]) == (100,20,120)


@pytest.mark.parametrize("body", [HEADER+"211,Short,100", HEADER+"211,Bad,broken,20,120", "Wrong,Headers\n211,Part"])
def test_bad_csv_rows_are_client_errors(body):
    response = CLIENT.post("/api/process-csv", files={"file":("bad.csv",body,"text/csv")})
    assert response.status_code == 400


def test_hierarchy_is_nested_order_independent_and_does_not_add_parent_costs():
    rows = CSVProcessor.process_csv_data(HEADER+"21,Parent,80,20,100\n211,Child,80,20,100\n211A,Leaf,80,20,100")
    for order in permutations(rows):
        tree = HierarchyBuilder.build_hierarchical_structure(list(order))
        assert list(tree) == ["21"]
        assert tree["21"]["children"]["211"]["children"]["211A"]["data"]["Total"] == 100
        assert tree["21"]["data"]["Total"] == 100
    assert CostCalculator.calculate_totals(rows)["total_cost"] == 100


def test_dotted_accounts_resolve_to_existing_ancestors():
    rows = CSVProcessor.process_csv_data(HEADER+"22,Parent,100,0,100\n222,Branch,100,0,100\n222.11,Leaf,100,0,100")
    index = AccountIndex(rows)
    assert index.parents["222.11"] == "222"
    assert len(index.select()) == 1


def test_coded_subtotal_keeps_its_children_inside_the_hierarchy():
    rows = CSVProcessor.process_csv_data(HEADER + "21,Structures,100,0,100\n218,Subtotal for account 218,100,0,100\n218A,Building,100,0,100")
    for order in permutations(rows):
        tree = HierarchyBuilder.build_hierarchical_structure(list(order))
        assert list(tree) == ["21"]
        subtotal = tree["21"]["children"]["218"]
        assert subtotal["data"]["Row Type"] == "subtotal"
        assert subtotal["source_total"] == 100
        assert subtotal["children"]["218A"]["data"]["Total"] == 100
    assert CostCalculator.calculate_totals(rows)["total_cost"] == 100


def test_duplicate_accounts_are_rejected_instead_of_overwritten():
    with pytest.raises(ValueError, match="Duplicate account"):
        AccountIndex([{"Account No.":"211"},{"Account No.":"211"}])


def test_selection_is_consistent_and_filter_keeps_global_leaf_membership():
    rows = CSVProcessor.process_csv_data(HEADER+"21,Parent,100,0,100\n211,Leaf,100,0,100")
    assert ChartDataGenerator.generate_chart_data(rows, use_leaf_only=False)["total"] == CostCalculator.calculate_totals(rows,False)["total_cost"]
    assert ChartDataGenerator.generate_chart_data(rows, selected_row_ids=[rows[0]["Row ID"]])["total"] == 0


@pytest.mark.parametrize("kind", ["msbr","ahtr"])
def test_real_js_export_roundtrip_preserves_analysis_and_rows(kind):
    rows = sample(kind)
    helper = Path(__file__).resolve().parents[2] / "frontend/tests/export-helper.cjs"
    proc = subprocess.run(["node",str(helper),kind],input=json.dumps(rows),capture_output=True,text=True,check=True)
    rebuilt = CSVProcessor.process_csv_data(proc.stdout,kind)
    assert len(rebuilt) == len(rows)
    assert CostCalculator.calculate_totals(rebuilt) == CostCalculator.calculate_totals(rows)
    assert [(r["Row ID"],r["Row Type"],r["Account No."],r["Item"]) for r in rebuilt] == [(r["Row ID"],r["Row Type"],r["Account No."],r["Item"]) for r in rows]
    assert analyze_cost_data(rebuilt)["controls"] == analyze_cost_data(rows)["controls"]


def test_api_handles_encoding_size_and_unknown_type():
    assert CLIENT.post("/api/process-csv",files={"file":("bad.csv",b'\xff\xfe',"text/csv")}).status_code == 400
    assert CLIENT.post("/api/process-csv",files={"file":("large.csv",b'x'*(8*1024*1024+1),"text/csv")}).status_code == 413
    assert CLIENT.post("/api/process-csv",files={"file":("ok.csv",HEADER+"211,Part,10,2,12","text/csv")},data={"data_type":"unknown"}).status_code == 422


def test_unspecified_power_is_unavailable_not_a_guessed_default():
    response = CLIENT.post("/api/calculate-metrics",json={"data":sample("ahtr")})
    assert response.status_code == 200
    assert response.json()["metrics"]["cost_per_kw"] is None


def test_unpriced_leaf_is_not_silently_free_but_section_headings_remain_valid():
    rows = CSVProcessor.process_csv_data(HEADER+"211,Unknown price,-,-,-")
    assert rows[0]["Row Type"] == "unpriced"
    assert not analyze_cost_data(rows)["prediction_ready"]
    section = CSVProcessor.process_csv_data(HEADER+"211,Section,-,-,-\n211A,Part,100,0,100")
    assert section[0]["Row Type"] == "heading"
    assert analyze_cost_data(section)["prediction_ready"]


def test_portal_and_model_page_are_served_from_api_origin():
    assert CLIENT.get("/").status_code == 200
    assert "cost_models.html" in CLIENT.get("/").text
    assert CLIENT.get("/cost_models.html").status_code == 200


def test_warning_volume_is_bounded_while_unnumbered_costs_are_all_preserved():
    result=CSVProcessor.process_csv_with_diagnostics(HEADER+'211,Parent,200,0,200\n'+'\n'.join(',Unnumbered,1,0,1' for _ in range(200)))
    assert len(result['data']) == 201
    assert len(result['warnings']) == 101
    assert result['warning_counts']['UNCODED_DETAIL'] == 200
    assert result['warnings'][-1]['code'] == 'ADDITIONAL_WARNINGS'


def test_unnumbered_total_and_subtotal_rows_are_controls_not_summed():
    text = HEADER + "21,Heading,,,\n211,A,60,40,100\n212,B,30,20,50\n,Total,90,60,150\n"
    rows = CSVProcessor.process_csv_data(text, "msbr")
    analysis = analyze_cost_data(rows)
    assert analysis["totals"]["Total"] == 150
    assert [r for r in rows if r["Item"] == "Total"][0]["Row Type"] == "source_total"
    assert analysis["prediction_ready"]
    text = HEADER + "211,A,60,40,100\n212,B,30,20,50\n,Subtotal,90,60,150\n"
    rows = CSVProcessor.process_csv_data(text, "msbr")
    assert [r for r in rows if r["Item"] == "Subtotal"][0]["Row Type"] == "subtotal"
    assert CostCalculator.calculate_totals(rows)["total_cost"] == 150
    text = HEADER + "211,A,60,40,100\n212,B,30,20,50\n,Totals,90,60,150\n"
    rows = CSVProcessor.process_csv_data(text, "msbr")
    analysis = analyze_cost_data(rows)
    assert [r for r in rows if r["Item"] == "Totals"][0]["Row Type"] == "source_total"
    assert analysis["totals"]["Total"] == 150
    assert analysis["prediction_ready"]
    text = HEADER + "211,A,60,40,100\n212,B,30,20,50\n,Sub total,90,60,150\n"
    rows = CSVProcessor.process_csv_data(text, "msbr")
    assert [r for r in rows if r["Item"] == "Sub total"][0]["Row Type"] == "subtotal"
    assert CostCalculator.calculate_totals(rows)["total_cost"] == 150


@pytest.mark.parametrize("label", ["Total Indirect Costs", "Total field office labor"])
def test_unnumbered_partial_total_label_is_subtotal_and_not_the_source_total(label):
    text = HEADER + f"211,A,60,40,100\n212,B,30,20,50\n,{label},10,5,15\n,Total,90,60,150\n"
    result = CSVProcessor.process_csv_with_diagnostics(text, "msbr")
    rows = result["data"]
    assert [r for r in rows if r["Item"] == label][0]["Row Type"] == "subtotal"
    assert [r for r in rows if r["Item"] == "Total"][0]["Row Type"] == "source_total"
    ambiguous = [w for w in result["warnings"] if w["code"] == "AMBIGUOUS_TOTAL_LABEL"]
    assert [w["line"] for w in ambiguous] == [4]
    analysis = analyze_cost_data(rows)
    assert analysis["totals"]["Total"] == 150
    assert len(analysis["controls"]) == 1
    assert "SOURCE_TOTAL_MISMATCH" not in [i["code"] for i in analysis["blocking_issues"]]
    assert analysis["prediction_ready"]


def test_total_label_with_colon_and_case_is_source_total_without_warning():
    text = HEADER + "211,A,60,40,100\n212,B,30,20,50\n, total: ,90,60,150\n"
    result = CSVProcessor.process_csv_with_diagnostics(text, "msbr")
    assert [r for r in result["data"] if r["Item"] == "total:"][0]["Row Type"] == "source_total"
    assert not [w for w in result["warnings"] if w["code"] == "AMBIGUOUS_TOTAL_LABEL"]


def test_explicit_row_type_overrides_ambiguous_total_without_warning():
    text = ("Account No.,Item,Materials,Labor,Total,Row Type\n"
            "211,A,60,40,100,\n212,B,30,20,50,\n,Total Indirect Costs,90,60,150,source_total\n")
    result = CSVProcessor.process_csv_with_diagnostics(text, "msbr")
    assert [r for r in result["data"] if r["Item"] == "Total Indirect Costs"][0]["Row Type"] == "source_total"
    assert not [w for w in result["warnings"] if w["code"] == "AMBIGUOUS_TOTAL_LABEL"]


@pytest.mark.parametrize("label", [
    "Total cost of indirect construction",
    "Total costs for field office labor",
    "Total direct costs of piping",
])
def test_unnumbered_partial_total_phrases_are_subtotals_not_source_total(label):
    text = HEADER + f"211,A,60,40,100\n212,B,30,20,50\n,{label},10,5,15\n,Total,90,60,150\n"
    result = CSVProcessor.process_csv_with_diagnostics(text, "msbr")
    rows = result["data"]
    assert [r for r in rows if r["Item"] == label][0]["Row Type"] == "subtotal"
    ambiguous = [w for w in result["warnings"] if w["code"] == "AMBIGUOUS_TOTAL_LABEL"]
    assert [w["line"] for w in ambiguous] == [4]
    analysis = analyze_cost_data(rows)
    assert analysis["totals"]["Total"] == 150
    assert "SOURCE_TOTAL_MISMATCH" not in [i["code"] for i in analysis["blocking_issues"]]
    assert analysis["prediction_ready"]


@pytest.mark.parametrize("label", ["Grand Total (USD)", "Total direct costs:"])
def test_qualified_total_labels_remain_source_total(label):
    text = HEADER + f"211,A,60,40,100\n212,B,30,20,50\n,{label},90,60,150\n"
    result = CSVProcessor.process_csv_with_diagnostics(text, "msbr")
    rows = result["data"]
    assert [r for r in rows if r["Item"] == label][0]["Row Type"] == "source_total"
    assert not [w for w in result["warnings"] if w["code"] == "AMBIGUOUS_TOTAL_LABEL"]
    analysis = analyze_cost_data(rows)
    assert analysis["totals"]["Total"] == 150
    assert analysis["prediction_ready"]


def test_quoted_multiline_total_direct_construction_cost_is_source_total():
    label = "Total direct construction cost (reported,\nunreconciled)"
    text = HEADER + f'211,A,60,40,100\n212,B,30,20,50\n,"{label}",90,60,150\n'
    result = CSVProcessor.process_csv_with_diagnostics(text, "msbr")
    assert [r for r in result["data"] if r["Item"].startswith("Total direct construction")][0]["Row Type"] == "source_total"


def _codes(result, code):
    return [w for w in result["warnings"] if w["code"] == code]


def test_numbered_leaf_labelled_as_estimate_total_is_a_control_not_a_cost_item():
    result = CSVProcessor.process_csv_with_diagnostics(HEADER + "211,A,60,40,100\n212,B,30,20,50\n99,Total direct cost,90,60,150\n", "msbr")
    rows = result["data"]
    assert rows[2]["Row Type"] == "source_total"
    assert [w["line"] for w in _codes(result, "CODED_TOTAL_ROW")] == [4]
    analysis = analyze_cost_data(rows)
    assert analysis["totals"]["Total"] == 150
    assert [c["matched"] for c in analysis["controls"]] == [True]
    assert analysis["prediction_ready"]
    # A total that disagrees with the detail blocks prediction instead of doubling it.
    rows = CSVProcessor.process_csv_data(HEADER + "211,A,60,40,100\n99,Grand total,90,60,150\n", "msbr")
    analysis = analyze_cost_data(rows)
    assert analysis["totals"]["Total"] == 100
    assert [i["code"] for i in analysis["blocking_issues"]] == ["SOURCE_TOTAL_MISMATCH"]


def test_numbered_total_labels_that_are_cost_items_stay_cost_items():
    # An explicit Row Type wins.
    result = CSVProcessor.process_csv_with_diagnostics(
        "Account No.,Item,Materials,Labor,Total,Row Type\n211,A,60,40,100,\n99,Total direct cost,90,60,150,account\n", "msbr")
    assert result["data"][1]["Row Type"] == "account"
    assert CostCalculator.calculate_totals(result["data"])["total_cost"] == 250
    assert not _codes(result, "CODED_TOTAL_ROW")
    # A total-only file has nothing else to reconcile against.
    result = CSVProcessor.process_csv_with_diagnostics(HEADER + "20,Total direct cost,,,150\n", "msbr")
    assert result["data"][0]["Row Type"] == "account"
    assert CostCalculator.calculate_totals(result["data"])["total_cost"] == 150
    # Per-account totals carried on numbered rows are the account amounts.
    result = CSVProcessor.process_csv_with_diagnostics(HEADER + "21,Total for account 21,60,40,100\n22,Total for account 22,30,20,50\n", "msbr")
    assert [r["Row Type"] for r in result["data"]] == ["account", "account"]
    assert CostCalculator.calculate_totals(result["data"])["total_cost"] == 150
    assert not result["warnings"]


def test_parent_and_subtotal_amounts_that_disagree_with_retained_detail_are_reported():
    result = CSVProcessor.process_csv_with_diagnostics(HEADER + "22,Parent,,,100\n221,Child,,,30\n,Subtotal for account 22,,,100\n", "msbr")
    mismatches = _codes(result, "PARENT_TOTAL_MISMATCH")
    assert [(w["line"], w["account"], w["reported_total"], w["detail_total"], w["difference"]) for w in mismatches] == [
        (2, "22", 100, 30, 70), (4, "22", 100, 30, 70)]
    analysis = analyze_cost_data(result["data"])
    assert analysis["totals"]["Total"] == 30
    assert analysis["prediction_ready"]
    # Unnumbered detail is additive, and one currency unit per retained row is rounding.
    for parent, expected in [(160, 0), (163, 0), (164, 1)]:
        result = CSVProcessor.process_csv_with_diagnostics(HEADER + f"21,Parent,,,{parent}\n211,A,60,40,100\n,Extra,6,4,10\n212,B,30,20,50\n", "msbr")
        assert len(_codes(result, "PARENT_TOTAL_MISMATCH")) == expected, parent
    # A missing detail amount is reported as missing, not as a parent discrepancy.
    result = CSVProcessor.process_csv_with_diagnostics(HEADER + "21,Parent,,,150\n211,A,60,40,100\n212,B,,,\n", "msbr")
    assert not _codes(result, "PARENT_TOTAL_MISMATCH")
    # A subtotal row for a priced leaf is compared with that leaf plus its unnumbered detail.
    result = CSVProcessor.process_csv_with_diagnostics(HEADER + "211,A,60,40,100\n,Extra,6,4,10\n,Subtotal for account 211,,,110\n212,B,,,50\n", "msbr")
    assert not _codes(result, "PARENT_TOTAL_MISMATCH")
    result = CSVProcessor.process_csv_with_diagnostics(HEADER + "211,A,60,40,100\n,Extra,6,4,10\n,Subtotal for account 211,,,100\n212,B,,,50\n", "msbr")
    assert [(w["account"], w["reported_total"], w["detail_total"]) for w in _codes(result, "PARENT_TOTAL_MISMATCH")] == [("211", 100, 110)]
    # Control accounts keep their decimal and letter suffixes.
    result = CSVProcessor.process_csv_with_diagnostics(HEADER + "212.1,X,1,1,2\n,Subtotal for account 212.1,,,2\n", "msbr")
    assert [r["Control Account"] for r in result["data"] if r["Row Type"] == "subtotal"] == ["212.1"]


def test_parent_check_finds_the_known_attachment_errors_and_none_in_delivered_inputs():
    result = CSVProcessor.process_csv_with_diagnostics((FIXTURES / "MSBR.csv").read_text(encoding="utf-8"), "msbr")
    # inputs/README.md: 225.3 belongs under 226 and account 236 was dropped from the attachment.
    assert {w["account"] for w in _codes(result, "PARENT_TOTAL_MISMATCH") if abs(w["difference"]) > 10} == {"225", "226", "235"}
    inputs = Path(__file__).resolve().parents[2] / "inputs"
    for dataset in json.loads((inputs / "manifest.json").read_text(encoding="utf-8"))["datasets"]:
        text = (inputs / dataset["path"]).read_text(encoding="utf-8-sig")
        result = CSVProcessor.process_csv_with_diagnostics(text, dataset["data_type"])
        assert not _codes(result, "PARENT_TOTAL_MISMATCH") and not _codes(result, "CODED_TOTAL_ROW"), dataset["file"]


def test_unpriced_warning_survives_an_exported_row_type():
    first = CSVProcessor.process_csv_with_diagnostics(HEADER + "211,A,60,40,100\n212,B,,,\n", "msbr")
    again = CSVProcessor.process_csv_with_diagnostics(
        "Account No.,Item,Materials,Labor,Total,Row Type\n211,A,60,40,100,account\n212,B,,,,unpriced\n", "msbr")
    assert first["warning_counts"] == again["warning_counts"] == {"UNPRICED_ACCOUNT": 1}


def test_blank_strings_in_posted_rows_are_missing_values_not_zero():
    rows = [{"Account No.": "211", "Item": "A", "Row Type": "account", "Materials": "", "Labor": "", "Total": ""}]
    analysis = CLIENT.post("/api/analyze-cost-data", json={"data": rows}).json()["analysis"]
    assert [i["code"] for i in analysis["blocking_issues"]] == ["MISSING_TOTAL"]
    assert not analysis["prediction_ready"]
    assert analysis["missing_component_counts"] == {"Factory Cost": 1, "Materials": 1, "Labor": 1}
    metrics = CLIENT.post("/api/calculate-metrics", json={"data": rows}).json()["metrics"]
    assert metrics["missing_total_count"] == 1


def test_percentages_reject_rows_that_are_not_objects():
    response = CLIENT.post("/api/calculate-percentages", data={"account_no": "21", "item_data": "{}", "all_data": "[1, 2]"})
    assert response.status_code == 400
