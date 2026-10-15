# ACCERT-Plus backend

Run from the **repository root**, not the backend directory:

```powershell
python -m pip install -r backend/requirements.txt
python -m uvicorn backend.api_server:app --host 127.0.0.1 --port 8000
```

Open http://localhost:8000/ for the portal and
http://localhost:8000/cost_models.html for the three model workflows. The UI is
served by the API, so its requests use the same origin. Interactive API docs are
at /api/docs, ReDoc at /api/redoc, and health at /api/health.

## Modules

- common/cost_data.py: Decimal money parsing, CSV header mapping, retained row roles,
  indexed account selection and source/component reconciliation.
- common/analysis.py: one selection policy for metrics, groups, hierarchy and charts.
- common/models.py: scenario estimates, independent-project calibration and annual economics.
- common/core.py: compatibility exports and legacy ACCERT text utilities.
- api_server.py: typed requests, upload limits, thread-pool execution and static UI.

## Main endpoints

| Endpoint | Function |
| --- | --- |
| POST /api/process-csv | Normalize MSBR/AHTR inputs, preserve rows and return analysis/warnings |
| POST /api/analyze-cost-data | Inspect normalized cost rows and reconciliation |
| POST /api/calculate-metrics | Selected cost totals and optional verified cost/kW |
| POST /api/generate-chart-data | Total, factory, materials or labor charts with explicit selection |
| POST /api/group-data | Category or account-level groups |
| POST /api/build-hierarchy | Existing-ancestor nested hierarchy without adding reported parent totals |
| POST /api/estimate-scenario | Reconciled reference costs with explicit indices/scaling/component drivers |
| POST /api/process-training-csv | Read independent-project outcome records |
| POST /api/estimate-statistical | Log-capacity cost calibration and held-out project validation |
| POST /api/analyze-lifecycle | Annual cash flows, LCOE, NPV and supported unique IRR |
| POST /api/process-accert | Legacy ACCERT table extraction; source cost units still require confirmation |

Uploads are UTF-8, limited to 8 MiB. Cost inputs are limited to 100,000 rows;
training is limited to 500 projects. Unexpected/missing data is not silently
zeroed. AHTR requires its factory-cost column.

See [Cost models and verification](../docs/COST_MODELS.md) for equations,
assumptions, limits and methodology references. These models are not trained or
externally validated on the two sample account files.

## Tests

```powershell
python -m pip install -r backend/requirements-dev.txt
python -m pytest -q
node --test frontend/tests/api-client.test.cjs frontend/tests/cost-models.test.cjs
python -m backend.benchmark_input --baseline dcaa9ed
```

Tests run without an external API server. Node.js is required for actual client
export round-trip tests. Original supplied fixtures are in tests/fixtures/.
Historical reference inputs are documented in [inputs/README.md](../inputs/README.md).
Use `python -m backend.package_reference_inputs` to rebuild their ZIP with
verified payloads and portable member paths.

Original project: Daeho Chang, Argonne National Laboratory (2025).
