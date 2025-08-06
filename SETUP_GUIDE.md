# ACCERT-Plus Setup Guide

This guide will help you set up the ACCERT-Plus application with its new backend-powered architecture.

## Overview

The application has been restructured into:
- **Backend**: Python FastAPI server handling calculations and data processing
- **Frontend**: Simplified HTML pages that call the backend APIs

## Prerequisites

- Python 3.8 or higher
- A modern web browser
- Basic command line knowledge

## Quick Start

### Step 1: Start the Backend Server

1. Open a terminal/command prompt
2. Navigate to the backend directory:
   ```bash
   cd backend
   ```

3. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```

4. Start the backend server:
   ```bash
   uvicorn api_server:app --reload --host 0.0.0.0 --port 8000
   ```

5. Verify the server is running by visiting:
   - Main API: http://localhost:8000
   - API Documentation: http://localhost:8000/api/docs

### Step 2: Access the Frontend

1. Open your web browser
2. Navigate to the `frontend` directory and open `index.html`
3. Choose one of the backend-powered analysis tools:
   - **MSBR Cost Analysis (Backend-Powered)**
   - **AHTR Cost Analysis (Backend-Powered)**  
   - **Integrated ACCERT Analyzer (Backend-Powered)**

## Application Features

### Backend-Powered Tools (Recommended)

These new versions offload all calculations to the Python backend:

- **Simplified JavaScript**: Frontend focuses on UI and API calls
- **Better Performance**: Heavy calculations run on the backend
- **Consistent Logic**: All calculation logic centralized in Python
- **Maintainability**: Easier to update and extend

### Legacy Tools

The original standalone HTML versions are still available but may be deprecated in future versions.

## File Structure

```
beta lab/
├── backend/
│   ├── __init__.py
│   ├── api_server.py          # FastAPI application
│   ├── utils.py               # Utility functions
│   ├── data_processor.py      # File processing
│   ├── calculation_engine.py  # Cost calculations
│   ├── requirements.txt       # Python dependencies
│   └── README.md             # Backend documentation
├── frontend/
│   ├── index.html                              # Main portal
│   ├── js/
│   │   └── api-client.js                      # API client library
│   ├── msbr_table_display_simplified.html     # Backend-powered MSBR
│   ├── AHTR_table_display_simplified.html     # Backend-powered AHTR
│   ├── integrated_accert_analyzer_simplified.html # Backend-powered analyzer
│   ├── msbr_table_display.html                # Legacy MSBR
│   ├── AHTR_table_display.html                # Legacy AHTR
│   ├── integrated_accert_analyzer.html        # Legacy analyzer
│   └── argonne logo.png                       # Logo file
└── SETUP_GUIDE.md                            # This file
```

## Using the Application

### 1. Load Data
- Click "Load CSV Data" or "Load ACCERT Data" 
- Select your input file
- The backend will process the file and return structured data

### 2. View Metrics
- Total costs, materials, and labor are calculated automatically
- Cost per kW is computed based on electrical output
- All calculations happen on the backend

### 3. Interact with Data
- Search and filter using the table controls
- Group data by category or hierarchically
- Download results as CSV
- Print reports to PDF

## Troubleshooting

### Backend Server Issues

**Problem**: `uvicorn: command not found`
**Solution**: Make sure you've installed the requirements: `pip install -r requirements.txt`

**Problem**: `Port 8000 already in use`
**Solution**: Use a different port: `uvicorn api_server:app --reload --host 0.0.0.0 --port 8001`

**Problem**: `CORS errors in browser`
**Solution**: Make sure the backend server is running and accessible

### Frontend Issues

**Problem**: "API client not found" errors
**Solution**: Ensure `js/api-client.js` is loaded and the backend is running

**Problem**: File upload not working
**Solution**: Check that the backend server is accessible at http://localhost:8000

## Development

### Adding New Features

1. **Backend Changes**: Add logic to the appropriate module in `backend/`
2. **API Endpoints**: Create new routes in `api_server.py`
3. **Frontend Integration**: Update `api-client.js` and HTML files as needed

### API Documentation

Visit http://localhost:8000/api/docs for interactive API documentation when the server is running.

## Support

For questions or issues:
- Check the backend logs in the terminal where you started the server
- Review the browser developer console for frontend errors
- Refer to the API documentation for endpoint details

## Author

**Daeho Chang**  
Argonne National Laboratory  
2025