"""
FastAPI server for ACCERT-Plus backend calculations
Author: Daeho Chang
Organization: Argonne National Laboratory
Created: July 30, 2025
"""

from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
import json
import traceback
import logging

from .common.core import (
    CSVProcessor,
    ACCERTProcessor,
    validate_file_content,
    CostCalculator,
    GroupingEngine,
    HierarchyBuilder,
    ChartDataGenerator,
    extract_power_output_from_text,
)


app = FastAPI(
    title="ACCERT-Plus API",
    description="Backend API for ACCERT-Plus cost analysis calculations",
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc"
)

# Add CORS middleware to allow frontend access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify allowed origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logger
logger = logging.getLogger("api_server")
if not logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter('%(asctime)s %(levelname)s %(name)s: %(message)s'))
    logger.addHandler(_handler)
logger.setLevel(logging.INFO)


# Pydantic models for API requests
class CalculateMetricsRequest(BaseModel):
    data: List[Dict[str, Any]]
    use_leaf_only: bool = True
    electrical_output_mw: float = 0
    thermal_output_mw: float = 0


class GroupDataRequest(BaseModel):
    data: List[Dict[str, Any]]
    group_by: str  # 'category' or 'level'
    use_leaf_only: bool = True


class BuildHierarchyRequest(BaseModel):
    data: List[Dict[str, Any]]
    data_type: str = "msbr"  # 'msbr', 'ahtr', or 'accert'




@app.post("/api/generate-chart-data")
async def generate_chart_data(request: Dict[str, Any]):
    """Generate chart data for visualization"""
    try:
        data = request.get("data", [])
        chart_type = request.get("chart_type", "pie")
        cost_type = request.get("cost_type", "total")
        group_by = request.get("group_by", "category")
        
        if not data:
            raise HTTPException(status_code=400, detail="No data provided")
        
        # Generate chart data using the calculation engine
        chart_data = ChartDataGenerator.generate_chart_data(
            data, chart_type, cost_type, group_by
        )
        
        return {
            "status": "success",
            "chart_data": chart_data
        }
        
    except Exception as e:
        logger.error(f"Error generating chart data: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error generating chart data: {str(e)}")


@app.get("/api/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "ACCERT-Plus API"}


@app.post("/api/process-csv")
async def process_csv_file(
    file: UploadFile = File(...),
    data_type: str = Form("msbr")
):
    """
    Process uploaded CSV file
    
    Args:
        file: Uploaded CSV file
        data_type: Type of data (msbr, ahtr)
        
    Returns:
        Processed data and validation results
    """
    try:
        # Read file content
        content = await file.read()
        text_content = content.decode('utf-8')
        
        # Validate file content
        validation = validate_file_content(text_content, 'csv')
        if not validation['is_valid']:
            raise HTTPException(status_code=400, detail=validation['message'])
        
        # Process CSV data
        processed_data = CSVProcessor.process_csv_data(text_content, data_type)
        
        return {
            "status": "success",
            "data": processed_data,
            "validation": validation,
            "file_info": {
                "filename": file.filename,
                "size": len(content),
                "rows_processed": len(processed_data)
            }
        }
        
    except Exception as e:
        error_detail = f"Error processing CSV file: {str(e)}"
        print(f"CSV Processing Error: {error_detail}")
        print(traceback.format_exc())
        raise HTTPException(status_code=500, detail=error_detail)


@app.post("/api/process-accert")
async def process_accert_file(file: UploadFile = File(...)):
    """
    Process uploaded ACCERT output file
    
    Args:
        file: Uploaded ACCERT output file
        
    Returns:
        Processed data and validation results
    """
    try:
        # Read file content
        content = await file.read()
        text_content = content.decode('utf-8')
        
        # Validate file content
        validation = validate_file_content(text_content, 'accert')
        if not validation['is_valid']:
            raise HTTPException(status_code=400, detail=validation['message'])
        
        # Extract table from ACCERT output
        header, data_rows = ACCERTProcessor.extract_table_from_text(text_content)
        processed_data = ACCERTProcessor.process_accert_data(header, data_rows)
        
        # Extract power output information
        power_output = extract_power_output_from_text(text_content)
        
        return {
            "status": "success",
            "data": processed_data,
            "power_output": power_output,
            "validation": validation,
            "file_info": {
                "filename": file.filename,
                "size": len(content),
                "rows_processed": len(processed_data),
                "headers": header
            }
        }
        
    except Exception as e:
        error_detail = f"Error processing ACCERT file: {str(e)}"
        print(f"ACCERT Processing Error: {error_detail}")
        print(traceback.format_exc())
        raise HTTPException(status_code=500, detail=error_detail)


@app.post("/api/calculate-metrics")
async def calculate_metrics(request: CalculateMetricsRequest):
    """
    Calculate cost metrics and totals
    
    Args:
        request: Request containing data and calculation parameters
        
    Returns:
        Calculated metrics
    """
    try:
        # Calculate basic totals
        totals = CostCalculator.calculate_totals(request.data, request.use_leaf_only)
        
        # Calculate cost per kW if electrical output is provided
        cost_per_kw_data = CostCalculator.calculate_cost_per_kw(
            totals['total_cost'], 
            request.electrical_output_mw
        )
        
        # Combine results
        metrics = {
            **totals,
            **cost_per_kw_data,
            'electrical_output_mw': request.electrical_output_mw,
            'thermal_output_mw': request.thermal_output_mw,
            'accounts_used': len(HierarchyBuilder.get_leaf_accounts(request.data)) if request.use_leaf_only else len(request.data)
        }
        
        return {
            "status": "success",
            "metrics": metrics
        }
        
    except Exception as e:
        error_detail = f"Error calculating metrics: {str(e)}"
        print(f"Metrics Calculation Error: {error_detail}")
        print(traceback.format_exc())
        raise HTTPException(status_code=500, detail=error_detail)


@app.post("/api/group-data")
async def group_data(request: GroupDataRequest):
    """
    Group data by category or level
    
    Args:
        request: Request containing data and grouping parameters
        
    Returns:
        Grouped data structure
    """
    try:
        if request.group_by == 'category':
            grouped = GroupingEngine.group_by_category(request.data, request.use_leaf_only)
        elif request.group_by == 'level':
            grouped = GroupingEngine.group_by_level(request.data)
        else:
            raise ValueError(f"Unsupported grouping method: {request.group_by}")
        
        return {
            "status": "success",
            "grouped_data": grouped,
            "group_by": request.group_by
        }
        
    except Exception as e:
        error_detail = f"Error grouping data: {str(e)}"
        print(f"Data Grouping Error: {error_detail}")
        print(traceback.format_exc())
        raise HTTPException(status_code=500, detail=error_detail)


@app.post("/api/build-hierarchy")
async def build_hierarchy(request: BuildHierarchyRequest):
    """
    Build hierarchical data structure
    
    Args:
        request: Request containing data and hierarchy parameters
        
    Returns:
        Hierarchical data structure
    """
    try:
        if request.data_type == 'accert':
            hierarchy = HierarchyBuilder.build_accert_hierarchy(request.data)
        else:
            hierarchy = HierarchyBuilder.build_hierarchical_structure(request.data)
        
        return {
            "status": "success",
            "hierarchy": hierarchy,
            "data_type": request.data_type
        }
        
    except Exception as e:
        error_detail = f"Error building hierarchy: {str(e)}"
        print(f"Hierarchy Building Error: {error_detail}")
        print(traceback.format_exc())
        raise HTTPException(status_code=500, detail=error_detail)



@app.post("/api/calculate-percentages")
async def calculate_percentages(
    account_no: str = Form(...),
    item_data: str = Form(...),  # JSON string
    all_data: str = Form(...)   # JSON string
):
    """
    Calculate account percentages within parent group
    
    Args:
        account_no: Account number
        item_data: JSON string of item data
        all_data: JSON string of all data
        
    Returns:
        Percentage calculations
    """
    try:
        # Parse JSON data
        item_dict = json.loads(item_data)
        all_data_list = json.loads(all_data)
        
        percentages = CostCalculator.calculate_account_percentages(
            account_no, item_dict, all_data_list
        )
        
        return {
            "status": "success",
            "percentages": percentages
        }
        
    except Exception as e:
        error_detail = f"Error calculating percentages: {str(e)}"
        print(f"Percentage Calculation Error: {error_detail}")
        print(traceback.format_exc())
        raise HTTPException(status_code=500, detail=error_detail)


# Error handlers
@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "status": "error",
            "detail": exc.detail,
            "type": "HTTPException"
        }
    )


@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    error_detail = f"Internal server error: {str(exc)}"
    print(f"Unhandled Exception: {error_detail}")
    print(traceback.format_exc())
    
    return JSONResponse(
        status_code=500,
        content={
            "status": "error",
            "detail": error_detail,
            "type": "InternalServerError"
        }
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)