"""
Calculation engine for cost analysis metrics and hierarchical structures
Author: Daeho Chang
Organization: Argonne National Laboratory
Created: July 30, 2025
"""

from typing import List, Dict, Any, Optional, Set
from utils import format_value, get_parent_account_code


class CostCalculator:
    """Handles cost calculations and metrics"""
    
    @staticmethod
    def calculate_totals(data: List[Dict[str, Any]], use_leaf_only: bool = True) -> Dict[str, float]:
        """
        Calculate total costs for materials, labor, and overall
        
        Args:
            data: List of cost data dictionaries
            use_leaf_only: Whether to use only leaf accounts to avoid double-counting
            
        Returns:
            Dictionary with total calculations
        """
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
        """
        Calculate cost per kilowatt
        
        Args:
            total_cost: Total cost in dollars
            electrical_output_mw: Electrical output in MW
            
        Returns:
            Dictionary with cost per kW calculations
        """
        if electrical_output_mw <= 0:
            return {
                'cost_per_kw': 0,
                'cost_per_kw_text': '-- /kW',
                'electrical_output_kw': 0
            }
        
        electrical_output_kw = electrical_output_mw * 1000  # Convert MW to kW
        cost_per_kw = total_cost / electrical_output_kw
        
        # Format as $/kW with appropriate scaling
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
        """
        Calculate percentages for an account within its parent account group
        
        Args:
            account_no: Account number
            item_data: Data for the specific item
            all_data: All data for context
            
        Returns:
            Dictionary with percentage calculations or None
        """
        parent_account = get_parent_account_code(account_no)
        if not parent_account:
            return None
        
        # Get all items under the same parent account
        sibling_items = [
            row for row in all_data
            if get_parent_account_code(row.get('Account No.', '')) == parent_account
        ]
        
        if len(sibling_items) <= 1:
            return None
        
        # Calculate totals for the parent account
        total_materials = sum(row.get('Materials', 0) for row in sibling_items)
        total_labor = sum(row.get('Labor', 0) for row in sibling_items)
        
        if total_materials == 0 and total_labor == 0:
            return None
        
        # Calculate percentages for this item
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
        """
        Group data by category
        
        Args:
            data: List of data dictionaries
            use_leaf_only: Whether to use only leaf accounts
            
        Returns:
            Dictionary of grouped data by category
        """
        if use_leaf_only:
            data = HierarchyBuilder.get_leaf_accounts(data)
        
        grouped = {}
        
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
        """
        Group data by hierarchical level for ACCERT data
        
        Args:
            data: List of data dictionaries
            
        Returns:
            Dictionary grouped by level and account code
        """
        grouped = {}
        
        # Sort data by account code for proper hierarchy
        sorted_data = sorted(data, key=lambda x: x.get('code_of_account', ''))
        
        for row in sorted_data:
            code = row.get('code_of_account', '')
            level = len(code.replace(r'[^\d]', '')) - 1  # ACCERT level calculation
            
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
        """
        Check if an account is a leaf node (has no children in the dataset)
        
        Args:
            account_no: Account number to check
            data: List of all data
            
        Returns:
            True if account is a leaf node
        """
        account_str = str(account_no)
        
        # Check if any other account starts with this account number (indicating it's a child)
        return not any(
            str(row.get('Account No.', '')).startswith(account_str) and 
            str(row.get('Account No.', '')) != account_str
            for row in data
        )
    
    @staticmethod
    def get_leaf_accounts(data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Get only leaf accounts (most detailed level) to avoid double-counting
        
        Args:
            data: List of all data
            
        Returns:
            List of leaf account data
        """
        return [
            row for row in data 
            if HierarchyBuilder.is_leaf_account(row.get('Account No.', ''), data)
        ]
    
    @staticmethod
    def build_hierarchical_structure(data: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
        """
        Build hierarchical structure for MSBR/AHTR data
        
        Args:
            data: List of data dictionaries
            
        Returns:
            Hierarchical structure dictionary
        """
        hierarchy = {}
        account_map = {}
        
        # Create a map of all accounts
        for row in data:
            account_map[row['Account No.']] = row
        
        # Build the hierarchy - only direct parent-child relationships
        for row in data:
            account_no = row['Account No.']
            level = row.get('Level', 0)
            parent = row.get('Parent')
            
            if level == 2:
                # Top level accounts
                hierarchy[account_no] = {
                    'data': row,
                    'children': {},
                    'expanded': False,
                    'level': level
                }
            elif level > 2 and parent:
                # Find and create parent hierarchy if needed
                if parent not in hierarchy:
                    # Create parent structure if it doesn't exist
                    if parent in account_map:
                        hierarchy[parent] = {
                            'data': account_map[parent],
                            'children': {},
                            'expanded': False,
                            'level': account_map[parent].get('Level', level - 1)
                        }
                
                # Add current item to its parent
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
        """
        Build hierarchical structure for ACCERT data
        
        Args:
            data: List of ACCERT data dictionaries
            
        Returns:
            Hierarchical structure dictionary
        """
        hierarchy = {}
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
        
        # Build parent-child relationships
        for code in hierarchy:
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
    def prepare_chart_data(data: List[Dict[str, Any]], chart_by: str, cost_type: str, 
                          selected_categories: List[str] = None) -> Dict[str, Any]:
        """
        Prepare data for chart visualization
        
        Args:
            data: List of data dictionaries
            chart_by: Grouping method (category, account, subcategory)
            cost_type: Type of cost (total, materials, labor)
            selected_categories: List of selected categories to filter
            
        Returns:
            Dictionary with chart data (labels, datasets, etc.)
        """
        # Filter by categories if specified
        if selected_categories and 'all' not in selected_categories:
            data = [row for row in data if row.get('Category') in selected_categories]
        
        # Use only leaf accounts to avoid double-counting
        data = HierarchyBuilder.get_leaf_accounts(data)
        
        if chart_by == 'category':
            groups = {}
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
            # Return both materials and labor for grouped charts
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
            # Single dataset for materials or labor only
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
    def generate_chart_data(data: List[Dict[str, Any]], chart_type: str, 
                           cost_type: str, group_by: str) -> Dict[str, Any]:
        """
        Generate chart data for frontend visualization
        
        Args:
            data: List of data dictionaries
            chart_type: Type of chart (pie, bar, doughnut)
            cost_type: Type of cost (total, materials, labor)
            group_by: Grouping method (category, subcategory)
            
        Returns:
            Dictionary with chart data ready for Chart.js
        """
        # Use only leaf accounts to avoid double-counting
        data = HierarchyBuilder.get_leaf_accounts(data)
        
        # Group the data
        groups = {}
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
        
        # Prepare data based on cost type
        labels = list(groups.keys())
        
        if cost_type == 'materials':
            chart_data = [groups[label]['materials'] for label in labels]
        elif cost_type == 'labor':
            chart_data = [groups[label]['labor'] for label in labels]
        else:  # total
            chart_data = [groups[label]['total'] for label in labels]
        
        # Calculate total for percentage calculations
        total_value = sum(chart_data)
        
        # Generate colors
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