#!/usr/bin/env python3
"""
Simple test script to verify backend functionality
Author: Daeho Chang
Organization: Argonne National Laboratory
Created: July 30, 2025
"""

import sys
import os

# Add the backend directory to the Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from utils import format_value, categorize_account
from data_processor import CSVProcessor, validate_file_content
from calculation_engine import CostCalculator


def test_utilities():
    """Test utility functions"""
    print("Testing utilities...")
    
    # Test format_value
    assert format_value(1500000) == "$1.5M"
    assert format_value(1500000000) == "$1.5B"
    assert format_value(1500) == "$1.5K"
    assert format_value(0) == "$0"
    print("✓ format_value works correctly")
    
    # Test categorize_account
    assert categorize_account("221") == "Reactor Plant Equipment"
    assert categorize_account("20") == "Land and Structures"
    assert categorize_account("999") == "Other"
    print("✓ categorize_account works correctly")


def test_csv_processing():
    """Test CSV processing functions"""
    print("\nTesting CSV processing...")
    
    # Test CSV parsing
    test_line = '221.1,"Reactor Vessel",1000000,500000'
    parsed = CSVProcessor.parse_csv_line(test_line)
    assert len(parsed) == 4
    assert parsed[0] == "221.1"
    assert parsed[1] == "Reactor Vessel"
    print("✓ CSV parsing works correctly")
    
    # Test file validation
    valid_csv = "Account,Item,Materials,Labor\n221.1,Test,1000,500"
    assert validate_file_content(valid_csv, 'csv') == True
    print("✓ CSV validation works correctly")


def test_calculations():
    """Test calculation functions"""
    print("\nTesting calculations...")
    
    # Test data
    test_data = [
        {
            'Account No.': '221.1',
            'Item': 'Test Item 1',
            'Materials': 1000000,
            'Labor': 500000,
            'Total': 1500000
        },
        {
            'Account No.': '221.2', 
            'Item': 'Test Item 2',
            'Materials': 2000000,
            'Labor': 1000000,
            'Total': 3000000
        }
    ]
    
    # Test totals calculation
    totals = CostCalculator.calculate_totals(test_data, use_leaf_only=False)
    assert totals['total_cost'] == 4500000
    assert totals['total_materials'] == 3000000
    assert totals['total_labor'] == 1500000
    print("✓ Cost calculations work correctly")


def test_api_import():
    """Test that the API server can be imported"""
    print("\nTesting API server import...")
    
    try:
        from api_server import app
        print("✓ API server imports successfully")
        return True
    except ImportError as e:
        print(f"✗ API server import failed: {e}")
        return False


def main():
    """Run all tests"""
    print("ACCERT-Plus Backend Test Suite")
    print("=" * 40)
    
    try:
        test_utilities()
        test_csv_processing()
        test_calculations()
        api_ok = test_api_import()
        
        print("\n" + "=" * 40)
        print("✅ All core tests passed!")
        
        if api_ok:
            print("\n🚀 To start the backend server, run:")
            print("   uvicorn api_server:app --reload --host 0.0.0.0 --port 8000")
        else:
            print("\n⚠️  API server may need dependency installation:")
            print("   pip install -r requirements.txt")
            
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()