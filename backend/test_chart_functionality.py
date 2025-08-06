#!/usr/bin/env python3
"""
Test chart functionality with backend API
"""

import requests
import json

BASE_URL = "http://localhost:8000"

def test_chart_generation():
    """Test chart data generation endpoint"""
    print("Testing chart data generation...")
    
    # Sample test data
    test_data = [
        {
            'Account No.': '221.1',
            'Item': 'Reactor Vessel',
            'Materials': 1000000,
            'Labor': 500000,
            'Total': 1500000,
            'Category': 'Reactor Plant Equipment',
            'Subcategory': 'Primary System'
        },
        {
            'Account No.': '221.2', 
            'Item': 'Steam Generator',
            'Materials': 800000,
            'Labor': 400000,
            'Total': 1200000,
            'Category': 'Reactor Plant Equipment',
            'Subcategory': 'Steam System'
        },
        {
            'Account No.': '231.1',
            'Item': 'Turbine',
            'Materials': 600000,
            'Labor': 300000,
            'Total': 900000,
            'Category': 'Turbine Plant Equipment',
            'Subcategory': 'Main Turbine'
        }
    ]
    
    # Test different chart configurations
    test_cases = [
        {'chart_type': 'pie', 'cost_type': 'total', 'group_by': 'category'},
        {'chart_type': 'bar', 'cost_type': 'materials', 'group_by': 'category'},
        {'chart_type': 'doughnut', 'cost_type': 'labor', 'group_by': 'subcategory'},
    ]
    
    for i, test_case in enumerate(test_cases, 1):
        try:
            response = requests.post(
                f"{BASE_URL}/api/generate-chart-data",
                json={
                    'data': test_data,
                    **test_case
                },
                timeout=10
            )
            
            if response.status_code == 200:
                result = response.json()
                if result.get('status') == 'success':
                    chart_data = result.get('chart_data', {})
                    labels = chart_data.get('labels', [])
                    data = chart_data.get('data', [])
                    total = chart_data.get('total', 0)
                    
                    print(f"✅ Test {i}: {test_case}")
                    print(f"   Labels: {labels}")
                    print(f"   Data: {data}")
                    print(f"   Total: ${total:,.0f}")
                    print()
                else:
                    print(f"❌ Test {i}: API returned error: {result}")
            else:
                print(f"❌ Test {i}: HTTP {response.status_code} - {response.text}")
                
        except Exception as e:
            print(f"❌ Test {i}: Exception: {e}")

def main():
    print("Testing Chart Functionality")
    print("=" * 40)
    
    test_chart_generation()
    
    print("=" * 40)
    print("✅ Chart testing completed!")

if __name__ == "__main__":
    main()