"""Traceable engineering estimates, held-out cost calibration and cash-flow analysis.

CSV account rows are not independent project training observations. Models never
infer plant capacity, an escalation index, or statistical confidence from them.
An optional AACE estimate class attaches a published typical accuracy range (AACE 18R-97); it is not a statistic fitted to these rows.
"""
import math
from decimal import Decimal
from .cost_data import AccountIndex, FIELDS, analyze_cost_data, decimal_value, json_number

AACE_18R97_SOURCE = ("AACE International Recommended Practice No. 18R-97, Cost Estimate Classification System \u2013 "
                     "As Applied in Engineering, Procurement, and Construction for the Process Industries, "
                     "Rev. August 7, 2020, Table 1")
AACE_18R97_CLASSES = {
    5: {"project_definition": "0% to 2%", "narrow_low": Decimal("-0.20"), "narrow_high": Decimal("0.30"),
        "wide_low": Decimal("-0.50"), "wide_high": Decimal("1.00")},
    4: {"project_definition": "1% to 15%", "narrow_low": Decimal("-0.15"), "narrow_high": Decimal("0.20"),
        "wide_low": Decimal("-0.30"), "wide_high": Decimal("0.50")},
    3: {"project_definition": "10% to 40%", "narrow_low": Decimal("-0.10"), "narrow_high": Decimal("0.10"),
        "wide_low": Decimal("-0.20"), "wide_high": Decimal("0.30")},
    2: {"project_definition": "30% to 75%", "narrow_low": Decimal("-0.05"), "narrow_high": Decimal("0.05"),
        "wide_low": Decimal("-0.15"), "wide_high": Decimal("0.20")},
    1: {"project_definition": "65% to 100%", "narrow_low": Decimal("-0.03"), "narrow_high": Decimal("0.03"),
        "wide_low": Decimal("-0.10"), "wide_high": Decimal("0.15")},
}
AACE_CONFIDENCE_BASIS = ("Per AACE International RP 18R-97 Rev. 2020-08-07 Table 1, these bounds are a range of ranges: "
                         "for a typical estimate of this class with appropriate contingency (typically to a 50% probability of "
                         "overrun versus underrun), about 80% of actual outcomes are expected to fall within an accuracy range "
                         "lying somewhere between the narrow bounds and the wide bounds, depending on technology, complexity, "
                         "reference data and contingency. The narrow pair is not itself an 80% interval, and outcomes may "
                         "still fall outside these bounds.")
AACE_CAVEATS = [
    "Reference inputs that exclude contingency are biased low relative to the P50 basis AACE assumes, so the \u224880% coverage cannot be assumed for these bounds and errors are likely to skew upward.",
    "For novel, complex or first-of-a-kind plants (or weak project systems), the high side may be 2\u20133 times the table high range.",
    "Escalation, price-index and currency uncertainty are not included.",
    "RP 18R-97 is a process-industry practice, not nuclear-specific (17R-97 is the generic RP).",
    "This is a typical class range, not a project-specific risk analysis.",
]


def _accuracy_range(estimate, estimate_class):
    if estimate_class is None:
        return None
    if isinstance(estimate_class, bool) or not isinstance(estimate_class, int) or not 1 <= estimate_class <= 5:
        raise ValueError("Estimate class must be an integer from 1 to 5")
    row = AACE_18R97_CLASSES[estimate_class]
    def bound(pct):
        return json_number(estimate * (1 + pct))
    return {"class": estimate_class, "project_definition": row["project_definition"],
            "confidence_basis": AACE_CONFIDENCE_BASIS,
            "narrow": {"low": bound(row["narrow_low"]), "high": bound(row["narrow_high"])},
            "wide": {"low": bound(row["wide_low"]), "high": bound(row["wide_high"])},
            "source": AACE_18R97_SOURCE, "caveats": list(AACE_CAVEATS)}


def _positive(value, name, allow_zero=False):
    result = decimal_value(value)
    if result is None or (result < 0 if allow_zero else result <= 0):
        raise ValueError(f"{name} must be {'nonnegative' if allow_zero else 'positive'}")
    return result


def estimate_scenario(data, settings):
    analysis = analyze_cost_data(data)
    if not analysis["prediction_ready"]:
        raise ValueError("Reference data is not reconciled: " + "; ".join(x["message"] for x in analysis["blocking_issues"]))
    rows = AccountIndex(data).select()
    baseline = sum((decimal_value(row["Total"]) for row in rows), Decimal(0))
    _positive(baseline, "Reference total")
    reference_index = _positive(settings.get("reference_cost_index", 1), "Reference cost index")
    target_index = _positive(settings.get("target_cost_index", 1), "Target cost index")
    index_ratio = target_index / reference_index
    reference_power, target_power = settings.get("reference_capacity_mw"), settings.get("target_capacity_mw")
    ratio = Decimal(1)
    if reference_power is not None or target_power is not None:
        ratio = _positive(target_power, "Target capacity") / _positive(reference_power, "Reference capacity")
    scale = Decimal(1)
    exponent = settings.get("scaling_exponent")
    if ratio != 1:
        if exponent is None or settings.get("min_scale_ratio") is None or settings.get("max_scale_ratio") is None:
            raise ValueError("Capacity changes require a documented exponent and supported min/max scale ratios")
        low = _positive(settings["min_scale_ratio"], "Minimum scale ratio")
        high = _positive(settings["max_scale_ratio"], "Maximum scale ratio")
        if low > high or not low <= ratio <= high:
            raise ValueError("Requested capacity is outside the supplied model scaling range")
        exponent = float(decimal_value(exponent))
        if not 0 <= exponent <= 2:
            raise ValueError("Scaling exponent must be between 0 and 2")
        scale = Decimal(str(float(ratio) ** exponent))
    multipliers = {field: _positive(settings.get("component_multipliers", {}).get(field, 1), field + " multiplier", True) for field in FIELDS}
    components = {field: Decimal(0) for field in FIELDS[:-1]}
    residual, estimate = Decimal(0), Decimal(0)
    by_category = {}
    for row in rows:
        known = {field: decimal_value(row.get(field)) or Decimal(0) for field in FIELDS[:-1]}
        unallocated = decimal_value(row["Total"]) - sum(known.values(), Decimal(0))
        predicted = (sum((known[field] * multipliers[field] for field in known), Decimal(0)) + unallocated * multipliers["Total"]) * index_ratio * scale
        estimate += predicted
        residual += unallocated * multipliers["Total"] * index_ratio * scale
        for field in known:
            components[field] += known[field] * multipliers[field] * index_ratio * scale
        category = row.get("Category", "Other")
        by_category[category] = by_category.get(category, Decimal(0)) + predicted
    fraction = float(settings.get("sensitivity_fraction", 0.1))
    _positive(estimate, "Scenario total")
    if not 0 < fraction < 1:
        raise ValueError("Sensitivity fraction must be between 0 and 1")
    sensitivity = [{"driver": field, "change_fraction": fraction,
                    "low": json_number(estimate - amount * Decimal(str(fraction))),
                    "high": json_number(estimate + amount * Decimal(str(fraction)))} for field, amount in components.items()]
    low_multiplier, high_multiplier = settings.get("low_multiplier"), settings.get("high_multiplier")
    bounds = None
    if low_multiplier is not None or high_multiplier is not None:
        low = _positive(low_multiplier, "Low scenario multiplier", True)
        high = _positive(high_multiplier, "High scenario multiplier")
        if low > 1 or high < 1:
            raise ValueError("Scenario bounds must enclose the base estimate")
        bounds = {"low": json_number(estimate * low), "high": json_number(estimate * high),
                  "interpretation": "User-specified scenario range, not a statistical confidence interval"}
    accuracy_range = _accuracy_range(estimate, settings.get("estimate_class"))
    return {"model": "reference_cost_scenario_v1", "reference_total": json_number(baseline),
            "estimated_total": json_number(estimate), "components": {k: json_number(v) for k, v in components.items()},
            "unallocated_or_rounding_cost": json_number(residual),
            "by_category": {k: json_number(v) for k, v in by_category.items()},
            "cost_per_kw": json_number(estimate / _positive(target_power, "Target capacity") / 1000) if target_power is not None else None,
            "assumptions": {"capacity_ratio": json_number(ratio), "scaling_exponent": exponent,
                            "cost_index_ratio": json_number(index_ratio), "currency": settings.get("currency"),
                            "cost_scope": settings.get("cost_scope", "unspecified"),
                            "reference_cost_index": json_number(reference_index), "target_cost_index": json_number(target_index),
                            "reference_capacity_mw": reference_power, "target_capacity_mw": target_power,
                            "min_scale_ratio": settings.get("min_scale_ratio"), "max_scale_ratio": settings.get("max_scale_ratio"),
                            "scaling_source": settings.get("scaling_source"),
                            "component_multipliers": {k: json_number(v) for k,v in multipliers.items()},
                            "reference_year": settings.get("reference_year"), "target_year": settings.get("target_year")},
            "scenario_range": bounds, "accuracy_range": accuracy_range, "sensitivity": sensitivity, "analysis": analysis,
            "validation": {"status": "assumption_based", "measured_prediction_error": None,
                           "message": "Not trained on project outcomes. Scaling assumptions and cost indices must come from comparable evidence."}}


def _fit(points):
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    mean_x, mean_y = sum(xs) / len(xs), sum(ys) / len(ys)
    variance = sum((x - mean_x) ** 2 for x in xs)
    if variance <= 1e-12:
        raise ValueError("Training capacities must vary")
    slope = sum((x - mean_x) * (y - mean_y) for x, y in points) / variance
    return mean_y - slope * mean_x, slope


def estimate_statistical(records, settings):
    if not 6 <= len(records) <= 500:
        raise ValueError("Calibration requires 6–500 independent project records; CSV account rows are not projects")
    ids = [row["project_id"] for row in records]
    if len(set(ids)) != len(ids):
        raise ValueError("Use one independent outcome per project_id; duplicate projects would leak into validation")
    reference_index = float(_positive(settings["reference_cost_index"], "Reference cost index"))
    required = ("technology", "currency", "cost_scope", "index_series")
    for field in required:
        if not str(settings.get(field, "")).strip():
            raise ValueError(f"Specify common {field} for comparable project records")
        if any(row[field] != settings[field] for row in records):
            raise ValueError(f"All training projects must share {field}; split incompatible datasets")
    capacities = [float(_positive(row["capacity_mw"], "Capacity")) for row in records]
    if len(set(capacities)) < 3:
        raise ValueError("At least three distinct observed capacities are required")
    costs = [float(_positive(row["total_cost"], "Actual project cost")) * reference_index / float(_positive(row["cost_index"], "Project cost index")) for row in records]
    points = [(math.log(capacity), math.log(cost)) for capacity, cost in zip(capacities, costs)]
    heldout = []
    for i, row in enumerate(records):
        intercept, slope = _fit(points[:i] + points[i+1:])
        predicted = math.exp(intercept + slope * points[i][0])
        heldout.append({"project_id": row["project_id"], "actual_normalized_cost": costs[i],
                        "predicted_normalized_cost": predicted, "absolute_error": abs(predicted - costs[i]),
                        "absolute_percentage_error": abs(predicted - costs[i]) / costs[i] * 100})
    intercept, slope = _fit(points)
    target_capacity = float(_positive(settings["target_capacity_mw"], "Target capacity"))
    if not min(capacities) <= target_capacity <= max(capacities):
        raise ValueError("Target capacity is outside observed training range; extrapolation is not validated")
    target_index = float(_positive(settings["target_cost_index"], "Target cost index"))
    estimate = math.exp(intercept + slope * math.log(target_capacity)) * target_index / reference_index
    if not math.isfinite(estimate):
        raise ValueError("Regression prediction is outside numeric limits")
    mae = sum(r["absolute_error"] for r in heldout) / len(heldout)
    mape = sum(r["absolute_percentage_error"] for r in heldout) / len(heldout)
    rmse = math.sqrt(sum(r["absolute_error"] ** 2 for r in heldout) / len(heldout))
    threshold = settings.get("max_validation_mape_pct")
    return {"model": "log_capacity_cost_regression_v1", "estimated_total": estimate,
            "cost_per_kw": estimate / (target_capacity * 1000),
            "coefficients": {"log_intercept": intercept, "capacity_exponent": slope},
            "assumptions": {**{field: settings[field] for field in required},
                            "reference_cost_index": reference_index, "target_cost_index": target_index,
                            "target_capacity_mw": target_capacity},
            "observed_capacity_range_mw": [min(capacities), max(capacities)],
            "validation": {"method": "leave_one_project_out", "independent_projects": len(records),
                           "mae": mae, "rmse": rmse, "mape_pct": mape, "held_out_predictions": heldout,
                           "acceptable": None if threshold is None else mape <= threshold,
                           "acceptance_threshold_mape_pct": threshold,
                           "message": "Measured on supplied projects only; this is not external future-project validation or a confidence interval."}}


def _npv(flows, rate):
    # Horner evaluation is more stable than powers for IRR root finding.
    value = 0.0
    for flow in reversed(flows):
        value = value / (1 + rate) + flow
    return value


def _irr(flows):
    signs = [1 if x > 0 else -1 for x in flows if x != 0]
    changes = sum(a != b for a, b in zip(signs, signs[1:]))
    if changes != 1:
        return None, "IRR requires one sign change; multiple or absent roots are not reported as a unique return"
    low, high = -0.99, 1.0
    left = _npv(flows, low)
    while left * _npv(flows, high) > 0 and high < 1024:
        high = high * 2 + 1
    if left * _npv(flows, high) > 0:
        return None, "No IRR root was bracketed in the supported range"
    for _ in range(100):
        mid = (low + high) / 2
        value = _npv(flows, mid)
        if (value > 0) == (left > 0):
            low = mid
        else:
            high = mid
    return (low + high) / 2, None


def analyze_lifecycle(settings):
    schedule = settings["construction_schedule"]
    if not schedule or len(schedule) > 15:
        raise ValueError("Supply 1–15 annual construction payments, starting at year 0")
    payments = [float(_positive(x, "Construction payment", True)) for x in schedule]
    if sum(payments) <= 0:
        raise ValueError("Construction cost must be positive")
    lifetime = int(settings["operating_years"])
    if not 1 <= lifetime <= 100:
        raise ValueError("Operating years must be between 1 and 100")
    power = float(_positive(settings["electrical_output_mw"], "Electrical output"))
    factor = float(settings["capacity_factor"])
    discount = float(settings["discount_rate"])
    degradation = float(settings.get("annual_degradation", 0))
    if not 0 < factor <= 1 or not 0 <= degradation < 1 or not -1 < discount <= 1:
        raise ValueError("Invalid capacity factor, degradation or discount rate")
    fixed = float(_positive(settings["annual_fixed_opex"], "Annual fixed OPEX", True))
    variable = float(_positive(settings["variable_opex_per_kwh"], "Variable OPEX/kWh", True))
    fuel = float(_positive(settings["fuel_cost_per_kwh"], "Fuel cost/kWh", True))
    tariff = float(_positive(settings["electricity_price_per_kwh"], "Electricity price/kWh", True))
    decommission = float(_positive(settings.get("decommissioning_cost", 0), "Decommissioning cost", True))
    salvage = float(_positive(settings.get("salvage_value", 0), "Salvage value", True))
    opex_growth, price_growth = float(settings.get("opex_escalation", 0)), float(settings.get("price_escalation", 0))
    if not -1 < opex_growth <= 1 or not -1 < price_growth <= 1:
        raise ValueError("Escalation rates must be greater than -1 and no greater than 1")
    rows, flows, pv_cost, pv_energy = [], [], 0.0, 0.0
    for year in range(len(payments) + lifetime):
        construction = payments[year] if year < len(payments) else 0.0
        operating_year = year - len(payments)
        energy = power * 1000 * 8760 * factor * (1 - degradation) ** operating_year if operating_year >= 0 else 0.0
        operating = (fixed + (variable + fuel) * energy) * (1 + opex_growth) ** operating_year if operating_year >= 0 else 0.0
        revenue = energy * tariff * (1 + price_growth) ** operating_year if operating_year >= 0 else 0.0
        terminal = decommission - salvage if year == len(payments) + lifetime - 1 else 0.0
        total_cost = construction + operating + terminal
        flow = revenue - total_cost
        denominator = (1 + discount) ** year
        pv_cost += total_cost / denominator
        pv_energy += energy / denominator
        flows.append(flow)
        rows.append({"year": year, "generation_kwh": energy, "construction_cost": construction,
                     "operating_and_fuel_cost": operating, "terminal_net_cost": terminal,
                     "revenue": revenue, "net_cash_flow": flow, "discounted_cash_flow": flow / denominator})
    npv = _npv(flows, discount)
    lcoe = pv_cost / pv_energy
    if not all(math.isfinite(x) for x in [npv, lcoe, pv_cost, pv_energy]):
        raise ValueError("Discounted results exceed numeric limits")
    irr, irr_note = _irr(flows)
    return {"model": "annual_unlevered_cashflow_v1", "npv": npv, "irr": irr, "irr_note": irr_note,
            "lcoe_per_kwh": lcoe, "lcoe_per_mwh": lcoe * 1000,
            "present_value_cost": pv_cost, "present_value_generation_kwh": pv_energy,
            "annual_cash_flows": rows,
            "assumptions": {**settings, "hours_per_year": 8760, "first_operating_year": len(payments),
                            "currency": settings["currency"], "price_year": settings["price_year"],
                            "discount_basis": settings["discount_basis"], "discount_timing": "end of year; construction starts at year 0",
                            "capital_cost_scope": settings.get("capital_cost_scope", "unspecified"),
                            "taxes_financing_subsidies": "excluded; unlevered pre-tax analysis"},
            "validation": {"status": "cashflow_calculation", "message": "Results depend on the supplied operating, price and financing-basis assumptions; no project prediction accuracy is claimed.",
                           "capital_scope_note": "Full-project economics require complete project capital costs. Direct construction or custom subsets omit any costs not explicitly supplied."}}
