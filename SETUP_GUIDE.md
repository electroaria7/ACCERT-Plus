# ACCERT-Plus setup and cost-model guide

Use Python 3.10+ and a modern browser; the verified environment uses Python 3.12.
Node.js is needed to run frontend and
cross-language regression tests.

## Start the application

Run these commands in the repository root:

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.venv\Scripts\python.exe -m uvicorn backend.api_server:app --host 127.0.0.1 --port 8000
```

On macOS/Linux, use .venv/bin/python instead.

- Portal: http://localhost:8000/
- Cost Models: http://localhost:8000/cost_models.html
- Health: http://localhost:8000/api/health
- API documentation: http://localhost:8000/api/docs

The API hosts the frontend. For pages served by the API itself, changing the
server port does not require rewriting the client URL. Pages opened from
`file://` or a `*.github.io` static host call `http://localhost:8000`; this
fallback is fixed at port 8000, so a backend on another port needs
`window.ACCERT_API_BASE_URL` for those pages. For any other separate frontend
hosting, set `window.ACCERT_API_BASE_URL` to the chosen API origin. It takes
priority over the defaults and must be set before `api-client.js` loads.
Configure the CSP to allow that origin as well. The standalone legacy pages
retain their original logic; use the backend-powered pages or Cost Models for
this workflow.

## Analyze a cost file

1. Open Cost Models, choose MSBR or AHTR and upload its UTF-8 CSV.
2. Inspect retained detail, factory/materials/labor composition and warnings.
3. Confirm the cost scope, currency, price basis and electrical capacity from
   source documentation before using normalized cost/kW or a model.
4. Download preserved CSV if needed. Parent, subtotal and source-total metadata
   survive the round trip; missing prices remain missing. The download always
   contains every loaded row, including on the table pages when a search filter
   is active, so a re-imported file reconciles like the original.

The supplied MSBR file has a source TDC mismatch. Its unnumbered detail is now
retained, but scenario estimation is blocked until its source scope is reconciled.
AHTR's factory costs are preserved. The two CSVs do not provide a verified plant
capacity or price year.

## Three modeling workflows

- **Scenario estimate:** explicit cost indices, capacity exponent/range/source
  and cost-component multipliers. No universal exponent or plant size is assumed.
  Optional ranges are user scenarios, not statistical confidence intervals.
  - Optional AACE estimate class (1–5) adds a sourced typical accuracy range;
    see [Cost models and verification](docs/COST_MODELS.md).
- **Project calibration:** upload at least six independent comparable project
  outcomes with capacity/cost/index metadata. Inspect held-out MAE/RMSE/MAPE;
  do not treat account rows as independent training projects.
- **Project economics:** supply annual construction payments, capacity factor,
  operating/fuel costs, selling price, life and discount assumptions. Review
  annual pre-tax, unlevered cash flows and LCOE/NPV/IRR. Full-project results need
  complete project capital costs, not a direct-construction subset.

Each result can be downloaded with its assumptions. An accepted estimate may
seed a construction payment, which must then be edited to the actual schedule.

Read [Cost models and verification](docs/COST_MODELS.md) for formulas and limits.

## Development verification

```powershell
.venv\Scripts\python.exe -m pip install -r backend/requirements-dev.txt
.venv\Scripts\python.exe -m pytest -q
node --test frontend/tests/api-client.test.cjs frontend/tests/cost-models.test.cjs
.venv\Scripts\python.exe -m backend.benchmark_input --baseline dcaa9ed
```

The benchmark compares only account selection on identical data, not total
upload latency. Model tests with synthetic outcomes check mathematics; empirical
future-project accuracy still requires real independent outcomes.

Historical source-year reference inputs, provenance, checksums and a deliberate
reconciliation failure are documented in [inputs/README.md](inputs/README.md).
The verifier (`backend/verify_reference_inputs.py`) writes its report to
`outputs/test_results.json` by default; `outputs/` is git-ignored. The published
`inputs/test_results.json` is replaced only when `--output
inputs/test_results.json` is passed explicitly, and that requires regenerating
`inputs/SHA256SUMS.txt` and the input ZIP.
Git preserves these hashed files without newline conversion. CI runs the backend,
data-integrity and frontend tests on pull requests and updates to main.
Rebuild the input ZIP with `python -m backend.package_reference_inputs`; it
checks the published file hashes and writes portable paths and platform-independent
archive metadata without changing CSVs.

Original project: Daeho Chang, Argonne National Laboratory (2025).
