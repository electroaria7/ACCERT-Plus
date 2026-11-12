import math
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from backend.api_server import app
from backend.common.cost_data import CSVProcessor
from backend.common.models import estimate_scenario, estimate_statistical, analyze_lifecycle

CLIENT = TestClient(app)


def reference():
    return CSVProcessor.process_csv_data('Account No.,Item,Materials,Labor,Total\n211,Part,100,20,120')


def test_reference_identity_and_exact_component_price_index_change():
    base = estimate_scenario(reference(),{"currency":"USD"})
    assert base["estimated_total"] == 120
    estimate = estimate_scenario(reference(),{"currency":"USD","reference_cost_index":100,"target_cost_index":120,"component_multipliers":{"Materials":2}})
    assert estimate["estimated_total"] == 264
    assert estimate["validation"]["measured_prediction_error"] is None
    assert estimate["scenario_range"] is None


def test_large_component_discrepancies_block_prediction_not_hidden_residuals():
    rows=CSVProcessor.process_csv_data('Account No.,Item,Materials,Labor,Total\n211,Part,1000,20,120')
    with pytest.raises(ValueError,match="not reconciled"):
        estimate_scenario(rows,{"currency":"USD"})


def test_scaling_requires_supported_range_and_source():
    settings = {"currency":"USD","reference_capacity_mw":100,"target_capacity_mw":200}
    with pytest.raises(ValueError,match="documented exponent"):
        estimate_scenario(reference(),settings)
    settings.update(scaling_exponent=0.8,min_scale_ratio=0.5,max_scale_ratio=2)
    estimate = estimate_scenario(reference(),settings)
    assert estimate["estimated_total"] == pytest.approx(120*2**0.8)
    assert CLIENT.post('/api/estimate-scenario',json={"data":reference(),**settings}).status_code == 400
    settings["scaling_source"] = "Test-only documented exponent and range"
    assert CLIENT.post('/api/estimate-scenario',json={"data":reference(),**settings}).status_code == 200
    settings["target_capacity_mw"] = 300
    with pytest.raises(ValueError,match="outside"):
        estimate_scenario(reference(),settings)


def test_user_ranges_are_not_confidence_intervals():
    result = estimate_scenario(reference(),{"currency":"USD","low_multiplier":.9,"high_multiplier":1.2})
    assert result["scenario_range"]["low"] == 108
    assert result["scenario_range"]["high"] == 144
    assert "not a statistical confidence interval" in result["scenario_range"]["interpretation"]
    material = next(s for s in result["sensitivity"] if s["driver"] == "Materials")
    assert (material["low"],material["high"]) == (110,130)


def records():
    # Synthetic known relationship verifies math only, not empirical accuracy.
    return [{"project_id":f"P{i}","capacity_mw":capacity,"total_cost":2e6*(capacity/100)**.75*(100+i)/100,
             "cost_index":100+i,"technology":"test","currency":"USD","cost_scope":"direct_construction","index_series":"test"}
            for i,capacity in enumerate([100,200,300,400,500,600])]


def settings():
    return {"target_capacity_mw":350,"reference_cost_index":100,"target_cost_index":110,
            "technology":"test","currency":"USD","cost_scope":"direct_construction","index_series":"test"}


def test_statistical_calibration_normalizes_and_holds_out_projects():
    result = estimate_statistical(records(),settings())
    assert result["coefficients"]["capacity_exponent"] == pytest.approx(.75)
    assert result["estimated_total"] == pytest.approx(2e6*3.5**.75*1.1)
    assert result["validation"]["mape_pct"] < 1e-8
    assert result["validation"]["method"] == "leave_one_project_out"
    assert len(result["validation"]["held_out_predictions"]) == 6


def test_measured_validation_reveals_noisy_costs_and_threshold_failure():
    rows = records(); rows[0]["total_cost"] *= 4
    result = estimate_statistical(rows,{**settings(),"max_validation_mape_pct":1})
    assert result["validation"]["mape_pct"] > 1
    assert result["validation"]["acceptable"] is False


@pytest.mark.parametrize("change", ["too_few","duplicate","technology","currency","cost_scope","index_series","same_capacity"])
def test_training_records_must_be_independent_and_comparable(change):
    rows = records()
    if change == "too_few": rows=rows[:2]
    elif change == "duplicate": rows[0]["project_id"]=rows[1]["project_id"]
    elif change == "same_capacity":
        for row in rows: row["capacity_mw"]=100
    else: rows[0][change]="incompatible"
    with pytest.raises(ValueError): estimate_statistical(rows,settings())


def test_statistical_extrapolation_is_not_silently_accepted():
    with pytest.raises(ValueError,match="outside observed"):
        estimate_statistical(records(),{**settings(),"target_capacity_mw":1000})


def lifecycle():
    return {"construction_schedule":[1000],"operating_years":2,"electrical_output_mw":.001,
            "capacity_factor":1,"discount_rate":0,"annual_fixed_opex":10,
            "variable_opex_per_kwh":.01,"fuel_cost_per_kwh":.005,"electricity_price_per_kwh":.1,
            "currency":"USD","price_year":2026,"discount_basis":"real"}


def test_lcoe_and_npv_reconcile_to_manual_annual_cashflows():
    result=analyze_lifecycle(lifecycle())
    assert result["present_value_generation_kwh"] == 17520
    assert result["present_value_cost"] == pytest.approx(1282.8)
    assert result["lcoe_per_kwh"] == pytest.approx(1282.8/17520)
    assert result["npv"] == pytest.approx(469.2)
    assert sum(row["net_cash_flow"] for row in result["annual_cash_flows"]) == pytest.approx(result["npv"])


def test_construction_schedule_terminal_costs_and_generation_degradation():
    params={**lifecycle(),"construction_schedule":[400,600],"decommissioning_cost":200,"salvage_value":50,"annual_degradation":.5}
    result=analyze_lifecycle(params)
    assert result["assumptions"]["first_operating_year"] == 2
    assert [r["generation_kwh"] for r in result["annual_cash_flows"]] == [0,0,8760,4380]
    assert result["annual_cash_flows"][-1]["terminal_net_cost"] == 150


def test_irr_known_root_and_discount_timing():
    params={**lifecycle(),"operating_years":1,"annual_fixed_opex":0,"variable_opex_per_kwh":0,"fuel_cost_per_kwh":0,"electricity_price_per_kwh":1100/8760,"discount_rate":.1}
    result=analyze_lifecycle(params)
    assert result["npv"] == pytest.approx(0,abs=1e-8)
    assert result["irr"] == pytest.approx(.1)


def test_multiple_sign_changes_do_not_claim_unique_irr():
    result=analyze_lifecycle({**lifecycle(),"decommissioning_cost":3000})
    assert result["irr"] is None
    assert "one sign change" in result["irr_note"]


@pytest.mark.parametrize("body", [{"capacity_factor":0},{"discount_rate":-1},{"electrical_output_mw":0},{"annual_fixed_opex":-1},{"construction_schedule":[-1000]},{"discount_basis":"unknown"}])
def test_invalid_economic_inputs_are_client_errors(body):
    response=CLIENT.post('/api/analyze-lifecycle',json={**lifecycle(),**body})
    assert 400 <= response.status_code < 500


def test_training_csv_and_all_three_model_endpoints():
    import csv,io
    data=records(); output=io.StringIO(); writer=csv.DictWriter(output,fieldnames=list(data[0])); writer.writeheader();writer.writerows(data)
    parsed=CLIENT.post('/api/process-training-csv',files={"file":("projects.csv",output.getvalue(),"text/csv")})
    assert parsed.status_code == 200
    assert CLIENT.post('/api/estimate-statistical',json={"records":parsed.json()["records"],**settings()}).status_code == 200
    assert CLIENT.post('/api/analyze-lifecycle',json=lifecycle()).status_code == 200
    assert CLIENT.post('/api/estimate-scenario',json={"data":reference(),"currency":"USD"}).status_code == 200


@pytest.mark.parametrize("csv_text", [
    "project_id,capacity_mw,total_cost,cost_index,technology,currency,cost_scope,index_series,total_cost\nP1,100,1000,100,test,USD,direct,test,2000\n",
    "project_id,capacity_mw,total_cost,cost_index,technology,currency,cost_scope,index_series\nP1,100,1000,100,test,USD,direct,test,2000\n",
])
def test_ambiguous_training_csv_columns_are_rejected(csv_text):
    response = CLIENT.post('/api/process-training-csv', files={"file":("projects.csv",csv_text,"text/csv")})
    assert response.status_code == 400


def test_js_export_keeps_factory_cost_column_for_msbr():
    import json, subprocess
    from backend.common.cost_data import analyze_cost_data
    text = 'Account No.,Item,Factory Cost,Materials,Labor,Total\n211,A,10,60,40,110'
    rows = CSVProcessor.process_csv_data(text, 'msbr')
    helper = Path(__file__).resolve().parents[2] / "frontend/tests/export-helper.cjs"
    proc = subprocess.run(["node", str(helper), "msbr"], input=json.dumps(rows), capture_output=True, text=True, check=True)
    rebuilt = CSVProcessor.process_csv_data(proc.stdout, 'msbr')
    before, after = analyze_cost_data(rows), analyze_cost_data(rebuilt)
    assert before["totals"]["Factory Cost"] == 10 and before["prediction_ready"] is True
    assert after["totals"] == before["totals"]
    assert after["prediction_ready"] == before["prediction_ready"]


def test_aace_class_5_accuracy_range_is_published_class_range():
    out = estimate_scenario(reference(), {"estimate_class": 5})
    ar = out["accuracy_range"]
    assert ar["class"] == 5 and ar["project_definition"] == "0% to 2%"
    assert ar["narrow"] == {"low": pytest.approx(96), "high": pytest.approx(156)}
    assert ar["wide"] == {"low": pytest.approx(60), "high": pytest.approx(240)}
    assert "80%" in ar["confidence_basis"] and "18R-97" in ar["confidence_basis"]
    assert "Rev. August 7, 2020" in ar["source"]
    assert len(ar["caveats"]) == 5
    text = " ".join(ar["caveats"])
    for word in ("contingency", "2–3", "scalation", "process", "risk analysis"):
        assert word in text


def test_no_estimate_class_leaves_rest_of_output_unchanged():
    without = estimate_scenario(reference(), {})
    with_class = estimate_scenario(reference(), {"estimate_class": 5})
    assert without["accuracy_range"] is None
    assert {k: v for k, v in without.items() if k != "accuracy_range"} == {k: v for k, v in with_class.items() if k != "accuracy_range"}


@pytest.mark.parametrize("bad", [0, 6, True])
def test_invalid_estimate_class_is_rejected(bad):
    with pytest.raises(ValueError, match="Estimate class must be an integer from 1 to 5"):
        estimate_scenario(reference(), {"estimate_class": bad})


def test_estimate_class_api_validation_and_response():
    for bad in (0, 6):
        assert CLIENT.post('/api/estimate-scenario', json={"data": reference(), "currency": "USD", "estimate_class": bad}).status_code == 422
    ok = CLIENT.post('/api/estimate-scenario', json={"data": reference(), "currency": "USD", "estimate_class": 5})
    assert ok.status_code == 200
    assert ok.json()["estimate"]["accuracy_range"]["class"] == 5


def test_aace_class_1_range_on_120():
    ar = estimate_scenario(reference(), {"estimate_class": 1})["accuracy_range"]
    assert ar["narrow"]["low"] == pytest.approx(116.4) and ar["narrow"]["high"] == pytest.approx(123.6)
    assert ar["wide"]["low"] == pytest.approx(108) and ar["wide"]["high"] == pytest.approx(138)


def test_estimate_class_rejects_coercible_non_integers():
    for bad in (True, "5", 5.0):
        r = CLIENT.post('/api/estimate-scenario', json={"data": reference(), "currency": "USD", "estimate_class": bad})
        assert r.status_code == 422, bad
