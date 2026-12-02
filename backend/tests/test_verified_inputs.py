"""Exercise the delivered historical reference CSVs through the public API."""
import csv
import hashlib
import io
import json
from pathlib import Path
import subprocess
import zipfile

import pytest
from fastapi.testclient import TestClient

from backend.api_server import app

ROOT = Path(__file__).resolve().parents[2]
INPUTS = ROOT / "inputs"
DATASETS = json.loads((INPUTS / "manifest.json").read_text(encoding="utf-8"))["datasets"]
CLIENT = TestClient(app)


def upload(dataset, body=None):
    content = body if body is not None else (INPUTS / dataset["path"]).read_bytes()
    response = CLIENT.post("/api/process-csv", data={"data_type": dataset["data_type"]},
                           files={"file": (dataset["file"], content, "text/csv")})
    assert response.status_code == 200, response.text
    return response.json()


@pytest.mark.parametrize("dataset", DATASETS, ids=lambda d: d["file"])
def test_delivered_csv_reconciles_and_drives_public_endpoints(dataset):
    result = upload(dataset)
    rows, analysis = result["data"], result["analysis"]
    assert len(rows) == dataset["input_rows"]
    assert analysis["totals"]["Total"] == dataset["expected_detail_total"]
    assert analysis["prediction_ready"] is dataset["expected_ready"]
    assert len(analysis["controls"]) == 1
    control = analysis["controls"][0]
    assert control["reported_total"] == dataset["source_control_total"]
    assert control["difference"] == dataset["expected_difference"]
    assert control["matched"] is dataset["expected_ready"]
    assert rows[-1]["Row Type"] == "source_total"

    metrics = CLIENT.post("/api/calculate-metrics", json={"data": rows})
    assert metrics.status_code == 200, metrics.text
    assert metrics.json()["metrics"]["total_cost"] == dataset["expected_detail_total"]
    assert metrics.json()["metrics"]["cost_per_kw"] is None
    chart = CLIENT.post("/api/generate-chart-data", json={"data": rows})
    assert chart.status_code == 200, chart.text
    assert chart.json()["chart_data"]["total"] == dataset["expected_detail_total"]
    assert sum(chart.json()["chart_data"]["data"]) == dataset["expected_detail_total"]
    tree = CLIENT.post("/api/build-hierarchy", json={"data": rows, "data_type": dataset["data_type"]})
    assert tree.status_code == 200, tree.text

    response = CLIENT.post("/api/estimate-scenario", json={"data": rows, **dataset["identity_settings"]})
    if dataset["expected_ready"]:
        assert response.status_code == 200, response.text
        estimate = response.json()["estimate"]
        assert estimate["reference_total"] == estimate["estimated_total"] == dataset["expected_detail_total"]
        assert sum(estimate["by_category"].values()) == dataset["expected_detail_total"]
        assert estimate["assumptions"]["reference_year"] == dataset["price_year"]
        assert estimate["assumptions"]["target_year"] == dataset["price_year"]
        assert estimate["assumptions"]["cost_index_ratio"] == 1
        assert estimate["validation"]["measured_prediction_error"] is None
        if dataset["capacity_mw"] is None:
            assert estimate["cost_per_kw"] is None
    else:
        assert response.status_code == 400, response.text
        assert "not reconciled" in response.json()["detail"]
        assert {i["code"] for i in analysis["blocking_issues"]} == {
            "SOURCE_TOTAL_MISMATCH", "COMPONENT_TOTAL_MISMATCH"}


@pytest.mark.parametrize("dataset", DATASETS, ids=lambda d: d["file"])
def test_frontend_csv_export_preserves_source_rows_nulls_and_controls(dataset):
    original = upload(dataset)
    exported = subprocess.run(
        ["node", str(ROOT / "frontend/tests/export-helper.cjs"), dataset["data_type"]],
        input=json.dumps(original["data"]), capture_output=True, text=True, check=True)
    rebuilt = upload(dataset, exported.stdout.encode("utf-8"))
    assert rebuilt["data"] == original["data"]
    assert rebuilt["analysis"] == original["analysis"]


@pytest.mark.parametrize("dataset", DATASETS, ids=lambda d: d["file"])
def test_csv_matches_attachment_columns_and_retains_missing_components(dataset):
    content = (INPUTS / dataset["path"]).read_text(encoding="utf-8-sig")
    source = list(csv.DictReader(io.StringIO(content)))
    if dataset["data_type"] == "msbr":
        expected = ["Account No.", "Item", "Materials (dollars)", "Labor (dollars)", "Total (dollars)"]
        columns = {"Materials (dollars)": "Materials", "Labor (dollars)": "Labor"}
    else:
        expected = ["Account", "Account Description", "Factory Cost", "Site Labor Cost", "Site Material Cost", "Total Cost"]
        columns = {"Factory Cost": "Factory Cost", "Site Labor Cost": "Labor", "Site Material Cost": "Materials"}
    assert list(source[0]) == expected
    normalized = upload(dataset)["data"]
    for raw, row in zip(source, normalized, strict=True):
        for source_field, normalized_field in columns.items():
            if raw[source_field] == "":
                assert row[normalized_field] is None
            elif raw[source_field] == "0":
                assert row[normalized_field] == 0


def test_verified_source_account_codes_and_msbr_scope():
    by_name = {d["file"]: d for d in DATASETS}
    msbr = upload(by_name["MSBR_direct_base_1970USD.csv"])["data"]
    accounts = {r["Account No."] for r in msbr}
    assert "20" not in accounts
    assert not any(code.startswith("9") for code in accounts)
    assert "226.3" in accounts and "225.3" not in accounts
    assert "236" in accounts
    for name in ["AHTR_direct_2011USD.csv", "PWR12_BE_direct_2011USD.csv", "PWR12_BE_components_2011USD.csv"]:
        rows = {r["Account No."]: r for r in upload(by_name[name])["data"]}
        assert rows["233"]["Subcategory"] == "Condensing Systems"
        assert rows["234"]["Subcategory"] == "Feedwater Heating System"
    detailed = {r["Account No."]: r for r in upload(by_name["PWR12_BE_components_2011USD.csv"])["data"]}
    assert detailed["244"]["Factory Cost"] == 0
    assert all(detailed["265"][key] is None for key in ["Factory Cost", "Materials", "Labor"])


@pytest.mark.parametrize("folder", [INPUTS, ROOT / "research/msbr_ahtr_2026-10-14/deliverables"])
def test_delivered_artifacts_match_published_checksums(folder):
    for line in (folder / "SHA256SUMS.txt").read_text(encoding="utf-8-sig").splitlines():
        digest, name = line.split("  ", 1)
        assert hashlib.sha256((folder / name).read_bytes()).hexdigest() == digest, name


@pytest.mark.parametrize("archive,folder", [
    (INPUTS / "verified_input_files.zip", INPUTS),
    (ROOT / "research/msbr_ahtr_2026-10-14/MSBR_AHTR_reference_verified.zip", ROOT / "research/msbr_ahtr_2026-10-14/deliverables"),
])
def test_delivered_zip_contents_match_repository_artifacts(archive, folder):
    with zipfile.ZipFile(archive) as bundle:
        assert bundle.testzip() is None
        assert all("\\" not in member.orig_filename for member in bundle.infolist())
        expected = {line.split("  ", 1)[1] for line in (folder / "SHA256SUMS.txt").read_text(encoding="utf-8-sig").splitlines()}
        assert set(bundle.namelist()) == expected | {"SHA256SUMS.txt"}
        for name in bundle.namelist():
            assert bundle.read(name) == (folder / name).read_bytes(), name


def test_checksum_list_is_readable_by_standard_tools():
    # A UTF-8 BOM makes `sha256sum -c` skip the first entry while still exiting 0.
    assert not (INPUTS / "SHA256SUMS.txt").read_bytes().startswith(b"\xef\xbb\xbf")


def test_rebuilt_input_zip_is_platform_independent(tmp_path):
    from backend.package_reference_inputs import package
    package(tmp_path / "rebuilt.zip")
    with zipfile.ZipFile(tmp_path / "rebuilt.zip") as rebuilt, zipfile.ZipFile(INPUTS / "verified_input_files.zip") as published:
        assert {member.create_system for member in rebuilt.infolist()} == {0}
        assert [(m.filename, m.CRC, m.date_time, m.create_system, m.external_attr) for m in rebuilt.infolist()] == [
            (m.filename, m.CRC, m.date_time, m.create_system, m.external_attr) for m in published.infolist()]
