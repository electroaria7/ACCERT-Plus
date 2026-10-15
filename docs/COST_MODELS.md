# Cost models and verification

The models separate **input reconstruction**, **assumption-based estimation**,
**empirical prediction validation**, and **annual cash-flow calculation**. A
correct calculation does not establish predictive accuracy for a future plant.

## Input analysis

CSV headers are mapped by name, including the supplied MSBR/AHTR variants.
Standard CSV quoting, multiline descriptions, scientific notation and accounting
negatives are supported. Missing prices remain null; malformed prices and short
rows are rejected with a row/column error. Unnumbered detail receives a stable
row ID without an invented account number. Source subtotals, section headings,
and grand totals remain available for audit and export but are not added to the
detail sum. An unpriced leaf is not assumed free.

The input-analysis table displays 100 rows per page without dropping rows from
calculations or exports. Repeated parser warnings retain exact code counts and
at most 100 individual messages plus a summary. Unknown component totals are
labelled unavailable; partial totals are labelled as known amounts.

An account index resolves existing ancestors and selects leaf accounts in
O(total identifier length + rows), replacing pairwise row comparisons. Metrics,
charts and groups share the selection policy. Anonymous detail is additional
cost, not a reason to discard the priced account immediately before it.
Coded subtotals remain structural parents in hierarchy output; their children
stay nested even though subtotal costs are excluded from detail selection.

Money is parsed and summed with Decimal. JSON uses numbers and retains null for
missing components. Source-total differences, component differences and input
counts are returned. Whole-dollar source-total reconciliation allows one source
unit per included detail; component reconciliation allows the larger of one
unit per component or one part per million of reported cost. All differences
and tolerances are visible. Large discrepancies block a reference estimate;
the engine does not replace an inconsistent source total with a fabricated tie.

### Supplied samples

The original fixtures are preserved in `backend/tests/fixtures/`.

| Sample | Retained rows | Detail total | Source check |
| --- | ---: | ---: | --- |
| MSBR | 96 | 1,090,795,690 | TDC 1,196,092,290 differs by 105,296,600; prediction blocked |
| AHTR | 45 | 2,945,939,425 | Parent 218 excluded from leaf sum; Factory Cost retained |

Both files lack verified electrical output and price year. The application no
longer supplies a guessed 320/1,000 MW in backend-powered CSV views. The old
standalone legacy pages keep their original calculations and should not be used
to compare results from this model workflow.

A filename or selected input layout does not establish the reactor technology,
cost scope, estimate maturity or current price basis. Internal reconciliation is
not source provenance verification. Verify those attributes independently before
using any sample as a plant cost baseline.

## 1. Reference-cost scenario

`POST /api/estimate-scenario`

For each retained row:

```text
unallocated = reported total − known factory − known materials − known labor
estimate = (factory × factory multiplier + materials × materials multiplier
          + labor × labor multiplier + unallocated × unallocated multiplier)
          × (target cost index / reference cost index)
          × (target capacity / reference capacity)^exponent
```

Capacity changes require the reference and target capacities, a documented
exponent, its applicable ratio range, and a source/justification. Requests outside
that range are rejected. There is no built-in universal nuclear-plant exponent.
NETL's scaling guidance is equipment/parameter specific; its fossil-plant
exponents are **not** transferred automatically to MSBR/AHTR.

Indices must belong to a comparable price basis; currency changes are not FX
conversion. Index 1/1 means no price adjustment. Missing price years stay unknown.
The reference cost scope is carried into the result. Factory/material/labor
driver sensitivities vary one multiplier while holding the others fixed. Low
and high ranges exist only when explicitly supplied and are **scenario bounds,
not statistical confidence intervals**. Identity settings reproduce the supplied
detail total, including source rounding/residual amounts.

## 2. Independent project calibration

`POST /api/process-training-csv`, then `POST /api/estimate-statistical`

Training columns:

```csv
project_id,capacity_mw,total_cost,cost_index,technology,currency,cost_scope,index_series
```

Supply actual outcomes from 6–500 independent projects, with at least three
observed capacities. Use one outcome per project ID. Technology, currency, cost
scope and index series must match the declared comparison basis. The two
uploaded account files are **not** a training set of independent projects.

```text
normalized cost = actual cost × reference index / project index
log(normalized cost) = intercept + exponent × log(capacity)
```

The exponent is fitted from the supplied projects. Every project is excluded
once, the model is refitted, and its held-out cost is predicted. Results include
each held-out prediction, MAE, RMSE and MAPE. An optional user-defined MAPE
acceptance threshold is evaluated. Duplicate projects, mixed comparison bases,
insufficient capacity variation and prediction outside the observed capacity
range are rejected.

Six records are an implementation minimum, not evidence of sufficient industry
coverage. Validation is on the supplied projects only. Future/project-site
accuracy, omitted cost drivers and dataset bias need separate assessment. The
tests use a synthetic known relationship to check the regression math; they do
not demonstrate real-world predictive accuracy.

## 3. Annual economics

`POST /api/analyze-lifecycle`

The construction payment array begins at year 0. Operations begin in the year
after the last construction payment. Each operating year generates:

```text
energy kWh = electrical MW × 1,000 × 8,760 × capacity factor
             × (1 − annual degradation)^operating-year-index
operating cost = (fixed annual OPEX + (variable OPEX/kWh + fuel/kWh) × energy)
                 × (1 + OPEX escalation)^operating-year-index
revenue = sales price/kWh × energy × (1 + price escalation)^operating-year-index
cash flow = revenue − construction − operating cost − terminal net cost
NPV = sum(cash flow at year t / (1 + discount rate)^t)
LCOE = PV(construction + operating + terminal costs) / PV(energy kWh)
```

Decommissioning cost minus salvage value is included in the final operating
year. LCOE is returned per kWh and MWh. IRR is the discount rate for zero NPV;
the solver does not claim a unique IRR when the cash-flow signs imply multiple
or absent roots. End-year discounting and a 365-day/8,760-hour year are explicit.

This is **unlevered, pre-tax** economics: financing, income taxes and subsidies
are excluded. Currency, price year, real/nominal discount basis and capital cost
scope are recorded. Full-project LCOE requires complete project capital costs;
direct-construction inputs alone omit any owner/engineering/other costs not
explicitly added. The user must supply operating performance, fuel, sales price,
discount and escalation assumptions; they are not inferred from the two CSVs.

## Verification and limits

```powershell
python -m pytest -q
node --test frontend/tests/api-client.test.cjs frontend/tests/cost-models.test.cjs
python -m backend.benchmark_input --baseline dcaa9ed
```

Tests cover actual sample totals and JS export round trips; malformed inputs;
selection consistency; known scaling and held-out regression relationships;
manual NPV/LCOE/IRR cases; construction timing and missing/invalid assumptions;
and model-form event flows with a minimal test DOM. These are not browser layout,
accessibility or actual Chart.js rendering checks. Uploads are limited to 8 MiB
and 100,000 cost rows. Statistical training is limited to 500 project records.

## Method references

- [GAO Cost Estimating and Assessment Guide, GAO-20-195G](https://www.gao.gov/products/gao-20-195g): technical baseline, assumptions, validation and sensitivity analysis.
- [DOE/NETL Capital Cost Scaling Methodology, Revision 4a](https://www.osti.gov/biblio/1893821): parameter-specific scaling exponents and applicable ranges.
- [NLR/NREL SAM financial models](https://sam.nlr.gov/financial-models.html): cash-flow-based LCOE, NPV and IRR examples.

These sources inform methodology. They supply no verified MSBR/AHTR power,
price indices, scope reconciliation or project outcome training data here.

## Historical reference inputs

The subsequently verified source-year input set is in
[inputs/README.md](../inputs/README.md). Its manifest distinguishes technology,
price year and included costs; the six-column parser choice also supports PWR
and MHTGR inputs and does not classify them as AHTR technology. Delivered files
and ZIP contents are checked against their published hashes in regression tests.
These conceptual/reference estimates are not independent actual project outcomes
for empirical calibration. The original attachment fixtures remain unchanged.
