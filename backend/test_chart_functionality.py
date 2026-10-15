"""Chart configuration regression tests."""
import pytest
from fastapi.testclient import TestClient
from backend.api_server import app

@pytest.mark.parametrize("chart_type,cost_type,group_by,total", [
    ("pie","total","category",3600000),
    ("bar","materials","category",2400000),
    ("doughnut","labor","subcategory",1200000),
])
def test_chart_generation(chart_type,cost_type,group_by,total):
    rows = [
        {"Account No.":"221.1","Materials":1000000,"Labor":500000,"Total":1500000,"Category":"Reactor","Subcategory":"Primary"},
        {"Account No.":"221.2","Materials":800000,"Labor":400000,"Total":1200000,"Category":"Reactor","Subcategory":"Steam"},
        {"Account No.":"231.1","Materials":600000,"Labor":300000,"Total":900000,"Category":"Turbine","Subcategory":"Main"},
    ]
    response = TestClient(app).post("/api/generate-chart-data", json={
        "data":rows,"chart_type":chart_type,"cost_type":cost_type,"group_by":group_by})
    assert response.status_code == 200
    result = response.json()["chart_data"]
    assert result["total"] == total
    assert sum(result["data"]) == total
    assert len(result["colors"]) == len(result["labels"])
