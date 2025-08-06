"""
Data processing module for CSV and ACCERT file handling
Author: Daeho Chang
Organization: Argonne National Laboratory
Created: July 30, 2025
"""

import csv
import io
import re
from typing import List, Dict, Any, Tuple, Union
from utils import categorize_account, create_subcategory, get_account_level, get_parent_account


class CSVProcessor:
    """Handles CSV file processing for MSBR/AHTR cost data"""
    
    @staticmethod
    def parse_csv_line(line: str) -> List[str]:
        """
        Parse a CSV line with proper comma handling
        
        Args:
            line: CSV line as string
            
        Returns:
            List of parsed values
        """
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
        """
        Safely convert string value to float, handling common placeholder values
        
        Args:
            value: String value to convert
            
        Returns:
            Numeric value as float, 0.0 if conversion fails
        """
        if not value or not isinstance(value, str):
            return 0.0
            
        # Clean up the value
        cleaned = value.strip()
        
        # Handle common placeholder values
        if cleaned in ['-', '--', '---', 'N/A', 'n/a', 'NA', 'null', 'NULL', 'None', '']:
            return 0.0
        
        # Remove formatting characters
        cleaned = re.sub(r'[^\d.-]', '', cleaned)
        
        # Handle empty string after cleaning
        if not cleaned or cleaned == '-':
            return 0.0
            
        try:
            return float(cleaned)
        except (ValueError, TypeError):
            return 0.0
    
    @staticmethod
    def process_csv_data(csv_text: str, data_type: str = "msbr") -> List[Dict[str, Any]]:
        """
        Process CSV data for MSBR/AHTR cost analysis
        
        Args:
            csv_text: Raw CSV content as string
            data_type: Type of data (msbr, ahtr)
            
        Returns:
            List of processed data dictionaries
        """
        lines = csv_text.split('\n')
        if not lines:
            raise ValueError("Empty CSV file")
        
        headers = [h.strip() for h in lines[0].split(',')]
        processed_data = []
        
        for i, line in enumerate(lines[1:], 1):
            line = line.strip()
            if not line:
                continue
            
            # Handle CSV parsing with proper comma handling
            values = CSVProcessor.parse_csv_line(line)
            
            if data_type.lower() == "msbr":
                # MSBR format: Account No., Item, Materials, Labor, Total
                if len(values) >= 5:
                    account_no = values[0]
                    item = values[1] or '[No description]'
                    materials = CSVProcessor.safe_float(values[2])  # Values already in dollars
                    labor = CSVProcessor.safe_float(values[3])
                    total = CSVProcessor.safe_float(values[4])
                    
                    if account_no:  # Skip rows with missing account number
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
            else:  # AHTR format
                # AHTR format: Account No., Item, Factory Cost, Labor Cost, Material Cost, Total Cost
                if len(values) >= 6:
                    account_no = values[0]
                    item = values[1] or '[No description]'
                    factory_cost = CSVProcessor.safe_float(values[2])
                    labor_cost = CSVProcessor.safe_float(values[3])
                    material_cost = CSVProcessor.safe_float(values[4])
                    total_cost = CSVProcessor.safe_float(values[5])
                    
                    if account_no:  # Skip rows with missing account number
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
        """
        Extract table data from ACCERT output text
        
        Args:
            text_content: Raw ACCERT output file content
            
        Returns:
            Tuple of (headers, data_rows)
        """
        lines = text_content.split('\n')
        header = []
        data_rows = []
        
        header_keyword = 'code_of_account'
        header_index = -1
        
        # Find header line
        for i, line in enumerate(lines):
            if header_keyword in line and '|' in line:
                header_index = i
                break
        
        if header_index == -1:
            raise ValueError(f"Could not find table header with keyword '{header_keyword}'")
        
        # Extract header
        header_line = lines[header_index]
        header = [h.strip() for h in header_line.split('|') if h.strip()]
        
        # Extract data rows (start 2 lines after header, skipping separator)
        for i in range(header_index + 2, len(lines)):
            line = lines[i].strip()
            if line.startswith('+--'):  # End of table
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
        """
        Process ACCERT data into structured format
        
        Args:
            header: List of column headers
            data_rows: List of data rows
            
        Returns:
            List of processed data dictionaries
        """
        processed_data = []
        
        for row in data_rows:
            row_data = {}
            for col, value in zip(header, row):
                row_data[col] = value
            processed_data.append(row_data)
        
        return processed_data
    
    @staticmethod
    def get_level_from_code(code: str) -> int:
        """
        Get hierarchical level from ACCERT account code
        
        Args:
            code: Account code
            
        Returns:
            Level number
        """
        digits = re.sub(r'\D', '', code)
        return len(digits) - 1
    
    @staticmethod
    def get_parent_code(code: str) -> str:
        """
        Get parent code for ACCERT hierarchical structure
        
        Args:
            code: Account code
            
        Returns:
            Parent code or None
        """
        level = ACCERTProcessor.get_level_from_code(code)
        if level <= 0:
            return None
        return code[:level]


def validate_file_content(content: str, file_type: str) -> Dict[str, Any]:
    """
    Validate file content and return validation result
    
    Args:
        content: File content as string
        file_type: Type of file (csv, accert)
        
    Returns:
        Validation result dictionary
    """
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
        # CSV validation
        non_empty_lines = [line for line in lines if line.strip()]
        result['estimated_rows'] = max(0, len(non_empty_lines) - 1)  # Subtract header
        
        if len(non_empty_lines) < 2:
            result['message'] = 'CSV file must have at least a header and one data row'
            return result
        
        # Check for basic CSV structure
        header_line = non_empty_lines[0]
        if ',' not in header_line:
            result['message'] = 'File does not appear to be a valid CSV (no commas found in header)'
            return result
        
        result['is_valid'] = True
        result['message'] = f'Valid CSV file with {result["estimated_rows"]} data rows'
        
    elif file_type.lower() == 'accert':
        # ACCERT validation
        header_found = any('code_of_account' in line for line in lines)
        table_structure = any('|' in line for line in lines)
        
        if not header_found:
            result['message'] = 'File does not appear to be a valid ACCERT output (no code_of_account found)'
            return result
        
        if not table_structure:
            result['message'] = 'File does not appear to have table structure (no pipe separators found)'
            return result
        
        # Estimate rows by counting lines with pipe separators after header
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