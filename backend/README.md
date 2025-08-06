# ACCERT-Plus Backend

Backend API for ACCERT-Plus cost analysis calculations.

## Overview

This backend provides REST API endpoints for:
- CSV file processing and data validation
- ACCERT file parsing and analysis
- Cost calculations and metrics
- Hierarchical data structuring
- Chart data generation

## Setup

### Requirements

- Python 3.8+
- FastAPI
- Uvicorn

### Installation

1. Navigate to the backend directory:
```bash
cd backend
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

### Running the Server

Start the development server:
```bash
uvicorn api_server:app --reload --host 0.0.0.0 --port 8000
```

The API will be available at:
- Main API: `http://localhost:8000`
- Interactive docs: `http://localhost:8000/api/docs`
- ReDoc documentation: `http://localhost:8000/api/redoc`

## API Endpoints

### File Processing

- `POST /api/process-csv` - Process CSV files for MSBR/AHTR analysis
- `POST /api/process-accert` - Process ACCERT output files

### Calculations

- `POST /api/calculate-metrics` - Calculate cost metrics and totals
- `POST /api/group-data` - Group data by category or subcategory
- `POST /api/build-hierarchy` - Build hierarchical account structures

### Charts

- `POST /api/generate-chart-data` - Generate data for various chart types

## Module Structure

```
backend/
├── __init__.py           # Package initialization
├── api_server.py         # FastAPI application and routes
├── utils.py              # Utility functions (formatting, categorization)
├── data_processor.py     # CSV and ACCERT file processing
├── calculation_engine.py # Cost calculations and data structuring
├── requirements.txt      # Python dependencies
└── README.md            # This file
```

## Frontend Integration

The simplified frontend HTML files use the `AccertPlusAPI` client class to communicate with this backend. Make sure the backend is running before using the frontend applications.

## Development

To add new functionality:

1. Add business logic to the appropriate module (utils, data_processor, calculation_engine)
2. Create API endpoints in `api_server.py`
3. Update the frontend `api-client.js` if needed
4. Test the integration

## Author

**Daeho Chang**  
Argonne National Laboratory  
2025