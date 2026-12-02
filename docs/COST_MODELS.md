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
detail sum. An unpriced leaf is not assumed free. Unnumbered rows are classified from their item text. Matching is
case-insensitive, in this order:

- An item matching `subtotal for account N` is a subtotal tied to that control
  account.
- A whole-estimate label is a source total checked against the retained detail.
  The whole item must be `Grand total(s)`, `Total cost(s)`, `Total direct
  cost(s)` or `Total direct construction cost(s)`, optionally followed only by a
  colon, a parenthetical such as `(TDC)` or `(USD)`, or a qualifier starting with
  `before`, `excluding`, `including`, `excl.` or `incl.`. Examples: `Grand Total
  (USD)`, `Total direct costs:`, `Total direct construction cost before
  contingency and spare parts`.
- `subtotal`, `sub-total` or `sub total`, singular or plural, is a subtotal.
- Exact `Total` or `Totals` (optional colon) is a source total, checked against
  the retained detail.
- Any other unnumbered row containing `total` or `totals` as a whole word is a
  subtotal. It is excluded from sums, is not checked as the source total, and
  raises an `AMBIGUOUS_TOTAL_LABEL` warning. Examples: `Total Indirect Costs`,
  `Total cost of indirect construction`, `Total direct costs of piping`, `Total
  field office labor`.

Subtotals and source totals are never added to the detail sum. An explicit Row
Type column overrides this inference and suppresses the warning.

Numbered rows keep their account role, with one exception. A numbered leaf whose
whole item is one of the whole-estimate labels above (for example `99, Total
direct cost`) is treated as the source total when the file has other cost rows,
and raises a `CODED_TOTAL_ROW` warning; set its Row Type to `account` to keep it
as a cost item. Per-account totals carried on numbered rows, such as `21, Total
for account 21`, remain cost items.

Reported parent and subtotal amounts are compared with the detail that is
actually summed. A priced parent account, or a `subtotal for account N` row,
whose amount differs from the retained detail beneath it by more than one
currency unit per retained row raises a non-blocking `PARENT_TOTAL_MISMATCH`
warning that gives both amounts. Sums always use the detail, so a partly
itemized account is reported rather than silently under-counted. The check is
skipped where a detail amount is missing; that case is already blocked.

Account numbers need at least two digits and at most one dot, with an optional
letter suffix (`21`, `211A`, `222.11`). Other identifiers reject the file with
the row number.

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
counts are returned. Whole-dollar source-total reconciliation allows one
currency unit per included detail row; component reconciliation allows the larger of one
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

### Estimate accuracy range (AACE class)

The optional `estimate_class` request field takes an integer from 1 to 5. When
it is given, the response includes an `accuracy_range` object. When it is
absent (or the Cost Models "AACE estimate class" select is blank),
`accuracy_range` is `null` and all other output is unchanged. Values outside
1–5, such as 0 or 6, return HTTP 422. Non-integer values, such as `true`, `"5"`
or `5.0`, also return HTTP 422.

| Field | Content |
| --- | --- |
| `class` | Requested class |
| `project_definition` | Project-definition range for that class |
| `confidence_basis` | Quoted basis, below |
| `narrow.low`, `narrow.high` | Bounds from the inner table values |
| `wide.low`, `wide.high` | Bounds from the outer table values |
| `source` | Full citation, below |
| `caveats` | Five fixed statements, below |

Each bound is calculated from the scenario's `estimated_total`:

```text
bound = estimated_total × (1 + percentage from the table)
```

Values from AACE International RP 18R-97, Table 1:

| Class | Project definition | Low range (narrow / wide) | High range (narrow / wide) |
| --- | --- | --- | --- |
| 5 | 0% to 2% | −20% / −50% | +30% / +100% |
| 4 | 1% to 15% | −15% / −30% | +20% / +50% |
| 3 | 10% to 40% | −10% / −20% | +10% / +30% |
| 2 | 30% to 75% | −5% / −15% | +5% / +20% |
| 1 | 65% to 100% | −3% / −10% | +3% / +15% |

Source: AACE International Recommended Practice No. 18R-97, *Cost Estimate
Classification System – As Applied in Engineering, Procurement, and Construction
for the Process Industries*, Rev. August 7, 2020, Table 1.

Quoted basis (RP 18R-97, p. 3):

> "typical percentage variation at an 80% confidence interval of actual costs
> from the cost estimate after application of appropriate contingency (typically
> to achieve a 50% probability of project cost overrun versus underrun) for given
> scope."

Table 1 gives a "range of ranges", not a single 80% interval. For a typical
estimate of the class with appropriate contingency, about 80% of outcomes fall
within an accuracy range lying somewhere between the narrow and the wide bounds,
depending on technology, complexity, reference data and contingency. The narrow
pair alone is not an 80% interval, and outcomes may still fall outside the
bounds. The RP also states that the table "does not preclude a specific actual project
result from falling inside or outside of the indicated range of ranges identified
in Table 1" (RP 18R-97, p. 4).

The API's `confidence_basis` field is a short summary of this quoted basis.

The `caveats` array always contains these five statements:

1. Reference inputs that exclude contingency are biased low relative to the P50
   basis AACE assumes, so the ≈80% coverage cannot be assumed for these bounds
   and errors are likely to skew upward.
2. For novel, complex or first-of-a-kind plants (or weak project systems), the
   high side may be 2–3 times the table high range. Basis (RP 18R-97, p. 4): "for
   weak project systems and complex or otherwise risky projects, the high ranges
   may be two to three times the high range indicated in Table 1".
3. Escalation, price-index and currency uncertainty are not included.
4. RP 18R-97 is a process-industry practice, not nuclear-specific (17R-97 is the
   generic RP).
5. This is a typical class range, not a project-specific risk analysis. Basis
   (RP 18R-97, p. 4): the range "should always be determined through risk
   analysis of the specific project".

No probability distribution or percentile is assumed. The bounds are table-based
typical ranges for the chosen class. They are not statistical confidence
intervals for the specific estimate.

Suggested classes for the shipped inputs. Files are in
`inputs/reference_costs/`; maturity labels are from
`research/msbr_ahtr_2026-10-14/deliverables/dataset_metadata.csv`. These are
suggestions; choosing a class is a user judgment.

| Input file | Metadata label | Suggested class |
| --- | --- | --- |
| `MSBR_direct_base_1970USD.csv` (MSBR) | Established-industry conceptual estimate | 5 |
| `AHTR_direct_2011USD.csv` (AHTR) | Preconceptual comparative estimate; mature-technology assumptions | 5 |
| `PWR12_BE_direct_2011USD.csv` (PWR12_BE) | EEDB 1987 comparison baseline escalated in 2011 report | Not assigned (user judgment) |
| `PWR12_BE_components_2011USD.csv` (PWR12_BE_COMPONENTS) | Detailed tables underlying comparison baseline | Not assigned (user judgment) |
| `MHTGR_SC_direct_1992USD.csv` (HTGR) | Target/NOAK plant; seventh steam-cycle plant | Not assigned (user judgment) |

All five shipped inputs exclude contingency (예비비), so caveat 1 applies to all
of them. `inputs/README.md` states this in Korean: MSBR is before contingency and
spare parts (예비비·예비품 반영 전); AHTR and PWR12 BE do not include contingency
(예비비를 포함하지 않습니다); and MHTGR-SC excludes indirect costs, contingency and
interest during construction.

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
- AACE International Recommended Practice 18R-97, *Cost Estimate Classification System – As Applied in Engineering, Procurement, and Construction for the Process Industries* (Rev. August 7, 2020), Table 1: class definitions and typical accuracy ranges for the optional AACE class.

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
