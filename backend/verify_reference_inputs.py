"""Upload every delivered reference to a running API and save numeric checks."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]


def verify(base_url, output):
    datasets = json.loads((ROOT / "inputs/manifest.json").read_text(encoding="utf-8"))["datasets"]
    report = {"checked_at_utc": datetime.now(timezone.utc).isoformat(), "base_url": base_url,
              "test": "live HTTP upload, metrics, chart and identity scenario", "datasets": []}
    with httpx.Client(base_url=base_url.rstrip("/"), timeout=30) as client:
        client.get("/api/health").raise_for_status()
        for dataset in datasets:
            content = (ROOT / "inputs" / dataset["path"]).read_bytes()
            response = client.post("/api/process-csv", data={"data_type": dataset["data_type"]},
                                   files={"file": (dataset["file"], content, "text/csv")})
            response.raise_for_status()
            parsed = response.json()
            rows, analysis = parsed["data"], parsed["analysis"]
            metrics = client.post("/api/calculate-metrics", json={"data": rows})
            metrics.raise_for_status()
            chart = client.post("/api/generate-chart-data", json={"data": rows})
            chart.raise_for_status()
            scenario = client.post("/api/estimate-scenario", json={"data": rows, **dataset["identity_settings"]})
            expected = dataset["expected_detail_total"]
            controls = analysis["controls"]
            checks = {
                "row_count": len(rows) == dataset["input_rows"],
                "detail_total": analysis["totals"]["Total"] == expected,
                "metrics_total": metrics.json()["metrics"]["total_cost"] == expected,
                "chart_total": chart.json()["chart_data"]["total"] == expected,
                "chart_parts": sum(chart.json()["chart_data"]["data"]) == expected,
                "single_control": len(controls) == 1,
                "control_total": len(controls) == 1 and controls[0]["reported_total"] == dataset["source_control_total"],
                "source_difference": len(controls) == 1 and controls[0]["difference"] == dataset["expected_difference"],
                "readiness": analysis["prediction_ready"] is dataset["expected_ready"],
                "scenario_status": scenario.status_code == (200 if dataset["expected_ready"] else 400),
            }
            if dataset["expected_ready"]:
                checks["identity_total"] = scenario.status_code == 200 and scenario.json()["estimate"]["estimated_total"] == expected
            else:
                checks["blocks_unreconciled_reference"] = scenario.status_code == 400 and "not reconciled" in scenario.json().get("detail", "")
            item = {"file": dataset["path"], "sha256": hashlib.sha256(content).hexdigest(),
                    "price_year": dataset["price_year"], "checks": checks, "passed": all(checks.values()),
                    "analysis": analysis, "scenario_status": scenario.status_code,
                    "scenario_result": scenario.json()}
            report["datasets"].append(item)
            print(f"{'PASS' if item['passed'] else 'FAIL'} {dataset['file']}: {analysis['totals']['Total']:,} USD ({dataset['price_year']}); scenario HTTP {scenario.status_code}")
    report["passed"] = all(item["passed"] for item in report["datasets"])
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\r\n")
    return report["passed"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--output", type=Path, default=ROOT / "outputs/test_results.json")
    args = parser.parse_args()
    raise SystemExit(0 if verify(args.base_url, args.output) else 1)
