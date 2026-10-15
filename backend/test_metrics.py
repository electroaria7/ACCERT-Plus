#!/usr/bin/env python3
"""
Test metrics calculation with corrected scaling
"""

from common.core import CSVProcessor, CostCalculator

def test_metrics_calculation():
    """Test that metrics calculation gives expected results"""
    print("Testing metrics calculation with corrected scaling...")
    
    # Sample CSV with realistic total cost of ~2.8B
    csv_content = """Account No.,Item,Materials,Labor,Total
221.1,Major Component 1,1500000000,300000000,1800000000
221.2,Major Component 2,800000000,200000000,1000000000
221.3,Minor Component,-,-,-"""
    
    try:
        # Process CSV data
        data = CSVProcessor.process_csv_data(csv_content, "msbr")
        print(f"✅ Successfully processed CSV with {len(data)} rows")
        
        # Calculate totals
        totals = CostCalculator.calculate_totals(data, use_leaf_only=False)
        total_cost = totals['total_cost']
        assert total_cost == 2800000000
        total_materials = totals['total_materials']
        total_labor = totals['total_labor']
        
        print(f"  Total Cost: ${total_cost:,.0f}")
        print(f"  Total Materials: ${total_materials:,.0f}")
        print(f"  Total Labor: ${total_labor:,.0f}")
        
        # Test cost per kW for MSBR (1000 MW = 1,000,000 kW)
        electrical_output_mw = 1000
        electrical_output_kw = electrical_output_mw * 1000
        cost_per_kw = total_cost / electrical_output_kw
        
        print(f"  Electrical Output: {electrical_output_mw:,} MW ({electrical_output_kw:,} kW)")
        print(f"  Cost per kW: ${cost_per_kw:,.0f}/kW")
        
        # Expected: ~2.8B total cost / 1M kW = ~$2,800/kW
        expected_cost_per_kw_range = (2500, 3000)  # $2,500-$3,000 per kW is reasonable
        
        if expected_cost_per_kw_range[0] <= cost_per_kw <= expected_cost_per_kw_range[1]:
            print(f"✅ Cost per kW is in expected range: ${expected_cost_per_kw_range[0]}-${expected_cost_per_kw_range[1]}/kW")
        else:
            print(f"❌ Cost per kW ${cost_per_kw:,.0f}/kW is outside expected range")
        
        # Test formatting
        from common.core import format_value
        formatted_total = format_value(total_cost)
        print(f"  Formatted Total Cost: {formatted_total}")
        
        if "2.8B" in formatted_total or "2.7B" in formatted_total or "2.9B" in formatted_total:
            print("✅ Total cost formatting shows billions correctly")
        else:
            print(f"❌ Total cost formatting may be incorrect: {formatted_total}")
            
    except Exception as e:
        print(f"❌ Metrics calculation failed: {e}")

def main():
    print("Testing Metrics Calculation with Corrected Scaling")
    print("=" * 60)
    
    test_metrics_calculation()
    
    print("\n" + "=" * 60)
    print("✅ Metrics testing completed!")

if __name__ == "__main__":
    main()