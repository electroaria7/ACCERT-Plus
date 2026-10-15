"""
Consolidated core library for ACCERT-Plus backend
Combines utilities, data processors, hierarchy builders, and calculators.
"""

from typing import List, Dict, Any, Tuple, Union
import re
from .cost_data import CSVProcessor
from .analysis import CostCalculator, GroupingEngine, HierarchyBuilder, ChartDataGenerator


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

    max_value = max((abs(v) for v in values if isinstance(v, (int, float)) and v == v), default=0)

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


def get_account_level(account_no):
    from .cost_data import account_level
    return account_level(account_no)


def get_parent_account(account_no):
    from .cost_data import account_parent
    return account_parent(account_no)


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

