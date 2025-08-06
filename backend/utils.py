"""
Utility functions for ACCERT-Plus cost analysis
Author: Daeho Chang
Organization: Argonne National Laboratory
Created: July 30, 2025
"""

import re
from typing import Union, List, Dict, Any


def format_value(value: Union[float, int], include_symbol: bool = True) -> str:
    """
    Dynamic value formatting function for currency display
    
    Args:
        value: Numeric value to format
        include_symbol: Whether to include $ symbol
        
    Returns:
        Formatted string with appropriate units (K, M, B)
    """
    if value == 0 or not isinstance(value, (int, float)) or value != value:  # NaN check
        return '$0' if include_symbol else '0'
    
    abs_value = abs(value)
    
    if abs_value >= 1000000000:
        # Billions
        formatted_value = value / 1000000000
        suffix = 'B'
    elif abs_value >= 1000000:
        # Millions
        formatted_value = value / 1000000
        suffix = 'M'
    elif abs_value >= 1000:
        # Thousands
        formatted_value = value / 1000
        suffix = 'K'
    else:
        # Less than thousands - show as actual dollars
        formatted_value = value
        suffix = ''
    
    # Format to 2 decimal places and remove unnecessary trailing zeros
    formatted_str = f"{formatted_value:.2f}".rstrip('0').rstrip('.')
    
    if include_symbol:
        return f"${formatted_str}{suffix}"
    else:
        return f"{formatted_str}{suffix}"


def get_display_unit(values: List[Union[float, int]]) -> str:
    """
    Get appropriate unit for display purposes based on max value
    
    Args:
        values: List of numeric values
        
    Returns:
        Unit string (dollars, thousands, millions, billions)
    """
    if not values:
        return 'dollars'
    
    max_value = max(abs(v) for v in values if isinstance(v, (int, float)) and v == v)
    
    if max_value >= 1000000000:
        return 'billions'
    elif max_value >= 1000000:
        return 'millions'
    elif max_value >= 1000:
        return 'thousands'
    else:
        return 'dollars'


def categorize_account(account_no: str) -> str:
    """
    Categorize an account number based on ACCERT classification system
    
    Args:
        account_no: Account number as string
        
    Returns:
        Category name
    """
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
    """
    Create subcategory based on account number and item description
    
    Args:
        account_no: Account number as string
        item: Item description
        
    Returns:
        Subcategory name
    """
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
    """
    Determine the hierarchical level of an account
    
    Args:
        account_no: Account number as string
        
    Returns:
        Level number (0, 1, 2, 3, 4...)
    """
    if not account_no:
        return 0
    
    account_str = str(account_no).strip()
    if not account_str:
        return 0
    
    # For AHTR/MSBR: Level based on structure: 21=level 2, 211=level 3, 218A=level 4, etc.
    if len(account_str) <= 2:
        return 2
    elif len(account_str) == 3:
        return 3
    else:
        return 4  # For accounts like 218A, 218B, etc.


def get_parent_account(account_no: str) -> str:
    """
    Get the parent account number for hierarchical structure
    
    Args:
        account_no: Account number as string
        
    Returns:
        Parent account number or None
    """
    if not account_no:
        return None
    
    account_str = str(account_no).strip()
    
    # For AHTR/MSBR: For 3+ digit accounts with letters (like 218A), parent is the base number (218)
    if len(account_str) > 3 or re.search(r'[A-Z]', account_str):
        # Remove the last character (letter or digit)
        return account_str[:-1]
    
    # For 3-digit accounts (like 211), parent is the first 2 digits (21)
    if len(account_str) == 3:
        return account_str[:2]
    
    # For 2-digit accounts, no parent
    return None


def get_parent_account_code(account_no: str) -> str:
    """
    Get the parent account code (first 2 digits) for percentage calculations
    
    Args:
        account_no: Account number as string
        
    Returns:
        Parent account code or None
    """
    if not account_no:
        return None
    
    account_str = str(account_no)
    if len(account_str) <= 2:
        return account_str
    
    return account_str[:2]


def extract_power_output_from_text(text_content: str) -> Dict[str, Any]:
    """
    Extract electrical and thermal power output from ACCERT file content
    
    Args:
        text_content: Raw file content as string
        
    Returns:
        Dictionary with electrical and thermal output data
    """
    electrical_mw = 0
    thermal_mw = 0
    
    # Common patterns for electrical output in ACCERT files
    electrical_patterns = [
        r'electrical\s+output[:\s]+([0-9.,]+)\s*MW',
        r'electric\s+power[:\s]+([0-9.,]+)\s*MW',
        r'net\s+electrical[:\s]+([0-9.,]+)\s*MW',
        r'power\s+output[:\s]+([0-9.,]+)\s*MW',
        r'electrical\s+capacity[:\s]+([0-9.,]+)\s*MW',
        r'electric[:\s]+([0-9.,]+)\s*MW'
    ]
    
    # Common patterns for thermal output in ACCERT files
    thermal_patterns = [
        r'thermal\s+output[:\s]+([0-9.,]+)\s*MW',
        r'thermal\s+power[:\s]+([0-9.,]+)\s*MW',
        r'reactor\s+thermal[:\s]+([0-9.,]+)\s*MW',
        r'thermal\s+capacity[:\s]+([0-9.,]+)\s*MW',
        r'thermal[:\s]+([0-9.,]+)\s*MW'
    ]
    
    # Try to extract electrical output
    for pattern in electrical_patterns:
        match = re.search(pattern, text_content, re.IGNORECASE)
        if match:
            electrical_mw = float(match.group(1).replace(',', ''))
            break
    
    # Try to extract thermal output
    for pattern in thermal_patterns:
        match = re.search(pattern, text_content, re.IGNORECASE)
        if match:
            thermal_mw = float(match.group(1).replace(',', ''))
            break
    
    # Format display values
    electrical_display = f"{electrical_mw:,.0f} MW" if electrical_mw > 0 else "-- MW"
    thermal_display = f"{thermal_mw:,.0f} MW" if thermal_mw > 0 else "-- MW"
    
    return {
        'electrical': electrical_display,
        'thermal': thermal_display,
        'electrical_mw': electrical_mw,
        'thermal_mw': thermal_mw
    }