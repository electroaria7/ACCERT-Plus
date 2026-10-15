#!/usr/bin/env python3
"""
Test CSV processing with dash values
"""

from common.core import CSVProcessor

def test_safe_float():
    """Test the safe_float function with various inputs"""
    print("Testing safe_float function...")
    
    test_cases = [
        ('-', 0.0),
        ('--', 0.0),
        ('1000', 1000.0),
        ('1,000.50', 1000.50),
        ('$5,000', 5000.0),
        ('N/A', 0.0),
        ('n/a', 0.0),
        ('', 0.0),
        (None, 0.0),
        ('1.5e3', 1500.0),
        ('(100)', -100.0)
    ]
    
    for input_val, expected in test_cases:
        result = CSVProcessor.safe_float(input_val)
        assert result == expected, (input_val, result, expected)
        status = "✅" if result == expected else "❌"
        print(f"{status} safe_float('{input_val}') = {result} (expected {expected})")

def test_csv_with_dashes():
    """Test CSV processing with dash values"""
    print("\nTesting CSV processing with dash values...")
    
    # Sample CSV with dashes and realistic values (in actual dollars)
    csv_content = """Account No.,Item,Materials,Labor,Total
221.1,Test Item 1,1000000,500000,1500000
221.2,Test Item 2,-,300000,300000
221.3,Test Item 3,500000,-,500000
221.4,Test Item 4,-,-,-"""
    
    try:
        result = CSVProcessor.process_csv_data(csv_content, "msbr")
        print(f"✅ Successfully processed CSV with {len(result)} rows")
        
        for i, row in enumerate(result):
            print(f"  Row {i+1}: Materials=${row['Materials']}, Labor=${row['Labor']}, Total=${row['Total']}")
    except Exception as e:
        print(f"❌ CSV processing failed: {e}")

def main():
    print("Testing CSV Processing with Dash Values")
    print("=" * 50)
    
    test_safe_float()
    test_csv_with_dashes()
    
    print("\n" + "=" * 50)
    print("✅ Testing completed!")

if __name__ == "__main__":
    main()