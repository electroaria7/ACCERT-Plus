"""
Consolidated core library for ACCERT-Plus backend
Combines utilities, data processors, hierarchy builders, and calculators.
"""

from typing import List, Dict, Any, Tuple, Union, Optional, Set
import re
import csv


# ---------------------------
# Utilities (from utils.py)
# ---------------------------

def format_value(value: Union[float, int], include_symbol: bool = True) -> str:
    """
    Dynamic value formatting function for currency display
    """
    if value == 0 or not isinstance(value, (int, float)) or value != value:
        return '$0' if include_symbol else '0'

    abs_value = abs(value)

    if abs_value >= 1_000_000_000:
        formatted_value = value / 1_000_000_000
        suffix = 'B'
    elif abs_value >= 1_000_000:
        formatted_value = value / 1_000_000
        suffix = 'M'
    elif abs_value >= 1_000:
        formatted_value = value / 1_000
        suffix = 'K'
    else:
        formatted_value = value
        suffix = ''

    formatted_str = f"{formatted_value:.2f}".rstrip('0').rstrip('.')
    return f"${formatted_str}{suffix}" if include_symbol else f"{formatted_str}{suffix}"


def get_display_unit(values: List[Union[float, int]]) -> str:
    """Get appropriate unit for display purposes based on max value"""
    if not values:
        return 'dollars'

    max_value = max(abs(v) for v in values if isinstance(v, (int, float)) and v == v)

    if max_value >= 1_000_000_000:
        return 'billions'
    elif max_value >= 1_000_000:
        return 'millions'
    elif max_value >= 1_000:
        return 'thousands'
    else:
        return 'dollars'


def categorize_account(account_no: str) -> str:
    """Categorize an account number based on ACCERT classification system"""
    if not account_no:
        return 'Other'

    account_str = str(account_no)

    if account_str.startswith('20'):
        return 'Land and Structures'
    elif account_str.startswith('21'):
        return 'Structures and Site Facilities'
    elif account_str.startswith('22'):
        return 'Reactor Plant Equipment'
    elif account_str.startswith('23'):
        return 'Turbine Plant Equipment'
    elif account_str.startswith('24'):
        return 'Electrical Plant Equipment'
    elif account_str.startswith('25'):
        return 'Miscellaneous Plant Equipment'
    elif account_str.startswith('26'):
        return 'Special Materials'
    elif account_str.startswith('91'):
        return 'Indirect Costs'
    elif account_str.startswith('92'):
        return 'Engineering and Home Office'
    elif account_str.startswith('93'):
        return 'Insurance and Taxes'
    elif account_str.startswith('94'):
        return 'Interest During Construction'
    else:
        return 'Other'


def create_subcategory(account_no: str, item: str = "") -> str:
    """Create subcategory based on account number and item description"""
    if not account_no:
        return 'Other'

    account_str = str(account_no)

    subcategory_map = {
        '211': 'Site Improvement',
        '212': 'Reactor Building',
        '213': 'Turbine Building',
        '214': 'Intake and Discharge',
        '218': 'Auxiliary Buildings',
        '219': 'Heat Rejection Stack',
        '221': 'Reactor Equipment',
        '222': 'Main Heat Transfer',
        '224': 'Radioactive Waste',
        '225': 'Nuclear Fuel Storage',
        '226': 'Other Reactor Equipment',
        '227': 'Instruments and Controls',
        '231': 'Turbine Plant',
        '232': 'Condensing Water',
        '233': 'Condensers',
        '234': 'Feedwater Heating',
        '235': 'Other Turbine Equipment',
        '236': 'Turbine Instruments',
        '241': 'Switchgear',
        '242': 'Station Service',
        '243': 'Switchboards',
        '244': 'Protective Equipment',
        '245': 'Electric Structures',
        '246': 'Wiring',
        '251': 'Turbine Plant Hoists',
        '252': 'Air and Water Services',
        '253': 'Communications',
        '254': 'Furnishing and Fixtures',
        '264': 'Coolant Salt Inventory',
        '265': 'Miscellaneous Materials'
    }

    for prefix, subcategory in subcategory_map.items():
        if account_str.startswith(prefix):
            return subcategory

    return 'General'


def get_account_level(account_no: str) -> int:
    """Determine the hierarchical level of an account"""
    if not account_no:
        return 0

    account_str = str(account_no).strip()
    if not account_str:
        return 0

    if len(account_str) <= 2:
        return 2
    elif len(account_str) == 3:
        return 3
    else:
        return 4


def get_parent_account(account_no: str) -> str:
    """Get the parent account number for hierarchical structure"""
    if not account_no:
        return None

    account_str = str(account_no).strip()

    # For accounts like 218A, parent is 218
    if len(account_str) > 3 or re.search(r'[A-Z]', account_str):
        return account_str[:-1]

    if len(account_str) == 3:
        return account_str[:2]

    return None


def get_parent_account_code(account_no: str) -> str:
    """Get the parent account code (first 2 digits) for percentage calculations"""
    if not account_no:
        return None

    account_str = str(account_no)
    if len(account_str) <= 2:
        return account_str

    return account_str[:2]


def extract_power_output_from_text(text_content: str) -> Dict[str, Any]:
    """Extract electrical and thermal power output from ACCERT file content"""
    electrical_mw = 0
    thermal_mw = 0

    electrical_patterns = [
        r'electrical\s+output[:\s]+([0-9.,]+)\s*MW',
        r'electric\s+power[:\s]+([0-9.,]+)\s*MW',
        r'net\s+electrical[:\s]+([0-9.,]+)\s*MW',
        r'power\s+output[:\s]+([0-9.,]+)\s*MW',
        r'electrical\s+capacity[:\s]+([0-9.,]+)\s*MW',
        r'electric[:\s]+([0-9.,]+)\s*MW'
    ]

    thermal_patterns = [
        r'thermal\s+output[:\s]+([0-9.,]+)\s*MW',
        r'thermal\s+power[:\s]+([0-9.,]+)\s*MW',
        r'reactor\s+thermal[:\s]+([0-9.,]+)\s*MW',
        r'thermal\s+capacity[:\s]+([0-9.,]+)\s*MW',
        r'thermal[:\s]+([0-9.,]+)\s*MW'
    ]

    for pattern in electrical_patterns:
        match = re.search(pattern, text_content, re.IGNORECASE)
        if match:
            electrical_mw = float(match.group(1).replace(',', ''))
            break

    for pattern in thermal_patterns:
        match = re.search(pattern, text_content, re.IGNORECASE)
        if match:
            thermal_mw = float(match.group(1).replace(',', ''))
            break

    electrical_display = f"{electrical_mw:,.0f} MW" if electrical_mw > 0 else "-- MW"
    thermal_display = f"{thermal_mw:,.0f} MW" if thermal_mw > 0 else "-- MW"

    return {
        'electrical': electrical_display,
        'thermal': thermal_display,
        'electrical_mw': electrical_mw,
        'thermal_mw': thermal_mw
    }


# ------------------------------------
# Data processing (from data_processor)
# ------------------------------------

class CSVProcessor:
    """Handles CSV file processing for MSBR/AHTR cost data"""

    @staticmethod
    def parse_csv_line(line: str) -> List[str]:
        """Parse a CSV line with proper comma handling"""
        result = []
        current = ''
        in_quotes = False

        for char in line:
            if char == '"':
                in_quotes = not in_quotes
            elif char == ',' and not in_quotes:
                result.append(current.strip())
                current = ''
            else:
                current += char

        result.append(current.strip())
        return result

    @staticmethod
    def safe_float(value: str) -> float:
        """Safely convert string value to float, handling common placeholder values"""
        if not value or not isinstance(value, str):
            return 0.0

        cleaned = value.strip()

        if cleaned in ['-', '--', '---', 'N/A', 'n/a', 'NA', 'null', 'NULL', 'None', '']:
            return 0.0

        cleaned = re.sub(r'[^\d.-]', '', cleaned)

        if not cleaned or cleaned == '-':
            return 0.0

        try:
            return float(cleaned)
        except (ValueError, TypeError):
            return 0.0

    @staticmethod
    def process_csv_data(csv_text: str, data_type: str = "msbr") -> List[Dict[str, Any]]:
        """Process CSV data for MSBR/AHTR cost analysis"""
        lines = csv_text.split('\n')
        if not lines:
            raise ValueError("Empty CSV file")

        headers = [h.strip() for h in lines[0].split(',')]
        processed_data = []

        for i, line in enumerate(lines[1:], 1):
            line = line.strip()
            if not line:
                continue

            values = CSVProcessor.parse_csv_line(line)

            if data_type.lower() == "msbr":
                if len(values) >= 5:
                    account_no = values[0]
                    item = values[1] or '[No description]'
                    materials = CSVProcessor.safe_float(values[2])
                    labor = CSVProcessor.safe_float(values[3])
                    total = CSVProcessor.safe_float(values[4])

                    if account_no:
                        processed_data.append({
                            'Account No.': account_no,
                            'Item': item,
                            'Materials': materials,
                            'Labor': labor,
                            'Total': total,
                            'Category': categorize_account(account_no),
                            'Subcategory': create_subcategory(account_no, item),
                            'Level': get_account_level(account_no),
                            'Parent': get_parent_account(account_no)
                        })
            else:
                if len(values) >= 6:
                    account_no = values[0]
                    item = values[1] or '[No description]'
                    factory_cost = CSVProcessor.safe_float(values[2])
                    labor_cost = CSVProcessor.safe_float(values[3])
                    material_cost = CSVProcessor.safe_float(values[4])
                    total_cost = CSVProcessor.safe_float(values[5])

                    if account_no:
                        processed_data.append({
                            'Account No.': account_no,
                            'Item': item,
                            'Factory Cost': factory_cost,
                            'Materials': material_cost,
                            'Labor': labor_cost,
                            'Total': total_cost,
                            'Category': categorize_account(account_no),
                            'Subcategory': create_subcategory(account_no, item),
                            'Level': get_account_level(account_no),
                            'Parent': get_parent_account(account_no)
                        })

        if not processed_data:
            raise ValueError("No valid data rows found in CSV")

        return processed_data


class ACCERTProcessor:
    """Handles ACCERT output file processing"""

    @staticmethod
    def extract_table_from_text(text_content: str) -> Tuple[List[str], List[List[str]]]:
        """Extract table data from ACCERT output text"""
        lines = text_content.split('\n')
        header = []
        data_rows = []

        header_keyword = 'code_of_account'
        header_index = -1

        for i, line in enumerate(lines):
            if header_keyword in line and '|' in line:
                header_index = i
                break

        if header_index == -1:
            raise ValueError(f"Could not find table header with keyword '{header_keyword}'")

        header_line = lines[header_index]
        header = [h.strip() for h in header_line.split('|') if h.strip()]

        for i in range(header_index + 2, len(lines)):
            line = lines[i].strip()
            if line.startswith('+--'):
                break

            if '|' in line:
                row = [item.strip() for item in line.split('|') if item.strip()]
                if len(row) == len(header):
                    data_rows.append(row)

        if not data_rows:
            raise ValueError('No data rows were found in the table')

        return header, data_rows

    @staticmethod
    def process_accert_data(header: List[str], data_rows: List[List[str]]) -> List[Dict[str, Any]]:
        """Process ACCERT data into structured format"""
        processed_data = []
        for row in data_rows:
            row_data = {}
            for col, value in zip(header, row):
                row_data[col] = value
            processed_data.append(row_data)
        return processed_data

    @staticmethod
    def get_level_from_code(code: str) -> int:
        """Get hierarchical level from ACCERT account code"""
        digits = re.sub(r'\D', '', code)
        return len(digits) - 1

    @staticmethod
    def get_parent_code(code: str) -> str:
        """Get parent code for ACCERT hierarchical structure"""
        level = ACCERTProcessor.get_level_from_code(code)
        if level <= 0:
            return None
        return code[:level]


def validate_file_content(content: str, file_type: str) -> Dict[str, Any]:
    """Validate file content and return validation result"""
    result = {
        'is_valid': False,
        'message': '',
        'content_preview': content[:500] if content else '',
        'line_count': 0,
        'estimated_rows': 0
    }

    if not content or not content.strip():
        result['message'] = 'File appears to be empty'
        return result

    lines = content.split('\n')
    result['line_count'] = len(lines)

    if file_type.lower() == 'csv':
        non_empty_lines = [line for line in lines if line.strip()]
        result['estimated_rows'] = max(0, len(non_empty_lines) - 1)

        if len(non_empty_lines) < 2:
            result['message'] = 'CSV file must have at least a header and one data row'
            return result

        header_line = non_empty_lines[0]
        if ',' not in header_line:
            result['message'] = 'File does not appear to be a valid CSV (no commas found in header)'
            return result

        result['is_valid'] = True
        result['message'] = f"Valid CSV file with {result['estimated_rows']} data rows"

    elif file_type.lower() == 'accert':
        header_found = any('code_of_account' in line for line in lines)
        table_structure = any('|' in line for line in lines)

        if not header_found:
            result['message'] = 'File does not appear to be a valid ACCERT output (no code_of_account found)'
            return result

        if not table_structure:
            result['message'] = 'File does not appear to have table structure (no pipe separators found)'
            return result

        data_lines = 0
        header_found_flag = False
        for line in lines:
            if 'code_of_account' in line and '|' in line:
                header_found_flag = True
                continue
            if header_found_flag and '|' in line and not line.strip().startswith('+'):
                data_lines += 1

        result['estimated_rows'] = data_lines
        result['is_valid'] = True
        result['message'] = f'Valid ACCERT output file with approximately {data_lines} data rows'

    return result


# ----------------------------------------
# Calculation engine (from calculation_engine)
# ----------------------------------------

class CostCalculator:
    """Handles cost calculations and metrics"""

    @staticmethod
    def calculate_totals(data: List[Dict[str, Any]], use_leaf_only: bool = True) -> Dict[str, float]:
        """Calculate total costs for materials, labor, and overall"""
        if use_leaf_only:
            data = HierarchyBuilder.get_leaf_accounts(data)

        total_cost = sum(row.get('Total', 0) for row in data)
        total_materials = sum(row.get('Materials', 0) for row in data)
        total_labor = sum(row.get('Labor', 0) for row in data)
        total_factory = sum(row.get('Factory Cost', 0) for row in data)

        return {
            'total_cost': total_cost,
            'total_materials': total_materials,
            'total_labor': total_labor,
            'total_factory': total_factory,
            'item_count': len(data)
        }

    @staticmethod
    def calculate_cost_per_kw(total_cost: float, electrical_output_mw: float) -> Dict[str, Any]:
        """Calculate cost per kilowatt"""
        if electrical_output_mw <= 0:
            return {
                'cost_per_kw': 0,
                'cost_per_kw_text': '-- /kW',
                'electrical_output_kw': 0
            }

        electrical_output_kw = electrical_output_mw * 1000
        cost_per_kw = total_cost / electrical_output_kw

        if cost_per_kw >= 1000:
            cost_per_kw_text = f"{format_value(cost_per_kw, False)}/kW"
        else:
            cost_per_kw_text = f"${cost_per_kw:.2f}/kW"

        return {
            'cost_per_kw': cost_per_kw,
            'cost_per_kw_text': cost_per_kw_text,
            'electrical_output_kw': electrical_output_kw
        }

    @staticmethod
    def calculate_account_percentages(account_no: str, item_data: Dict[str, Any], all_data: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        """Calculate percentages for an account within its parent account group"""
        parent_account = get_parent_account_code(account_no)
        if not parent_account:
            return None

        sibling_items = [
            row for row in all_data
            if get_parent_account_code(row.get('Account No.', '')) == parent_account
        ]

        if len(sibling_items) <= 1:
            return None

        total_materials = sum(row.get('Materials', 0) for row in sibling_items)
        total_labor = sum(row.get('Labor', 0) for row in sibling_items)

        if total_materials == 0 and total_labor == 0:
            return None

        material_percent = (item_data.get('Materials', 0) / total_materials * 100) if total_materials > 0 else 0
        labor_percent = (item_data.get('Labor', 0) / total_labor * 100) if total_labor > 0 else 0

        return {
            'parent_account': parent_account,
            'material_percent': f"{material_percent:.1f}",
            'labor_percent': f"{labor_percent:.1f}",
            'parent_material_total': format_value(total_materials, False),
            'parent_labor_total': format_value(total_labor, False)
        }


class GroupingEngine:
    """Handles data grouping operations"""

    @staticmethod
    def group_by_category(data: List[Dict[str, Any]], use_leaf_only: bool = True) -> Dict[str, Dict[str, Any]]:
        """Group data by category"""
        if use_leaf_only:
            data = HierarchyBuilder.get_leaf_accounts(data)

        grouped: Dict[str, Dict[str, Any]] = {}

        for row in data:
            category = row.get('Category', 'Other')
            if category not in grouped:
                grouped[category] = {
                    'header': row,
                    'children': [],
                    'total_materials': 0,
                    'total_labor': 0,
                    'total_cost': 0
                }

            grouped[category]['children'].append(row)
            grouped[category]['total_materials'] += row.get('Materials', 0)
            grouped[category]['total_labor'] += row.get('Labor', 0)
            grouped[category]['total_cost'] += row.get('Total', 0)

        return grouped

    @staticmethod
    def group_by_level(data: List[Dict[str, Any]]) -> Dict[int, Dict[str, Dict[str, Any]]]:
        """Group data by hierarchical level for ACCERT data"""
        grouped: Dict[int, Dict[str, Dict[str, Any]]] = {}

        sorted_data = sorted(data, key=lambda x: x.get('code_of_account', ''))

        for row in sorted_data:
            code = row.get('code_of_account', '')
            level = len(code.replace(r'[^\d]', '')) - 1

            if level not in grouped:
                grouped[level] = {}

            if code not in grouped[level]:
                grouped[level][code] = {
                    'header': row,
                    'children': [],
                    'total_cost': float(row.get('total_cost', 0))
                }

        return grouped


class HierarchyBuilder:
    """Builds hierarchical data structures"""

    @staticmethod
    def is_leaf_account(account_no: str, data: List[Dict[str, Any]]) -> bool:
        """Check if an account is a leaf node (has no children in the dataset)"""
        account_str = str(account_no)

        return not any(
            str(row.get('Account No.', '')).startswith(account_str) and
            str(row.get('Account No.', '')) != account_str
            for row in data
        )

    @staticmethod
    def get_leaf_accounts(data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Get only leaf accounts (most detailed level) to avoid double-counting"""
        return [
            row for row in data
            if HierarchyBuilder.is_leaf_account(row.get('Account No.', ''), data)
        ]

    @staticmethod
    def build_hierarchical_structure(data: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
        """Build hierarchical structure for MSBR/AHTR data"""
        hierarchy: Dict[str, Dict[str, Any]] = {}
        account_map: Dict[str, Dict[str, Any]] = {}

        for row in data:
            account_map[row['Account No.']] = row

        for row in data:
            account_no = row['Account No.']
            level = row.get('Level', 0)
            parent = row.get('Parent')

            if level == 2:
                hierarchy[account_no] = {
                    'data': row,
                    'children': {},
                    'expanded': False,
                    'level': level
                }
            elif level > 2 and parent:
                if parent not in hierarchy:
                    if parent in account_map:
                        hierarchy[parent] = {
                            'data': account_map[parent],
                            'children': {},
                            'expanded': False,
                            'level': account_map[parent].get('Level', level - 1)
                        }

                if parent in hierarchy:
                    hierarchy[parent]['children'][account_no] = {
                        'data': row,
                        'children': {},
                        'expanded': False,
                        'level': level
                    }

        return hierarchy

    @staticmethod
    def build_accert_hierarchy(data: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
        """Build hierarchical structure for ACCERT data"""
        hierarchy: Dict[str, Dict[str, Any]] = {}
        sorted_data = sorted(data, key=lambda x: x.get('code_of_account', ''))

        for row in sorted_data:
            code = row.get('code_of_account', '')
            level = len(code.replace(r'[^\d]', ''))

            hierarchy[code] = {
                'data': row,
                'children': [],
                'level': level,
                'total_cost': float(row.get('total_cost', 0)),
                'expanded': False
            }

        for code in list(hierarchy.keys()):
            level = hierarchy[code]['level']
            if level > 1:
                parent_code = code[:level-1]
                if parent_code in hierarchy:
                    hierarchy[parent_code]['children'].append(code)
                    hierarchy[parent_code]['total_cost'] += hierarchy[code]['total_cost']

        return hierarchy


class ChartDataGenerator:
    """Generates data for chart visualization"""

    @staticmethod
    def prepare_chart_data(
        data: List[Dict[str, Any]],
        chart_by: str,
        cost_type: str,
        selected_categories: List[str] = None
    ) -> Dict[str, Any]:
        """Prepare data for chart visualization"""
        if selected_categories and 'all' not in selected_categories:
            data = [row for row in data if row.get('Category') in selected_categories]

        data = HierarchyBuilder.get_leaf_accounts(data)

        if chart_by == 'category':
            groups: Dict[str, Dict[str, float]] = {}
            for row in data:
                category = row.get('Category', 'Other')
                if category not in groups:
                    groups[category] = {'materials': 0, 'labor': 0, 'total': 0}
                groups[category]['materials'] += row.get('Materials', 0)
                groups[category]['labor'] += row.get('Labor', 0)
                groups[category]['total'] += row.get('Total', 0)

        elif chart_by == 'account':
            groups = {}
            for row in data:
                account = row.get('Account No.', 'Unknown')
                if account not in groups:
                    groups[account] = {'materials': 0, 'labor': 0, 'total': 0}
                groups[account]['materials'] += row.get('Materials', 0)
                groups[account]['labor'] += row.get('Labor', 0)
                groups[account]['total'] += row.get('Total', 0)

        elif chart_by == 'subcategory':
            groups = {}
            for row in data:
                subcategory = row.get('Subcategory', 'General')
                if subcategory not in groups:
                    groups[subcategory] = {'materials': 0, 'labor': 0, 'total': 0}
                groups[subcategory]['materials'] += row.get('Materials', 0)
                groups[subcategory]['labor'] += row.get('Labor', 0)
                groups[subcategory]['total'] += row.get('Total', 0)
        else:
            groups = {}

        labels = list(groups.keys())

        if cost_type == 'total':
            datasets = [
                {
                    'label': 'Materials',
                    'data': [groups[label]['materials'] for label in labels],
                    'backgroundColor': '#FF6384'
                },
                {
                    'label': 'Labor',
                    'data': [groups[label]['labor'] for label in labels],
                    'backgroundColor': '#36A2EB'
                }
            ]
            total_data = [groups[label]['materials'] + groups[label]['labor'] for label in labels]
        else:
            cost_key = cost_type.lower()
            datasets = [{
                'label': cost_type.title(),
                'data': [groups[label][cost_key] for label in labels],
                'backgroundColor': ['#FF6384', '#36A2EB', '#FFCE56', '#4BC0C0', '#9966FF']
            }]
            total_data = [groups[label][cost_key] for label in labels]

        return {
            'labels': labels,
            'datasets': datasets,
            'total_data': total_data,
            'chart_info': {
                'total_items': len(data),
                'total_cost': sum(row.get('Total', 0) for row in data),
                'grouping': chart_by,
                'cost_type': cost_type
            }
        }

    @staticmethod
    def generate_chart_data(data: List[Dict[str, Any]], chart_type: str, cost_type: str, group_by: str) -> Dict[str, Any]:
        """Generate chart data for frontend visualization"""
        data = HierarchyBuilder.get_leaf_accounts(data)

        groups: Dict[str, Dict[str, float]] = {}
        for row in data:
            if group_by == 'category':
                key = row.get('Category', 'Other')
            elif group_by == 'subcategory':
                key = row.get('Subcategory', 'General')
            else:
                key = row.get('Account No.', 'Unknown')

            if key not in groups:
                groups[key] = {'materials': 0, 'labor': 0, 'total': 0}

            groups[key]['materials'] += row.get('Materials', 0)
            groups[key]['labor'] += row.get('Labor', 0)
            groups[key]['total'] += row.get('Total', 0)

        labels = list(groups.keys())

        if cost_type == 'materials':
            chart_data = [groups[label]['materials'] for label in labels]
        elif cost_type == 'labor':
            chart_data = [groups[label]['labor'] for label in labels]
        else:
            chart_data = [groups[label]['total'] for label in labels]

        total_value = sum(chart_data)

        colors = [
            '#FF6384', '#36A2EB', '#FFCE56', '#4BC0C0',
            '#9966FF', '#FF9F40', '#FF6384', '#C9CBCF'
        ]

        return {
            'labels': labels,
            'data': chart_data,
            'colors': colors[:len(labels)],
            'total': total_value,
            'chart_type': chart_type,
            'cost_type': cost_type,
            'group_by': group_by
        }


