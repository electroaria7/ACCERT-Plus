"""
Common consolidated library for ACCERT-Plus backend.
Exposes utilities, data processors, hierarchy builders, and calculators
via a single import path `common.core`.
"""

from .core import (
    # Utilities
    format_value,
    get_display_unit,
    categorize_account,
    create_subcategory,
    get_account_level,
    get_parent_account,
    get_parent_account_code,
    extract_power_output_from_text,

    # Data processors
    CSVProcessor,
    ACCERTProcessor,
    validate_file_content,

    # Calculation and hierarchy
    CostCalculator,
    GroupingEngine,
    HierarchyBuilder,
    ChartDataGenerator,
)

__all__ = [
    # Utilities
    "format_value",
    "get_display_unit",
    "categorize_account",
    "create_subcategory",
    "get_account_level",
    "get_parent_account",
    "get_parent_account_code",
    "extract_power_output_from_text",

    # Data processors
    "CSVProcessor",
    "ACCERTProcessor",
    "validate_file_content",

    # Calculation and hierarchy
    "CostCalculator",
    "GroupingEngine",
    "HierarchyBuilder",
    "ChartDataGenerator",
]

