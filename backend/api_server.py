"""ACCERT-Plus: validated file analysis and traceable cost models."""
import csv
import io
import json
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, StrictInt
from starlette.concurrency import run_in_threadpool
from .common.core import (
    CSVProcessor, ACCERTProcessor, CostCalculator, GroupingEngine, HierarchyBuilder,
    ChartDataGenerator, extract_power_output_from_text, validate_file_content,
)
from .common.cost_data import analyze_cost_data, decimal_value, json_number
from .common.models import estimate_scenario, estimate_statistical, analyze_lifecycle

app = FastAPI(title="ACCERT-Plus API", version="1.1.0", docs_url="/api/docs", redoc_url="/api/redoc")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=False,
                   allow_methods=["GET", "POST"], allow_headers=["Content-Type"])
MAX_UPLOAD_BYTES = 8 * 1024 * 1024


class RequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class DataRequest(RequestModel):
    data: List[Dict[str, Any]] = Field(min_length=1, max_length=100_000)


class CalculateMetricsRequest(DataRequest):
    use_leaf_only: bool = True
    electrical_output_mw: Optional[FiniteFloat] = Field(default=None, ge=0)
    thermal_output_mw: Optional[FiniteFloat] = Field(default=None, ge=0)


class GroupDataRequest(DataRequest):
    group_by: Literal["category", "level"] = "category"
    use_leaf_only: bool = True


class BuildHierarchyRequest(DataRequest):
    data_type: Literal["msbr", "ahtr", "accert"] = "msbr"


class ChartRequest(DataRequest):
    chart_type: Literal["pie", "bar", "doughnut"] = "pie"
    cost_type: Literal["total", "materials", "labor", "factory"] = "total"
    group_by: Literal["category", "subcategory", "account"] = "category"
    use_leaf_only: bool = True
    selected_row_ids: Optional[List[str]] = None


class ScenarioRequest(DataRequest):
    currency: str = Field(min_length=1, max_length=16)
    cost_scope: Literal["direct_construction", "total_project", "custom", "unspecified"] = "unspecified"
    reference_year: Optional[int] = Field(default=None, ge=1900, le=2200)
    target_year: Optional[int] = Field(default=None, ge=1900, le=2200)
    reference_capacity_mw: Optional[FiniteFloat] = Field(default=None, gt=0)
    target_capacity_mw: Optional[FiniteFloat] = Field(default=None, gt=0)
    reference_cost_index: FiniteFloat = Field(default=1, gt=0)
    target_cost_index: FiniteFloat = Field(default=1, gt=0)
    scaling_exponent: Optional[FiniteFloat] = Field(default=None, ge=0, le=2)
    min_scale_ratio: Optional[FiniteFloat] = Field(default=None, gt=0)
    max_scale_ratio: Optional[FiniteFloat] = Field(default=None, gt=0)
    scaling_source: Optional[str] = None
    component_multipliers: Dict[Literal["Factory Cost", "Materials", "Labor", "Total"], FiniteFloat] = Field(default_factory=dict)
    low_multiplier: Optional[FiniteFloat] = Field(default=None, ge=0, le=1)
    high_multiplier: Optional[FiniteFloat] = Field(default=None, ge=1)
    sensitivity_fraction: FiniteFloat = Field(default=0.1, gt=0, lt=1)
    estimate_class: Optional[StrictInt] = Field(default=None, ge=1, le=5)


class TrainingRecord(RequestModel):
    project_id: str = Field(min_length=1, max_length=128)
    capacity_mw: FiniteFloat = Field(gt=0)
    total_cost: FiniteFloat = Field(gt=0)
    cost_index: FiniteFloat = Field(gt=0)
    technology: str = Field(min_length=1)
    currency: str = Field(min_length=1)
    cost_scope: str = Field(min_length=1)
    index_series: str = Field(min_length=1)


class StatisticalRequest(RequestModel):
    records: List[TrainingRecord] = Field(min_length=6, max_length=500)
    target_capacity_mw: FiniteFloat = Field(gt=0)
    reference_cost_index: FiniteFloat = Field(gt=0)
    target_cost_index: FiniteFloat = Field(gt=0)
    technology: str = Field(min_length=1)
    currency: str = Field(min_length=1)
    cost_scope: str = Field(min_length=1)
    index_series: str = Field(min_length=1)
    max_validation_mape_pct: Optional[FiniteFloat] = Field(default=None, ge=0)


class LifecycleRequest(RequestModel):
    construction_schedule: List[FiniteFloat] = Field(min_length=1, max_length=15)
    operating_years: int = Field(ge=1, le=100)
    electrical_output_mw: FiniteFloat = Field(gt=0)
    capacity_factor: FiniteFloat = Field(gt=0, le=1)
    discount_rate: FiniteFloat = Field(gt=-1, le=1)
    annual_fixed_opex: FiniteFloat = Field(ge=0)
    variable_opex_per_kwh: FiniteFloat = Field(ge=0)
    fuel_cost_per_kwh: FiniteFloat = Field(ge=0)
    electricity_price_per_kwh: FiniteFloat = Field(ge=0)
    decommissioning_cost: FiniteFloat = Field(default=0, ge=0)
    salvage_value: FiniteFloat = Field(default=0, ge=0)
    annual_degradation: FiniteFloat = Field(default=0, ge=0, lt=1)
    opex_escalation: FiniteFloat = Field(default=0, gt=-1, le=1)
    price_escalation: FiniteFloat = Field(default=0, gt=-1, le=1)
    currency: str = Field(min_length=1)
    price_year: int = Field(ge=1900, le=2200)
    discount_basis: Literal["real", "nominal"]
    capital_cost_scope: Literal["direct_construction", "total_project", "custom", "unspecified"] = "unspecified"


def checked(function, *args, **kwargs):
    try:
        return function(*args, **kwargs)
    except (ValueError, TypeError, KeyError, OverflowError, ArithmeticError, csv.Error) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


async def read_text(file):
    content = bytearray()
    try:
        while True:
            chunk = await file.read(64 * 1024)
            if not chunk:
                break
            content.extend(chunk)
            if len(content) > MAX_UPLOAD_BYTES:
                raise HTTPException(status_code=413, detail="File exceeds the 8 MiB upload limit")
        try:
            return content.decode("utf-8-sig"), len(content)
        except UnicodeDecodeError as exc:
            raise HTTPException(status_code=400, detail="File must be UTF-8 encoded") from exc
    finally:
        await file.close()


@app.get("/api/health")
def health_check():
    return {"status": "healthy", "service": "ACCERT-Plus API"}


@app.post("/api/process-csv")
async def process_csv_file(file: UploadFile = File(...), data_type: Literal["msbr", "ahtr"] = Form("msbr")):
    text, size = await read_text(file)
    result = await run_in_threadpool(checked, CSVProcessor.process_csv_with_diagnostics, text, data_type)
    analysis = await run_in_threadpool(checked, analyze_cost_data, result["data"])
    return {"status": "success", "data": result["data"], "analysis": analysis,
            "warnings": result["warnings"] + analysis["blocking_issues"],
            "validation": validate_file_content(text, "csv"),
            "file_info": {"filename": file.filename, "size": size, "rows_processed": len(result["data"])}}


@app.post("/api/process-accert")
async def process_accert_file(file: UploadFile = File(...)):
    text, size = await read_text(file)
    validation = validate_file_content(text, "accert")
    if not validation["is_valid"]:
        raise HTTPException(status_code=400, detail=validation["message"])
    header, rows = await run_in_threadpool(checked, ACCERTProcessor.extract_table_from_text, text)
    data = await run_in_threadpool(checked, ACCERTProcessor.process_accert_data, header, rows)
    return {"status": "success", "data": data, "power_output": extract_power_output_from_text(text),
            "validation": validation, "warnings": [{"code": "ACCERT_UNIT_UNCONFIRMED", "message": "ACCERT source cost units must be confirmed before cost-model use"}],
            "file_info": {"filename": file.filename, "size": size, "rows_processed": len(data), "headers": header}}


@app.post("/api/calculate-metrics")
def calculate_metrics(request: CalculateMetricsRequest):
    totals = checked(CostCalculator.calculate_totals, request.data, request.use_leaf_only)
    return {"status": "success", "metrics": {**totals,
            **checked(CostCalculator.calculate_cost_per_kw, totals["total_cost"], request.electrical_output_mw),
            "electrical_output_mw": request.electrical_output_mw, "thermal_output_mw": request.thermal_output_mw}}


@app.post("/api/analyze-cost-data")
def analyze_data(request: DataRequest):
    return {"status": "success", "analysis": checked(analyze_cost_data, request.data)}


@app.post("/api/generate-chart-data")
def generate_chart_data(request: ChartRequest):
    return {"status": "success", "chart_data": checked(ChartDataGenerator.generate_chart_data,
            request.data, request.chart_type, request.cost_type, request.group_by, request.use_leaf_only, request.selected_row_ids)}


@app.post("/api/group-data")
def group_data(request: GroupDataRequest):
    fn = GroupingEngine.group_by_category if request.group_by == "category" else GroupingEngine.group_by_level
    grouped = checked(fn, request.data, request.use_leaf_only) if request.group_by == "category" else checked(fn, request.data)
    return {"status": "success", "grouped_data": grouped, "group_by": request.group_by}


@app.post("/api/build-hierarchy")
def build_hierarchy(request: BuildHierarchyRequest):
    return {"status": "success", "hierarchy": checked(HierarchyBuilder.build_hierarchical_structure, request.data), "data_type": request.data_type}


@app.post("/api/calculate-percentages")
def calculate_percentages(account_no: str = Form(...), item_data: str = Form(...), all_data: str = Form(...)):
    item, rows = checked(json.loads, item_data), checked(json.loads, all_data)
    if not isinstance(item, dict) or not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise HTTPException(status_code=400, detail="Expected an item object and an array of row objects")
    return {"status": "success", "percentages": checked(CostCalculator.calculate_account_percentages, account_no, item, rows)}


@app.post("/api/estimate-scenario")
def scenario(request: ScenarioRequest):
    if request.reference_capacity_mw != request.target_capacity_mw and not request.scaling_source:
        raise HTTPException(status_code=400, detail="Provide a source/justification for capacity scaling assumptions")
    return {"status": "success", "estimate": checked(estimate_scenario, request.data, request.model_dump(exclude={"data"}))}


@app.post("/api/process-training-csv")
async def process_training(file: UploadFile = File(...)):
    text, _ = await read_text(file)
    def parse_training():
        reader = csv.DictReader(io.StringIO(text), strict=True)
        required = set(TrainingRecord.model_fields)
        if not reader.fieldnames or required - set(reader.fieldnames):
            raise ValueError("Training CSV must include: " + ", ".join(sorted(required)))
        if len(reader.fieldnames) != len(set(reader.fieldnames)):
            raise ValueError("Training CSV has duplicate column headers")
        records = []
        for row in reader:
            if len(records) >= 500:
                raise ValueError("Training CSV exceeds 500 projects")
            if any(str(value).strip() for value in row.get(None, [])):
                raise ValueError(f"Training CSV row {reader.line_num} has unexpected extra values")
            cleaned = {key: row[key] for key in required}
            for key in ["capacity_mw", "total_cost", "cost_index"]:
                cleaned[key] = json_number(decimal_value(cleaned[key]))
            records.append(TrainingRecord.model_validate(cleaned).model_dump())
        return records
    records = await run_in_threadpool(checked, parse_training)
    return {"status": "success", "records": records, "independent_projects": len({r["project_id"] for r in records})}


@app.post("/api/estimate-statistical")
def statistical(request: StatisticalRequest):
    records = [r.model_dump() for r in request.records]
    return {"status": "success", "estimate": checked(estimate_statistical, records, request.model_dump(exclude={"records"}))}


@app.post("/api/analyze-lifecycle")
def lifecycle(request: LifecycleRequest):
    return {"status": "success", "analysis": checked(analyze_lifecycle, request.model_dump())}


@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    return JSONResponse(status_code=exc.status_code, content={"status": "error", "detail": exc.detail})


# API and static UI share an origin; no hardcoded client port is required.
app.mount("/", StaticFiles(directory=Path(__file__).resolve().parents[1] / "frontend", html=True), name="frontend")
