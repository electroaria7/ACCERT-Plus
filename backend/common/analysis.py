"""Shared cost selection for metrics, groups, hierarchies and charts."""
from decimal import Decimal
from .cost_data import AccountIndex, CONTROL_TYPES, FIELDS, decimal_value, json_number, sum_field, account_level


class CostCalculator:
    @staticmethod
    def calculate_totals(data, use_leaf_only=True):
        selected = AccountIndex(data).select(use_leaf_only)
        return {"total_cost": json_number(sum_field(selected, "Total")),
                "total_materials": json_number(sum_field(selected, "Materials")),
                "total_labor": json_number(sum_field(selected, "Labor")),
                "total_factory": json_number(sum_field(selected, "Factory Cost")),
                "item_count": len(selected), "accounts_used": len(selected), "input_rows": len(data),
                "missing_total_count": sum(row.get("Total") is None for row in selected)}

    @staticmethod
    def calculate_cost_per_kw(total_cost, electrical_output_mw):
        power = decimal_value(electrical_output_mw)
        if power is None or power == 0:
            return {"cost_per_kw": None, "cost_per_kw_text": "-- /kW", "electrical_output_kw": None}
        if power < 0:
            raise ValueError("Electrical output must be positive when supplied")
        kw = power * 1000
        value = decimal_value(total_cost) / kw
        return {"cost_per_kw": json_number(value), "cost_per_kw_text": f"${value:,.2f}/kW",
                "electrical_output_kw": json_number(kw)}

    @staticmethod
    def calculate_account_percentages(account_no, item_data, all_data):
        selected = AccountIndex(all_data).select()
        siblings = [row for row in selected if str(row.get("Account No.") or row.get("Context Account", ""))[:2] == str(account_no)[:2]]
        if not siblings:
            return None
        materials, labor = sum_field(siblings, "Materials"), sum_field(siblings, "Labor")
        material_value, labor_value = decimal_value(item_data.get("Materials")), decimal_value(item_data.get("Labor"))
        return {"parent_account": str(account_no)[:2],
                "material_percent": f"{material_value / materials * 100:.1f}" if material_value is not None and materials else None,
                "labor_percent": f"{labor_value / labor * 100:.1f}" if labor_value is not None and labor else None,
                "parent_material_total": str(materials), "parent_labor_total": str(labor),
                "denominator": "retained leaf and unnumbered detail in the same account group"}


class HierarchyBuilder:
    @staticmethod
    def is_leaf_account(account_no, data):
        return str(account_no) not in AccountIndex(data).non_leaf

    @staticmethod
    def get_leaf_accounts(data):
        return AccountIndex(data).select()

    @staticmethod
    def build_hierarchical_structure(data):
        index = AccountIndex(data)
        nodes, rows = {}, {}
        for position, row in enumerate(data):
            account = str(row.get("Account No.", row.get("code_of_account", "")) or "")
            if row.get("Row Type") == "source_total" or (row.get("Row Type") == "subtotal" and not account):
                continue
            key = str(row.get("Account No.", row.get("code_of_account", "")) or row.get("Row ID") or f"row-{position}")
            if key in nodes:
                raise ValueError(f"Duplicate hierarchy identifier: {key}")
            nodes[key] = {"data": row, "children": {}, "expanded": False,
                          "level": row.get("Level", account_level(key)), "source_total": row.get("Total")}
            rows[key] = row
        roots = {}
        for key, node in nodes.items():
            account = str(rows[key].get("Account No.", rows[key].get("code_of_account", "")) or "")
            parent = index.parents.get(account) if account else rows[key].get("Parent")
            if parent not in index.by_account:
                parent = None
            if parent in nodes and parent != key:
                nodes[parent]["children"][key] = node
            else:
                roots[key] = node
        # Coded subtotals remain structural parents, while selection excludes them.
        # Preserve source values; never add descendants to an already-reported total.
        return roots

    @staticmethod
    def build_accert_hierarchy(data):
        return HierarchyBuilder.build_hierarchical_structure(data)


class GroupingEngine:
    @staticmethod
    def group_by_category(data, use_leaf_only=True):
        grouped = {}
        for row in AccountIndex(data).select(use_leaf_only):
            key = row.get("Category", "Other")
            group = grouped.setdefault(key, {"header": row, "children": [], "total_materials": Decimal(0),
                                            "total_labor": Decimal(0), "total_factory": Decimal(0), "total_cost": Decimal(0)})
            group["children"].append(row)
            for out, field in [("total_materials", "Materials"), ("total_labor", "Labor"),
                               ("total_factory", "Factory Cost"), ("total_cost", "Total")]:
                group[out] += decimal_value(row.get(field)) or Decimal(0)
        for group in grouped.values():
            for field in ["total_materials", "total_labor", "total_factory", "total_cost"]:
                group[field] = json_number(group[field])
        return grouped

    @staticmethod
    def group_by_level(data):
        result = {}
        for row in data:
            code = str(row.get("Account No.", row.get("code_of_account", "")) or row.get("Row ID", ""))
            result.setdefault(account_level(code), {})[code] = {"header": row, "children": [],
                "total_cost": json_number(decimal_value(row.get("Total", row.get("total_cost"))))}
        return result


class ChartDataGenerator:
    @staticmethod
    def generate_chart_data(data, chart_type="pie", cost_type="total", group_by="category", use_leaf_only=True, selected_row_ids=None):
        if chart_type not in {"pie", "bar", "doughnut"}:
            raise ValueError("Unsupported chart type")
        fields = {"total": "Total", "materials": "Materials", "labor": "Labor", "factory": "Factory Cost"}
        if cost_type not in fields or group_by not in {"category", "subcategory", "account"}:
            raise ValueError("Unsupported cost type or grouping")
        selected = AccountIndex(data).select(use_leaf_only)
        if selected_row_ids is not None:
            allowed = set(selected_row_ids)
            selected = [row for row in selected if row.get("Row ID", row.get("Account No.")) in allowed]
        groups = {}
        for row in selected:
            if group_by == "account":
                key = str(row.get("Account No.") or row.get("Row ID") or "Unnumbered detail")
            else:
                key = row.get("Category" if group_by == "category" else "Subcategory", "Other")
            groups[key] = groups.get(key, Decimal(0)) + (decimal_value(row.get(fields[cost_type])) or Decimal(0))
        colors = ["#FF6384", "#36A2EB", "#FFCE56", "#4BC0C0", "#9966FF", "#FF9F40", "#8c564b", "#7f7f7f"]
        return {"labels": list(groups), "data": [json_number(v) for v in groups.values()],
                "colors": [colors[i % len(colors)] for i in range(len(groups))],
                "total": json_number(sum(groups.values(), Decimal(0))), "chart_type": chart_type,
                "cost_type": cost_type, "group_by": group_by, "use_leaf_only": use_leaf_only,
                "missing_value_count": sum(row.get(fields[cost_type]) is None for row in selected)}

    @staticmethod
    def prepare_chart_data(data, chart_by, cost_type, selected_categories=None):
        # Compatibility adapter; one authoritative cost/selection implementation.
        rows = data if not selected_categories or "all" in selected_categories else [r for r in data if r.get("Category") in selected_categories]
        chart = ChartDataGenerator.generate_chart_data(rows, "bar", cost_type, chart_by)
        return {**chart, "total_data": chart["data"], "datasets": [{"label": cost_type.title(), "data": chart["data"], "backgroundColor": chart["colors"]}],
                "chart_info": {"grouping": chart_by, "cost_type": cost_type, "total_cost": chart["total"]}}
