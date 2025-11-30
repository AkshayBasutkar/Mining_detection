# Illegal Mining Detection System

A complete end-to-end system for detecting and classifying illegal mining activities from satellite imagery and user-provided data.

## Quick Start

### Prerequisites

- **Python 3.8+** with pip
- **Node.js 18+** with npm
- **GDAL/GEOS** libraries (for geopandas/rasterio)

#### Installing GDAL on Windows

**Option 1: Using Conda (Recommended)**
```bash
conda install -c conda-forge gdal geopandas rasterio
```

**Option 2: Using OSGeo4W**
- Download from: https://trac.osgeo.org/osgeo4w/
- Install OSGeo4W and add to PATH

### Installation

#### 1. Backend Setup

```bash
# Install Python dependencies
cd backend
pip install -r requirements.txt
```

#### 2. Frontend Setup

```bash
# Install Node.js dependencies
cd frontend
npm install
```

### Running the Application

#### Option 1: Using Startup Scripts (Easiest)

**Windows:**
```bash
# Terminal 1: Start backend
start_backend.bat

# Terminal 2: Start frontend
start_frontend.bat
```

**Linux/Mac:**
```bash
# Terminal 1: Start backend
chmod +x start_backend.sh
./start_backend.sh

# Terminal 2: Start frontend
chmod +x start_frontend.sh
./start_frontend.sh
```

#### Option 2: Manual Start

**Backend (from project root):**
```bash
uvicorn backend.app:app --reload --host 0.0.0.0 --port 8000
```

**Frontend:**
```bash
cd frontend
npm run dev
```

### Access the Application

- **Frontend:** http://localhost:5173
- **Backend API:** http://localhost:8000
- **API Docs:** http://localhost:8000/docs

## Usage Guide

### Step-by-Step Workflow

1. **Open the Web Interface**
   - Navigate to http://localhost:5173

2. **Step 1: Analysis Parameters**
   - Enter job name (optional)
   - Select start and end dates
   - Paste AOI GeoJSON polygon:
     ```json
     {
       "type": "Polygon",
       "coordinates": [[
         [77.0, 23.0],
         [77.5, 23.0],
         [77.5, 23.5],
         [77.0, 23.5],
         [77.0, 23.0]
       ]]
     }
     ```
   - Set buffer tolerance (default: 10m)

3. **Step 2: Upload Satellite Imagery**
   - Upload GeoTIFF with Sentinel-2 bands:
     - Required: B2 (Blue), B3 (Green), B4 (Red), B8 (NIR), B11 (SWIR1), B12 (SWIR2)
   - Max size: 900 MB

4. **Step 3: Upload DEM**
   - Upload elevation GeoTIFF (SRTM/ALOS style)
   - Max size: 900 MB

5. **Step 4: Upload Lease Boundaries**
   - Upload Shapefile (`.zip`), GeoJSON (`.json`), or KML (`.kml`)
   - Max size: 200 MB

6. **Step 5: Optional SAR Data**
   - Upload Sentinel-1 SAR if available (optional)

7. **Start Analysis**
   - Click "Start Analysis"
   - Monitor progress in real-time

8. **View Results**
   - **Map:** Color-coded polygons (Green=Legal, Orange=Mixed, Red=Illegal)
   - **Summary Cards:** Statistics and compliance rates
   - **Download:** GeoJSON, CSV, or PDF reports

## File Format Requirements

### Satellite Imagery
- **Format:** Multi-band GeoTIFF (`.tif` or `.tiff`)
- **Required Bands:** B2, B3, B4, B8, B11, B12
- **CRS:** Any valid coordinate reference system
- **Coverage:** Must cover your AOI

### DEM (Digital Elevation Model)
- **Format:** Single-band GeoTIFF
- **Values:** Elevation in meters
- **CRS:** Any valid coordinate reference system

### Lease Boundaries
- **Shapefile:** ZIP containing `.shp`, `.shx`, `.dbf` (and optionally `.prj`)
- **GeoJSON:** Standard GeoJSON FeatureCollection
- **KML:** Standard KML format
- **Attributes:** Should include lease identifiers

## API Endpoints

### Health Check
```bash
GET /api/health
```

### Upload Files
```bash
POST /api/upload-raster?raster_type={imagery|dem|sar}
POST /api/upload-lease
```

### Start Analysis
```bash
POST /api/detect
Content-Type: application/json

{
  "start_date": "2024-01-01",
  "end_date": "2024-12-31",
  "aoi": {"geojson": {...}},
  "raster_file_id": "...",
  "dem_file_id": "...",
  "lease_file_id": "...",
  "optional_sar_file_id": "...",
  "buffer_meters": 10.0
}
```

### Get Results
```bash
GET /api/results/{job_id}
GET /api/illegal-mining-results/{job_id}
```

### Download Exports
```bash
GET /api/download/{job_id}/{geojson|csv}
GET /api/report/{job_id}
```

## Configuration

Environment variables (optional):

```bash
MAX_RASTER_SIZE_MB=900
MAX_VECTOR_SIZE_MB=200
MIN_POLYGON_AREA_HA=0.001
BUFFER_TOLERANCE_M=10
OUTSIDE_TOLERANCE_HA=0.01
```

## Troubleshooting

### Backend Won't Start

**Error: `ImportError: attempted relative import with no known parent package`**
- **Solution:** Run uvicorn from the project root, not the backend directory:
  ```bash
  # Correct (from project root)
  uvicorn backend.app:app --reload
  
  # Wrong (from backend directory)
  cd backend
  uvicorn app:app --reload
  ```

**Error: GDAL/GEOS not found**
- **Solution:** Install via conda:
  ```bash
  conda install -c conda-forge gdal geopandas rasterio
  ```

### Frontend Won't Start

**Error: Port 5173 already in use**
- **Solution:** Change port in `frontend/vite.config.ts` or kill the process using port 5173

**Error: Module not found**
- **Solution:** Reinstall dependencies:
  ```bash
  cd frontend
  rm -rf node_modules package-lock.json
  npm install
  ```

### File Upload Fails

- Check file size limits (900 MB for rasters, 200 MB for vectors)
- Verify file format matches requirements
- Ensure all required bands are present in imagery
- Check browser console for detailed errors

### Analysis Fails

- Verify AOI GeoJSON is valid
- Ensure uploaded files cover the AOI area
- Check backend terminal for detailed error messages
- Verify all required bands (B2, B3, B4, B8, B11, B12) are in imagery

## Testing

Run the test suite:

```bash
# From project root
python -m pytest backend/tests/ -v
```

All 9 tests should pass:
- 3 API endpoint tests
- 3 illegal mining analysis tests
- 3 mining detection tests

## Architecture

- **Backend:** FastAPI (Python) - Port 8000
- **Frontend:** React + TypeScript + Vite - Port 5173
- **Mapping:** Leaflet
- **Processing:** Rasterio, GeoPandas, NumPy, SciPy

## License

See LICENSE file for details.

