import csv
import hashlib
from pathlib import Path

from fastapi.testclient import TestClient

from backend.api_server import app

FOLDER = Path(__file__).resolve().parents[2] / "research/us_lwr_eia0485_2026-11-11/deliverables"
TRAINING = FOLDER / "US_LWR_realized_overnight_1982USD_training.csv"
BASIS = {"technology": "US commercial LWR", "currency": "USD",
         "cost_scope": "Realized overnight construction cost excluding AFUDC",
         "index_series": "EIA-0485 constant 1982 USD"}


def _rows(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def test_published_checksums():
    for line in (FOLDER / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ", 1)
        assert hashlib.sha256((FOLDER / name).read_bytes()).hexdigest() == digest, name


def test_transcription_cross_checks_against_table_1():
    rows = _rows(FOLDER / "EIA0485_table_C2_transcription.csv")
    assert len(rows) == 75
    mismatched = []
    for row in rows:
        per_kwe = int(row["Realized Cost Constant 1982 USD"]) / int(row["Capacity MWe"]) / 1000
        matches = abs(per_kwe - float(row["Table 1 Printed 1982 USD per kWe"])) < 0.006
        assert (row["Cross-check"] == "match") == matches, row["Plant Name"]
        if not matches:
            mismatched.append(row["Plant Name"])
    assert mismatched == ["Byron 2"]
    realized = [(r["Plant Name"], r["Capacity MWe"], r["Realized Cost Constant 1982 USD"])
                for r in rows if r["Cost Status"] == "realized"]
    assert realized == [(r["project_id"], r["capacity_mw"], r["total_cost"]) for r in _rows(TRAINING)]
    assert len(realized) == 67


def test_training_file_runs_through_calibration_endpoints():
    client = TestClient(app)
    upload = client.post("/api/process-training-csv", files={"file": (TRAINING.name, TRAINING.read_bytes(), "text/csv")})
    assert upload.status_code == 200, upload.text
    assert upload.json()["independent_projects"] == 67
    response = client.post("/api/estimate-statistical", json={
        **BASIS, "records": upload.json()["records"], "target_capacity_mw": 1000,
        "reference_cost_index": 1, "target_cost_index": 1, "max_validation_mape_pct": 25})
    assert response.status_code == 200, response.text
    validation = response.json()["estimate"]["validation"]
    assert validation["independent_projects"] == 67
    assert round(validation["mape_pct"], 1) == 43.5
    assert validation["acceptable"] is False
