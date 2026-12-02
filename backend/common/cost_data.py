"""Lossless CSV normalization and indexed selection of cost accounts."""
import csv
import io
import re
import math
from decimal import Decimal, InvalidOperation

FIELDS = ("Factory Cost", "Materials", "Labor", "Total")
CONTROL_TYPES = {"subtotal", "source_total", "heading"}
MAX_ROWS = 100_000
# Labels that name the whole-estimate total; section totals are deliberately not matched.
GRAND_TOTAL = re.compile(r"\s*(?:grand\s+totals?|total\s+(?:direct\s+(?:construction\s+)?)?costs?)\s*(?::|\(.*\)|(?:before|excluding|including|excl\.?|incl\.?)\b.*)?\s*", re.I | re.S)
BARE_TOTAL = re.compile(r"\s*totals?\s*:?\s*", re.I)


def decimal_value(value):
    """Preserve missing values; reject malformed/non-finite money rather than zero it."""
    if value is None:
        return None
    if isinstance(value, bool):
        raise ValueError("Boolean values are not costs")
    text = str(value).strip().replace("$", "").strip()
    if text.lower() in {"", "-", "--", "---", "—", "–", "n/a", "na", "null", "none"}:
        return None
    negative = text.startswith("(") and text.endswith(")")
    if negative:
        text = text[1:-1].strip()
    if not re.fullmatch(r"[+-]?(?:(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?", text):
        raise ValueError(f"Invalid numeric value: {value!r}")
    try:
        number = Decimal(text.replace(",", ""))
    except InvalidOperation as exc:
        raise ValueError(f"Invalid numeric value: {value!r}") from exc
    if not number.is_finite() or abs(number) > Decimal("1e18"):
        raise ValueError("Cost must be finite and no greater than 1e18 in magnitude")
    return -number if negative else number


def is_missing(value):
    """Null, or a blank/placeholder string in hand-built JSON; parsed rows already hold numbers or None."""
    return value is None or (isinstance(value, str) and decimal_value(value) is None)


def json_number(value):
    if value is None:
        return None
    if value == value.to_integral_value():
        return int(value)
    result = float(value)
    if not math.isfinite(result):
        raise ValueError("Result exceeds finite numeric limits")
    return result


def parent_candidates(account):
    """Account boundaries: 21/211/211A and 222/222.1/222.11."""
    account = str(account or "").strip()
    if "." in account:
        stem, suffix = account.rsplit(".", 1)
        for length in range(len(suffix) - 1, 0, -1):
            yield stem + "." + suffix[:length]
        yield stem
        account = stem
    for length in range(len(account) - 1, 1, -1):
        yield account[:length]


def account_parent(account):
    return next(parent_candidates(account), None)


def account_level(account):
    account = str(account or "").strip()
    if not account:
        return 0
    return 2 + sum(1 for _ in parent_candidates(account))


def categorize(account, data_type="msbr"):
    group = str(account or "")[:2]
    mapping = {
        "20": "Land and Structures", "21": "Structures and Site Facilities",
        "22": "Reactor Plant Equipment", "23": "Turbine Plant Equipment",
        "24": "Electrical Plant Equipment", "25": "Miscellaneous Plant Equipment",
        "26": "Special Materials", "91": "Indirect Costs",
        "92": "Engineering and Home Office", "93": "Insurance and Taxes",
        "94": "Interest During Construction",
    }
    # The provided AHTR COA differs from MSBR; do not invent a canonical title.
    if data_type == "ahtr" and group in {"25", "26"}:
        return f"Account Group {group}"
    return mapping.get(group, "Other")


def subcategory(account, item, data_type="msbr"):
    if data_type == "ahtr":
        # The supplied CSV uses 232/233, while ORNL/TM-2011/364 Table 49
        # uses 233/234 for these systems. Resolve the overlapping codes from
        # their source descriptions rather than relabelling verified accounts.
        if str(account or "") in {"232", "233", "234"}:
            description = str(item or "").lower()
            if "condensing" in description:
                return "Condensing Systems"
            if "feedwater" in description and "heating" in description:
                return "Feedwater Heating System"
        mapping = {
            "211": "Yardwork", "212": "Reactor Containment Building",
            "213": "Turbine Room and Heater Bay", "214": "Security Building",
            "215": "Primary Auxiliary Building and Tunnels", "216": "Waste Processing Building",
            "217": "Fuel Storage Building", "218": "Other Structures",
            "221": "Reactor Equipment", "222": "Main Heat Transfer Transport System",
            "223": "Safeguards System", "224": "Radwaste Processing",
            "225": "Fuel Handling and Storage", "226": "Other Reactor Plant Equipment",
            "227": "Reactor Instrumentation and Control", "228": "Reactor Plant Miscellaneous Items",
            "231": "Turbine Generator", "232": "Condensing Systems",
            "233": "Feedwater Heating System", "235": "Other Turbine Plant Equipment",
            "236": "Instrumentation and Control", "237": "Turbine Plant Miscellaneous Items",
            "241": "Switchgear", "242": "Station Service Equipment", "243": "Switchboards",
            "244": "Protective Equipment", "245": "Electric Structure and Wiring",
            "246": "Power and Control Wiring", "251": "Structures", "252": "Mechanical Equipment",
            "261": "Transportation and Lifting Equipment", "262": "Air, Water and Steam Service Systems",
            "263": "Communications Equipment", "264": "Furnishings and Fixtures",
            "265": "Waste Water Treatment Equipment",
        }
    else:
        mapping = {
            "211": "Site Improvement", "212": "Reactor Building", "213": "Turbine Building",
            "214": "Intake and Discharge", "218": "Auxiliary Buildings", "219": "Heat Rejection Stack",
            "221": "Reactor Equipment", "222": "Main Heat Transfer", "224": "Radioactive Waste",
            "225": "Nuclear Fuel Storage", "226": "Other Reactor Equipment",
            "227": "Instruments and Controls", "231": "Turbine Plant", "232": "Condensing Water",
            "233": "Condensers", "234": "Feedwater Heating", "235": "Other Turbine Equipment",
            "236": "Turbine Instruments", "241": "Switchgear", "242": "Station Service",
            "243": "Switchboards", "244": "Protective Equipment", "245": "Electric Structures",
            "246": "Wiring", "251": "Turbine Plant Hoists", "252": "Air and Water Services",
            "253": "Communications", "254": "Furnishing and Fixtures",
            "264": "Coolant Salt Inventory", "265": "Miscellaneous Materials",
        }
    return mapping.get(str(account or "")[:3], "General")


def _header_key(text):
    return re.sub(r"[^a-z0-9]", "", text.lower().lstrip("\ufeff"))


ALIASES = {
    "Account No.": {"accountno", "account", "accountnumber", "codeofaccount"},
    "Item": {"item", "description", "accountdescription"},
    "Factory Cost": {"factorycost", "factory"},
    "Materials": {"materials", "material", "materialcost", "materialsdollars", "sitematerialcost"},
    "Labor": {"labor", "laborcost", "labordollars", "sitelaborcost"},
    "Total": {"total", "totalcost", "totaldollars"},
    "Row Type": {"rowtype"}, "Row ID": {"rowid"}, "Parent": {"parent"},
    "Context Account": {"contextaccount"}, "Source Line": {"sourceline"},
}


class CSVProcessor:
    @staticmethod
    def parse_csv_line(line):
        return [value.strip() for value in next(csv.reader([line], strict=True))]

    @staticmethod
    def safe_float(value):
        result = decimal_value(value)
        return float(result) if result is not None else 0.0

    @staticmethod
    def process_csv_data(csv_text, data_type="msbr"):
        return CSVProcessor.process_csv_with_diagnostics(csv_text, data_type)["data"]

    @staticmethod
    def process_csv_with_diagnostics(csv_text, data_type="msbr"):
        data_type = data_type.lower()
        if data_type not in {"msbr", "ahtr"}:
            raise ValueError("data_type must be msbr or ahtr")
        reader = csv.reader(io.StringIO(csv_text.lstrip("\ufeff")), strict=True)
        try:
            header = next(reader)
        except StopIteration as exc:
            raise ValueError("Empty CSV file") from exc
        columns = {}
        for position, label in enumerate(header):
            key = _header_key(label)
            for field, names in ALIASES.items():
                if key in names:
                    if field in columns:
                        raise ValueError(f"Duplicate column for {field}")
                    columns[field] = position
        missing = {"Account No.", "Item", "Total"} - columns.keys()
        if missing:
            raise ValueError("Missing required columns: " + ", ".join(sorted(missing)))
        if data_type == "ahtr" and "Factory Cost" not in columns:
            raise ValueError("AHTR requires a Factory Cost column; MSBR exports are not AHTR inputs")
        rows, warnings, warning_counts = [], [], {}
        def add_warning(warning):
            warning_counts[warning["code"]] = warning_counts.get(warning["code"], 0) + 1
            if len(warnings) < 100:
                warnings.append(warning)
        last_account = ""
        seen_ids, explicit_roles = set(), set()
        try:
            for values in reader:
                if not any(v.strip() for v in values):
                    continue
                line = reader.line_num
                if len(rows) >= MAX_ROWS:
                    raise ValueError(f"CSV exceeds {MAX_ROWS} rows")
                if len(values) <= max(columns.values()):
                    raise ValueError(f"Row {line}: fewer fields than the header")
                if len(values) > len(header) and any(v.strip() for v in values[len(header):]):
                    raise ValueError(f"Row {line}: more fields than the header")
                read = lambda field: values[columns[field]].strip() if field in columns else ""
                account, item = read("Account No."), read("Item") or "[No description]"
                if account and not re.fullmatch(r"\d{2,}(?:\.\d+)?[A-Za-z]*", account):
                    raise ValueError(f"Row {line}: invalid account identifier {account!r}")
                money = {}
                for field in FIELDS:
                    try:
                        money[field] = json_number(decimal_value(read(field)))
                    except ValueError as exc:
                        raise ValueError(f"Row {line}, {field}: {exc}") from exc
                ambiguous_total = False
                control = re.search(r"subtotal\s+for\s+account\s+(\d{2,}(?:\.\d+)?[A-Za-z]*)", item, re.I)
                role = "account" if account else "detail"
                if control:
                    role = "subtotal"
                elif not account and GRAND_TOTAL.fullmatch(item):
                    role = "source_total"
                elif not account and re.search(r"\bsub[\s-]?totals?\b", item, re.I):
                    role = "subtotal"
                elif not account and BARE_TOTAL.fullmatch(item):
                    role = "source_total"
                elif not account and re.search(r"\btotals?\b", item, re.I):
                    # Section totals such as "Total Indirect Costs" are not the whole-estimate total.
                    role = "subtotal"
                    ambiguous_total = True
                elif all(money[field] is None for field in FIELDS):
                    role = "heading"
                if read("Row Type"):
                    role = read("Row Type")
                    if role not in {"account", "detail", "heading", "unpriced", "subtotal", "source_total"}:
                        raise ValueError(f"Row {line}: invalid Row Type")
                if ambiguous_total and not read("Row Type"):
                    add_warning({"code": "AMBIGUOUS_TOTAL_LABEL", "line": line,
                                 "message": f"Row {line}: unnumbered row {item!r} looks like a partial total; excluded from sums and not checked as the source total"})
                context = read("Context Account") or (account or last_account)
                parent = read("Parent") or (account_parent(account) if account else None)
                # Positional association is explicit metadata, not an invented account.
                if not account and role == "detail":
                    parent = parent or account_parent(last_account) or last_account or None
                    add_warning({"code": "UNCODED_DETAIL", "line": line,
                                     "message": f"Row {line}: unnumbered detail retained; context account {last_account or 'unknown'}"})
                row_id = read("Row ID") or f"row-{line}"
                if row_id in seen_ids:
                    raise ValueError(f"Row {line}: duplicate Row ID")
                seen_ids.add(row_id)
                if read("Row Type"):
                    explicit_roles.add(row_id)
                source_line = read("Source Line")
                if source_line and (not source_line.isdigit() or int(source_line) <= 0):
                    raise ValueError(f"Row {line}: invalid Source Line")
                rows.append({
                    "Account No.": account, "Item": item, **money,
                    "Row ID": row_id, "Row Type": role, "Source Line": int(source_line) if source_line else line,
                    "Source Type": data_type, "Context Account": context,
                    "Category": categorize(context, data_type), "Subcategory": subcategory(context, item, data_type),
                    "Level": account_level(account), "Parent": parent,
                    "Control Account": control.group(1) if control else None,
                })
                if account:
                    last_account = account
        except csv.Error as exc:
            raise ValueError(f"Row {reader.line_num}: malformed CSV: {exc}") from exc
        if not rows:
            raise ValueError("No data rows found in CSV")
        # A missing-price leaf is not a harmless heading or a measured zero.
        index = AccountIndex(rows)
        contextual_parents = {row["Context Account"] for row in rows if row["Row Type"] == "detail"}
        for row in rows:
            account = row["Account No."]
            if row["Row Type"] == "heading" and account and account not in index.non_leaf and account not in contextual_parents:
                row["Row Type"] = "unpriced"
            if row["Row Type"] == "unpriced":
                add_warning({"code": "UNPRICED_ACCOUNT", "line": row["Source Line"],
                                 "message": f"{'Account ' + account if account else 'Row ' + row['Row ID']} has no reported cost; it cannot be assumed free"})
        # A numbered leaf labelled as the whole-estimate total is a control, not one more cost item.
        cost_rows = [row for row in rows if row["Row Type"] in {"account", "detail", "unpriced"}]
        coded_totals = [row for row in cost_rows if row["Row Type"] == "account" and row["Row ID"] not in explicit_roles
                        and "total" in row["Item"].lower() and row["Account No."] not in index.non_leaf
                        and (GRAND_TOTAL.fullmatch(row["Item"]) or BARE_TOTAL.fullmatch(row["Item"]))]
        if len(coded_totals) < len(cost_rows):
            for row in coded_totals:
                row["Row Type"] = "source_total"
                add_warning({"code": "CODED_TOTAL_ROW", "line": row["Source Line"],
                             "message": f"Row {row['Source Line']}: account {row['Account No.']} {row['Item']!r} is labelled as the estimate total; "
                                        "it is checked against the retained detail and excluded from sums. Set Row Type to account if it is a cost item"})
        # Reported parent and subtotal amounts are never summed, so say when they disagree with the detail that is.
        detail_sums = {}
        for row in index.select():
            anchor = row["Account No."] or row["Context Account"]
            total = None if row["Total"] is None else Decimal(str(row["Total"]))
            for ancestor in [anchor] + list(parent_candidates(anchor)):
                entry = detail_sums.setdefault(ancestor, [Decimal(0), 0, False])
                entry[1] += 1
                if total is None:
                    entry[2] = True
                else:
                    entry[0] += total
        for row in rows:
            account = row["Account No."]
            if row["Row Type"] == "subtotal":
                target = row["Control Account"]
            else:
                target = account if row["Row Type"] == "account" and account in index.non_leaf else None
            entry = detail_sums.get(target)
            if row["Total"] is None or not entry or entry[2]:
                continue
            reported = Decimal(str(row["Total"]))
            difference = reported - entry[0]
            # Same allowance as the source-total check: one currency unit per retained row.
            if abs(difference) > entry[1]:
                add_warning({"code": "PARENT_TOTAL_MISMATCH", "line": row["Source Line"], "account": target,
                             "reported_total": json_number(reported), "detail_total": json_number(entry[0]),
                             "difference": json_number(difference),
                             "message": f"Row {row['Source Line']}: account {target} reports {json_number(reported):,} but its retained detail sums to "
                                        f"{json_number(entry[0]):,} (difference {json_number(difference):,}); sums use the detail"})
        omitted = sum(warning_counts.values()) - len(warnings)
        if omitted:
            warnings.append({"code": "ADDITIONAL_WARNINGS", "message": f"{omitted} additional row warnings; all source rows remain preserved", "counts": warning_counts})
        return {"data": rows, "warnings": warnings, "warning_counts": warning_counts}


class AccountIndex:
    """O(total identifier length + rows) ancestry/leaf lookup, no pairwise scans."""
    def __init__(self, rows):
        self.rows = rows
        self.by_account = {}
        for row in rows:
            account = str(row.get("Account No.", row.get("code_of_account", "")) or "").strip()
            if account:
                if account in self.by_account:
                    raise ValueError(f"Duplicate account: {account}")
                self.by_account[account] = row
        self.non_leaf = set()
        self.parents = {}
        for account in self.by_account:
            ancestors = [p for p in parent_candidates(account) if p in self.by_account]
            self.non_leaf.update(ancestors)
            self.parents[account] = ancestors[0] if ancestors else None

    def select(self, leaf_only=True):
        selected = []
        for row in self.rows:
            if row.get("Row Type") in CONTROL_TYPES:
                continue
            account = str(row.get("Account No.", row.get("code_of_account", "")) or "")
            if leaf_only and account and account in self.non_leaf:
                continue
            selected.append(row)
        return selected


def sum_field(rows, field):
    return sum((decimal_value(row.get(field)) or Decimal(0) for row in rows), Decimal(0))


def analyze_cost_data(rows):
    index = AccountIndex(rows)
    selected = index.select()
    totals = {field: json_number(sum_field(selected, field)) for field in FIELDS}
    controls, blocking, component_checks = [], [], []
    for row in selected:
        expected = FIELDS[:-1] if row.get("Source Type") == "ahtr" or not is_missing(row.get("Factory Cost")) else ("Materials", "Labor")
        reported = decimal_value(row.get("Total"))
        if reported is None or any(is_missing(row.get(field)) for field in expected):
            continue
        component_sum = sum((decimal_value(row[field]) for field in expected), Decimal(0))
        difference = reported - component_sum
        tolerance = max(Decimal(len(expected)), abs(reported) * Decimal("0.000001"))
        if difference:
            check = {"row": row.get("Row ID", row.get("Account No.")), "difference": json_number(difference),
                     "tolerance": json_number(tolerance), "matched": abs(difference) <= tolerance}
            component_checks.append(check)
            if not check["matched"]:
                blocking.append({"code": "COMPONENT_TOTAL_MISMATCH", "message":
                    f"Cost components do not reconcile for row {check['row']}", **check})
    computed = sum_field(selected, "Total")
    for row in rows:
        if row.get("Row Type") != "source_total" or is_missing(row.get("Total")):
            continue
        source = decimal_value(row["Total"])
        difference = source - computed
        # Whole-dollar source rounding may accumulate one unit per detail.
        tolerance = Decimal(max(len(selected), 1))
        control = {"line": row.get("Source Line"), "item": row.get("Item"),
                   "reported_total": json_number(source), "computed_total": json_number(computed),
                   "difference": json_number(difference), "tolerance": json_number(tolerance),
                   "matched": abs(difference) <= tolerance}
        controls.append(control)
        if not control["matched"]:
            blocking.append({"code": "SOURCE_TOTAL_MISMATCH", "message":
                f"Source total differs from retained detail by {json_number(difference):,}. Resolve source scope before prediction.", **control})
    missing_totals = [r.get("Row ID", r.get("Account No.")) for r in selected if is_missing(r.get("Total"))]
    if missing_totals:
        blocking.append({"code": "MISSING_TOTAL", "message": "Selected cost rows have missing totals", "rows": missing_totals})
    return {"totals": totals, "input_rows": len(rows), "cost_rows": len(selected),
            "excluded_control_or_parent_rows": len(rows) - len(selected),
            "missing_component_counts": {field: sum(is_missing(r.get(field)) for r in selected) for field in FIELDS[:-1]},
            "controls": controls, "component_checks": component_checks,
            "blocking_issues": blocking, "prediction_ready": not blocking}
