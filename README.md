# JalDrishti

**Turning watershed field data and satellite imagery into verifiable environmental intelligence.**

JalDrishti is a GIS-based watershed monitoring and environmental intelligence platform originally developed for the Smart India Hackathon (SIH). It integrates interactive Leaflet mapping, geo-tagged field evidence, multi-provider satellite imagery (Sentinel-2 L2A & Esri Wayback), spectral index analysis (NDVI, McFeeters NDWI, change detection), PostGIS spatial analytics, Supabase Storage, and an extensible YOLOv11 computer vision pipeline.

[![React](https://img.shields.io/badge/React-18.3-61DAFB?logo=react&logoColor=white)](https://react.dev/)
[![Vite](https://img.shields.io/badge/Vite-5.4-646CFF?logo=vite&logoColor=white)](https://vitejs.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostGIS](https://img.shields.io/badge/PostgreSQL-PostGIS-336791?logo=postgresql&logoColor=white)](https://postgis.net/)
[![Supabase](https://img.shields.io/badge/Supabase-DB%20%26%20Storage-3ECF8E?logo=supabase&logoColor=white)](https://supabase.com/)
[![Leaflet](https://img.shields.io/badge/Leaflet-1.9-199900?logo=leaflet&logoColor=white)](https://leafletjs.com/)

- **Repository:** [https://github.com/sxm-fr/JalDrishti](https://github.com/sxm-fr/JalDrishti)
- **Live Frontend (Vercel):** [https://jal-drishti-brown.vercel.app](https://jal-drishti-brown.vercel.app)
- **Live Backend API (Render):** [https://jaldrishti-62s0.onrender.com/docs](https://jaldrishti-62s0.onrender.com/docs)

---

## Table of Contents

- [Overview](#overview)
- [Problem Statement](#problem-statement)
- [Solution](#solution)
- [Key Features](#key-features)
- [Screenshots and Demo](#screenshots-and-demo)
- [System Architecture](#system-architecture)
- [Technology Stack](#technology-stack)
- [Project Structure](#project-structure)
- [Installation and Local Setup](#installation-and-local-setup)
- [Environment Variables](#environment-variables)
- [Running the Application](#running-the-application)
- [API Documentation](#api-documentation)
- [Database and GIS Architecture](#database-and-gis-architecture)
- [AI and Environmental Analysis](#ai-and-environmental-analysis)
- [Deployment](#deployment)
- [Testing](#testing)
- [Security](#security)
- [Limitations](#limitations)
- [Roadmap](#roadmap)
- [Contributors](#contributors)
- [Acknowledgements](#acknowledgements)

---

## Overview

Watershed management requires continuous visibility into both ground-level conditions (check dams, farm ponds, percolation tanks, contour trenches) and landscape-scale vegetation and surface-water dynamics. **JalDrishti** bridges field evidence collection with remote sensing and spatial databases in a single web platform:

- Field teams submit geo-tagged evidence with automated image clarity checks.
- Analysts inspect micro-watershed boundaries, run point-in-polygon and bounding-box queries, and compute georeferenced **NDVI**, **NDWI**, and **multi-temporal change rasters** from Sentinel-2 spectral bands.
- Spatial records, rasters, and evidence assets are persisted in PostgreSQL/PostGIS and private Supabase Storage buckets.

---

## Problem Statement

Traditional watershed monitoring workflows often suffer from:

- **Fragmented field evidence:** Ground-truth photos and observations are stored in disconnected spreadsheets or messaging apps without spatial indexing or image quality verification.
- **Limited spatial intelligence:** Non-GIS teams lack accessible tools to query intersecting watershed basins, calculate geodesic areas in hectares, or transform coordinates across projections.
- **Delayed environmental change tracking:** Detecting seasonal vs. structural changes in surface water and vegetation requires aligned multi-temporal spectral bands (`B03`, `B04`, `B08`) rather than ad-hoc RGB comparisons.
- **Manual visual inspection bottlenecks:** Identifying water bodies, solid waste accumulation, encroachment, vegetation, and drainage issues across large catchments is time-consuming without structured computer vision pipelines.

---

## Solution

JalDrishti unifies these workflows into a full-stack geospatial architecture:

- **Interactive GIS Dashboard:** React + Leaflet map displaying watershed polygons (`EPSG:4326`), geo-tagged evidence markers, spatial lookup readouts, and layer toggles.
- **Multi-Provider Satellite Retrieval & Comparison:** Unified provider abstraction across **Copernicus Data Space Ecosystem (CDSE)**, **Element84 Earth Search STAC (Sentinel-2 L2A)**, and **Esri World Imagery Wayback**, with location-based search and a synchronized before-and-after comparison slider.
- **Spectral Remote Sensing Pipeline:** Real **NDVI** `(B08 - B04) / (B08 + B04)`, **McFeeters NDWI** `(B03 - B08) / (B03 + B08)`, and **change detection** with cloud/nodata masking, GeoTIFF export, and hectare area statistics.
- **PostGIS Spatial Engine:** Non-destructive SQL migrations (`001`–`004`), `GIST` spatial indexes, geodesic `ST_Area` calculations, and 7 spatial RPC functions with an in-memory GeoJSON fallback when offline.
- **Private Evidence & Raster Storage:** Supabase Storage integration with 4 private buckets, signed URL retrieval, metadata synchronization (`storage_objects`), and rollback cleanup on failed DB sync.
- **Extensible YOLOv11 Pipeline:** Architecture-verified `.pt`/`.onnx` inference service with georeferenced detection mapping, CPU/GPU fallback, and honest reporting when trained weights are absent.

---

## Key Features

### Implemented

- **Interactive GIS Dashboard (`src/App.jsx`):** Responsive desktop/mobile dashboard with KPI metrics, asset verification table, evidence submission workflow, and Leaflet satellite/hybrid map.
- **Watershed Mapping & Spatial Querying (`backend/app/api/gis.py`, `backend/app/services/gis_postgis.py`):** Point-in-watershed lookup, radius asset search (`ST_DWithin`), bounding-box queries (`ST_MakeEnvelope`), polygon intersection with overlap hectares, and `EPSG:4326` ↔ `AUTO_UTM` coordinate transformation.
- **Geospatial Field Evidence (`POST /api/evidence`):** Captures village, asset type, asset ID, GPS coordinates, and image uploads with OpenCV Laplacian clarity scoring.
- **Satellite Imagery Search & Before/After Comparison (`src/components/SatelliteComparePanel.jsx`, `backend/app/api/satellite.py`):** Point and GeoJSON boundary search, date-range and cloud-cover filtering, synchronized side-by-side zoom, and draggable comparison slider.
- **NDVI & NDWI Spectral Analysis (`backend/app/services/ndvi_service.py`, `ndwi_service.py`):** Uses aligned Sentinel-2 `B03`, `B04`, and `B08` bands with nodata/zero-denominator masking, georeferenced GeoTIFF generation, and vegetation/water density legends.
- **Satellite Change Detection (`backend/app/services/change_detection_service.py`):** Aligns before/after rasters, computes pixel-wise NDVI/NDWI deltas, masks clouds/invalid pixels, and reports changed area in hectares with seasonal confidence notes.
- **Supabase Database & Private Storage (`backend/app/api/storage.py`, `backend/db/migrations/`):** 4 idempotent SQL migrations (`001`–`004`), RLS policies, `storage_objects` synchronization, raw/base64 uploads (up to 50 MB / 25 MB), and signed URL downloads.

### Partially Implemented / Pending External Assets

- **YOLOv11 Environmental Detection (`backend/app/services/yolo_service.py`, `src/components/YoloDetectionPanel.jsx`):** Full inference, preprocessing, georeferencing, category filtering, and dashboard integration are implemented. However, **no trained `.pt` or `.onnx` weights are included in the repository**, and `yolo/data.yaml` currently defines only `0: watershed` (see [AI and Environmental Analysis](#ai-and-environmental-analysis)).
- **Google Earth Engine Integration (`/api/earthengine/*`):** Optional initialization and NDVI tile endpoints exist in `backend/app/main.py`; requires active `EE_PROJECT_ID` credentials in the runtime environment.

---

## Screenshots and Demo

No screenshot files are currently checked into the repository. To include visuals on GitHub, capture screenshots of the running application and save them under `docs/screenshots/`:

| View | Expected Path | Description |
|---|---|---|
| Main GIS Dashboard | `docs/screenshots/01-dashboard.png` | Asset KPIs, evidence table, and interactive Leaflet watershed map |
| Before/After Satellite Slider | `docs/screenshots/02-satellite-compare.png` | Synchronized dual-date comparison slider and metadata cards |
| NDVI / NDWI & Change Detection | `docs/screenshots/03-spectral-indices.png` | Georeferenced spectral overlay, legend, and hectare change stats |
| YOLOv11 Detection Panel | `docs/screenshots/04-yolo-detections.png` | Bounding-box overlay, confidence scores, and category filters |

Once added, reference them here using relative Markdown image syntax (e.g., `![JalDrishti Dashboard](docs/screenshots/01-dashboard.png)`).

---

## System Architecture

```mermaid
flowchart LR
    User["User Browser (Desktop / Mobile)"] --> Vercel["React 18 + Vite + Leaflet (Vercel)"]
    Vercel -->|"HTTPS REST + Optional Bearer JWT"| API["FastAPI Backend (Render Docker)"]

    subgraph Backend["FastAPI Services"]
        API --> GIS["GIS & PostGIS Engine"]
        API --> Sat["Satellite Provider Abstraction"]
        API --> Spec["NDVI / NDWI / Change Detection (Rasterio + NumPy)"]
        API --> YOLO["YOLOv11 Inference Service (ONNX / Ultralytics)"]
        API --> Store["Supabase Storage & DB Sync"]
    end

    GIS -->|"psycopg3 (DATABASE_URL)"| PG["PostgreSQL + PostGIS (Supabase)"]
    Store -->|"service_role REST + Storage API"| Supa["Supabase Auth & 4 Private Buckets"]
    Sat -->|"STAC / Process API"| CDSE["Copernicus CDSE & Element84 Earth Search"]
    Sat -->|"WMTS"| Esri["Esri World Imagery Wayback"]
```

---

## Technology Stack

| Layer | Technology | Purpose & Actual Usage in JalDrishti |
|---|---|---|
| **Frontend** | React `18.3.1`, Vite `5.4.21` | Single-page application, dashboard state, dev proxy (`:5501` → `:8001`), production bundle |
| **Mapping** | Leaflet `1.9.4` | Interactive watershed polygons, evidence markers, GeoJSON/raster overlays, bbox selection |
| **Frontend Auth/Client** | `@supabase/supabase-js` `2.121.0` | Optional public anon client (`src/utils/supabaseClient.js`) |
| **Backend API** | FastAPI `>=0.115.0`, Uvicorn, Pydantic v2 | REST API (`backend/app/main.py` & `backend/app/api/*`), OpenAPI docs, CORS & body-limit middleware |
| **Database & GIS** | PostgreSQL, PostGIS, `psycopg[binary]` `>=3.2.0` | `EPSG:4326` geometry storage, `GIST` indexes, `ST_Area`/`ST_DWithin`/`ST_Intersects` RPCs, SQL migrations |
| **BaaS & Storage** | Supabase (`supabase>=2.10.0`) | Service-role DB access, JWT verification (`verify_bearer_token`), 4 private Storage buckets |
| **Raster & CV** | `rasterio>=1.4.0`, `numpy`, `opencv-python-headless` | Sentinel-2 band alignment, GeoTIFF generation, Laplacian clarity checks, letterbox/NMS inference |
| **Satellite APIs** | `requests`, `earthengine-api>=1.0.0` | CDSE OAuth2/STAC, Element84 STAC, Esri Wayback WMTS, optional Google Earth Engine |
| **Testing** | `pytest`, `vitest`, Testing Library, `jsdom` | 64 backend tests (`backend/tests/`) and 16 frontend tests (`src/components/__tests__/`) |
| **Deployment** | Docker, Render (`render.yaml`), Vercel (`vercel.json`) | Containerized FastAPI on Render Free; static Vite SPA with rewrite fallback on Vercel |

---

## Project Structure

```text
JalDrishti/
├── .env.example                          # Frontend environment template
├── .env.production                       # Production VITE_API_BASE_URL for Vercel
├── index.html                            # Vite entry HTML
├── package.json                          # Frontend scripts & dependencies
├── render.yaml                           # Render Docker blueprint
├── vercel.json                           # Vercel SPA rewrites & security headers
├── vite.config.js                        # Vite dev server (:5501), proxy, Vitest config
├── docs/
│   └── SATELLITE_PROVIDERS.md            # Satellite provider integration notes
├── src/
│   ├── App.jsx                           # Main application shell & dashboard
│   ├── components/
│   │   ├── Header.jsx                    # Navigation bar
│   │   ├── SatelliteComparePanel.jsx     # Satellite search, comparison slider, NDVI/NDWI/Change UI
│   │   ├── YoloDetectionPanel.jsx        # YOLOv11 upload, filters & overlay UI
│   │   └── __tests__/                    # Vitest integration tests
│   └── utils/
│       ├── apiConfig.js                  # Centralized API_BASE & fetchApiJson helper
│       ├── satelliteClient.js            # Satellite/spectral validation & client helpers
│       └── supabaseClient.js             # Public anon Supabase browser client
├── yolo/
│   ├── README.md                         # YOLOv11 training, export & weight setup guide
│   └── data.yaml                         # Dataset class mapping (currently 0: watershed)
└── backend/
    ├── Dockerfile                        # Python 3.12-slim + GDAL/OpenCV system deps
    ├── main.py                           # Root ASGI shim (`uvicorn main:app`)
    ├── pyproject.toml                    # Backend project metadata
    ├── requirements.txt                  # Python dependencies
    ├── .env.example                      # Backend environment template
    ├── app/
    │   ├── main.py                       # FastAPI app, lifespan, middleware, core routes
    │   ├── api/                          # Modular routers (gis, satellite, ndvi, ndwi, change_detection, indices, storage, yolo)
    │   ├── core/supabase.py              # Supabase admin/user clients, JWT check & psycopg connection factory
    │   └── services/                     # GIS, migrations, spectral rasters, satellite providers, storage & YOLO logic
    ├── db/
    │   ├── postgis_schema.sql            # Reference PostGIS schema & RPC definitions
    │   └── migrations/                   # Forward (.up.sql) & rollback (.down.sql) migrations 001–004
    ├── scripts/                          # Utility & migration scripts
    └── tests/                            # Pytest unit & integration suites
```

---

## Installation and Local Setup

### Prerequisites

- **Node.js** 18+ and `npm`
- **Python** 3.12+ (3.12 used in Docker; compatible with 3.12–3.14)
- **Git**
- *(Optional)* A **Supabase** project with PostgreSQL + PostGIS enabled for live database & storage persistence

### 1. Clone the Repository

```bash
git clone https://github.com/sxm-fr/JalDrishti.git
cd JalDrishti
```

### 2. Frontend Setup

```bash
npm install
cp .env.example .env
```

Leave `VITE_API_BASE_URL` empty in `.env` during local development so Vite proxies `/api/*` requests to `http://127.0.0.1:8001`.

### 3. Backend Setup

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
cd ..
```

Edit `backend/.env` with your local or Supabase credentials (never commit `.env` files).

---

## Environment Variables

### Frontend (`.env` / Vercel)

| Variable | Purpose | Required | Where Used |
|---|---|---|---|
| `VITE_API_BASE_URL` | Deployed FastAPI base URL (empty in local dev to use Vite proxy) | Production only | `src/utils/apiConfig.js` |
| `VITE_SUPABASE_URL` | Public Supabase project URL | Optional | `src/utils/supabaseClient.js` |
| `VITE_SUPABASE_ANON_KEY` | Public Supabase anon key (never use `service_role` here) | Optional | `src/utils/supabaseClient.js` |
| `VITE_PROXY_TARGET` | Override Vite dev `/api` proxy target (defaults to `http://127.0.0.1:8001`) | Optional | `vite.config.js` |

### Backend (`backend/.env` / Render)

| Variable | Purpose | Required | Where Used |
|---|---|---|---|
| `DATABASE_URL` | Direct PostgreSQL connection string for PostGIS migrations & checks | Recommended | `backend/app/core/supabase.py`, `db_migrations.py` |
| `SUPABASE_URL` | Supabase project URL | Recommended | `backend/app/core/supabase.py` |
| `SUPABASE_SERVICE_ROLE_KEY` | Backend-only privileged key for PostGIS writes, RLS bypass & private Storage | Recommended | `backend/app/core/supabase.py` |
| `SUPABASE_ANON_KEY` | Public anon key for user-scoped RLS operations | Optional | `backend/app/core/supabase.py` |
| `SUPABASE_KEY` | Legacy fallback if `SUPABASE_SERVICE_ROLE_KEY` is unset | Optional | `backend/app/core/supabase.py` |
| `SUPABASE_REQUIRE_AUTH` | Set `true` to enforce Bearer JWT on protected write/upload/delete routes (`false` default) | Optional | `backend/app/main.py`, `gis.py`, `storage.py` |
| `CDSE_CLIENT_ID` | Copernicus Data Space Ecosystem OAuth2 client ID (10m/20m/60m Sentinel Hub API) | Optional | `backend/app/services/satellite_providers.py` |
| `CDSE_CLIENT_SECRET` | Copernicus Data Space Ecosystem OAuth2 client secret | Optional | `backend/app/services/satellite_providers.py` |
| `CDSE_TOKEN_URL` | CDSE OAuth2 token endpoint | Optional | `backend/app/services/satellite_providers.py` |
| `CDSE_PROCESS_URL` | CDSE Sentinel Hub Process API endpoint | Optional | `backend/app/services/satellite_providers.py` |
| `SATELLITE_REQUEST_TIMEOUT_S` | HTTP timeout in seconds for satellite providers (default `20`) | Optional | `backend/app/services/satellite_providers.py` |
| `SATELLITE_MAX_RETRIES` | Retry count for transient satellite HTTP errors (default `3`) | Optional | `backend/app/services/satellite_providers.py` |
| `ALLOWED_ORIGINS` | Comma-separated extra CORS origins (alongside localhost & `*.vercel.app`) | Production | `backend/app/main.py`, `render.yaml` |
| `YOLO_WEIGHTS_PATH` | Path to `.pt` or `.onnx` YOLOv11 weights | Optional | `backend/app/services/yolo_service.py` |
| `YOLO_DATA_YAML` | Path to dataset YAML (default `yolo/data.yaml`) | Optional | `backend/app/services/yolo_service.py` |
| `YOLO_CONF_THRESHOLD` | Minimum detection confidence (`0.01`–`0.99`, default `0.25`) | Optional | `backend/app/services/yolo_service.py` |
| `YOLO_DEVICE` | Accelerator preference (`auto`, `cuda`, `mps`, `cpu`) | Optional | `backend/app/services/yolo_service.py` |
| `MAX_CONCURRENT_INFERENCE` | Semaphore bound for concurrent YOLO inference (default `2`) | Optional | `backend/app/api/yolo.py`, `render.yaml` |
| `EE_PROJECT_ID` | Google Earth Engine project ID | Optional | `backend/app/main.py` |

---

## Running the Application

Start the FastAPI backend on port `8001` (matching Vite's default proxy target):

```bash
cd backend
.venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 8001
```

In a second terminal, start the Vite frontend on port `5501`:

```bash
npm run dev
```

### Local Development URLs

- **Frontend UI:** `http://localhost:5501`
- **Backend Health Check:** `http://127.0.0.1:8001/api/health` (or `/health`)
- **Swagger API Docs:** `http://127.0.0.1:8001/docs`
- **OpenAPI Schema:** `http://127.0.0.1:8001/openapi.json`

---

## API Documentation

### Health & Core Dashboard

| Method | Route | Purpose | Auth |
|---|---|---|---|
| `GET` | `/` | Root API status summary | Public |
| `GET` | `/health`, `/api/health` | Service health check and evidence record count | Public |
| `GET` | `/api/metrics` | Aggregated dashboard, GIS, and storage metrics | Public |
| `GET` | `/api/analysis` | CV clarity & YOLOv11 coverage summary | Public |

### Evidence

| Method | Route | Purpose | Auth |
|---|---|---|---|
| `GET` | `/api/evidence` | List field evidence records | Public |
| `POST` | `/api/evidence` | Submit geo-tagged evidence with clarity check & optional storage upload | Optional / Bearer JWT when `SUPABASE_REQUIRE_AUTH=true` |

### GIS & PostGIS (`/api/gis`)

| Method | Route | Purpose | Auth |
|---|---|---|---|
| `GET` | `/api/gis/status` | Active GIS engine (`postgis_supabase` vs fallback), SRID, indexes, RPCs | Public |
| `GET` | `/api/gis/migrations` | Migration pairs, applied status, and last startup apply result | Public |
| `POST` | `/api/gis/migrations/apply` | Safely apply pending `.up.sql` migrations and reload PostgREST schema | Optional / Bearer JWT when `SUPABASE_REQUIRE_AUTH=true` |
| `GET` | `/api/gis/watersheds` | Micro-watershed polygons as RFC 7946 GeoJSON | Public |
| `POST` | `/api/gis/watersheds` | Register/update an `EPSG:4326` watershed polygon | Optional / Bearer JWT when `SUPABASE_REQUIRE_AUTH=true` |
| `GET` | `/api/gis/evidence` | Evidence points GeoJSON FeatureCollection | Public |
| `GET` | `/api/gis/detections` | Georeferenced AI detections GeoJSON | Public |
| `GET` | `/api/gis/bbox` | Bounding-box spatial query across layers | Public |
| `POST` | `/api/gis/intersect` | Polygon intersection & overlap area in hectares | Public |
| `GET` | `/api/gis/transform` | Transform coordinates (`EPSG:4326` ↔ `AUTO_UTM` / target CRS) | Public |
| `GET` | `/api/gis/nearby` | Radius search around `(lat, lng)` | Public |
| `GET` | `/api/gis/point-lookup` | Point-in-watershed lookup for `(lat, lng)` | Public |

### Satellite Imagery & Spectral Indices (`/api/satellite`, `/api/ndvi`, `/api/ndwi`, `/api/change-detection`, `/api/indices`)

| Method | Route | Purpose | Auth |
|---|---|---|---|
| `GET` | `/api/satellite/providers` | List configured providers (`copernicus_cdse`, `esri_wayback`, `sentinel2`) & preset Indian watersheds | Public |
| `GET` | `/api/satellite/geocode` | Geocode location names to coordinates | Public |
| `GET`, `POST` | `/api/satellite/search` | Search available acquisition dates by coordinates/bbox, date range & cloud filter | Public |
| `GET`, `POST` | `/api/satellite/fetch` | Fetch satellite scene image and metadata | Public |
| `GET` | `/api/satellite/compare` | Fetch aligned before-and-after imagery for two dates/periods | Public |
| `GET` | `/api/satellite/change-detection` | Satellite change-detection summary | Public |
| `GET` | `/api/ndvi/analyze`, `/api/ndvi/compare`, `/api/ndvi/raster` | Sentinel-2 NDVI (`B08`/`B04`) stats, comparison & GeoTIFF download | Public |
| `GET` | `/api/ndwi/analyze`, `/api/ndwi/compare`, `/api/ndwi/raster` | McFeeters NDWI (`B03`/`B08`) stats, comparison & GeoTIFF download | Public |
| `GET` | `/api/change-detection/analyze`, `/api/change-detection/raster` | Pixel-wise NDVI/NDWI change analysis & GeoTIFF raster | Public |
| `GET` | `/api/indices/before-after` | Combined before/after NDVI & NDWI statistics | Public |

### YOLOv11 Computer Vision (`/api/yolo`)

| Method | Route | Purpose | Auth |
|---|---|---|---|
| `GET` | `/api/yolo/status` | Inspect loaded weights, dataset classes, device & missing target classes | Public |
| `POST` | `/api/yolo/detect` | Run inference on base64 image or fetched satellite scene | Public |
| `POST` | `/api/yolo/detect-file` | Run inference on raw uploaded JPEG/PNG/GeoTIFF | Public |
| `GET` | `/api/yolo/detections` | List stored AI detection history (with category filter) | Public |
| `DELETE` | `/api/yolo/detections` | Clear detection history | Public |
| `POST` | `/api/yolo/release` | Unload model weights and release CPU/GPU memory | Public |

### Supabase Storage & Analytics (`/api/storage`)

| Method | Route | Purpose | Auth |
|---|---|---|---|
| `GET` | `/api/storage/status` | Verify Postgres, PostGIS, Storage buckets & key isolation | Public |
| `GET` | `/api/storage/buckets` | List configured private buckets | Public |
| `POST` | `/api/storage/buckets/ensure` | Create missing private buckets via `service_role` | Optional / Bearer JWT when `SUPABASE_REQUIRE_AUTH=true` |
| `POST` | `/api/storage/upload` | Upload base64 asset & sync `storage_objects` metadata | Optional / Bearer JWT when `SUPABASE_REQUIRE_AUTH=true` |
| `POST` | `/api/storage/upload-raw` | Upload raw binary asset (up to 50 MB) | Optional / Bearer JWT when `SUPABASE_REQUIRE_AUTH=true` |
| `GET` | `/api/storage/objects` | List synchronized storage metadata records | Public |
| `GET` | `/api/storage/objects/{object_id}/url` | Generate short-lived signed retrieval URL | Optional / Bearer JWT when `SUPABASE_REQUIRE_AUTH=true` |
| `GET` | `/api/storage/objects/{object_id}/download` | Download raw private storage object bytes | Optional / Bearer JWT when `SUPABASE_REQUIRE_AUTH=true` |
| `DELETE` | `/api/storage/objects/{object_id}` | Delete storage object and metadata record | Optional / Bearer JWT when `SUPABASE_REQUIRE_AUTH=true` |
| `GET` | `/api/storage/analytics` | List persisted satellite scenes, spectral & change results | Public |

### Earth Engine (`/api/earthengine`)

| Method | Route | Purpose | Auth |
|---|---|---|---|
| `GET` | `/api/earthengine/status` | Check Earth Engine initialization status | Public |
| `POST` | `/api/earthengine/config` | Configure Earth Engine project ID | Optional / Bearer JWT when `SUPABASE_REQUIRE_AUTH=true` |
| `GET` | `/api/earthengine/ndvi` | Compute Earth Engine NDVI summary for a point | Public |
| `GET` | `/api/earthengine/tiles` | Return Earth Engine tile URL template | Public |

---

## Database and GIS Architecture

- **Spatial Reference System:** All geometries are stored in **WGS 84 (`EPSG:4326`)**. Area and distance calculations cast to `geography` (`ST_Area(geom::geography) / 10000.0`) or project to an automatic local **UTM** CRS rather than computing area in planar degrees.
- **Spatial Indexes:** `GIST` indexes on `public.watersheds(geom)`, `public.evidence_points(geom)`, `public.ai_detections(geom)`, and `public.satellite_scenes(geom)`.
- **Spatial RPC Functions:**
  - `jaldrishti_find_nearby_assets(q_lat, q_lng, radius_meters, max_results)`
  - `jaldrishti_locate_watershed(q_lat, q_lng)`
  - `jaldrishti_watersheds_geojson()`
  - `jaldrishti_evidence_geojson()`
  - `jaldrishti_bbox_query(west, south, east, north)`
  - `jaldrishti_intersect_polygon(query_geojson JSONB)`
  - `jaldrishti_ai_detections_geojson()`

### Database Migrations (`backend/db/migrations/`)

Each `.up.sql` has a paired `.down.sql` and runs inside an isolated `psycopg3` transaction, automatically triggered on FastAPI startup when `DATABASE_URL` is configured (or via `backend/scripts/run_migrations.py` / `POST /api/gis/migrations/apply`):

| Version | Purpose |
|---|---|
| `001_initial_postgis` | Enables `postgis`, creates `schema_migrations`, `watersheds`, `evidence_points`, `GIST` indexes, area/geometry triggers, and seeds 7 watershed basins & 12 evidence points |
| `002_ai_detections_and_spatial_queries` | Creates `ai_detections`, `GIST` index, sync trigger, and `jaldrishti_bbox_query`, `jaldrishti_intersect_polygon(JSONB)`, and `jaldrishti_ai_detections_geojson` RPCs |
| `003_supabase_storage_and_analytics` | Creates `storage_objects`, `satellite_scenes`, `spectral_index_results`, `change_detection_results`, provisions 4 private storage buckets, and enables Row Level Security (RLS) |
| `004_service_role_grants_and_core_rpcs` | Defines the 4 core spatial RPCs (`jaldrishti_find_nearby_assets`, `jaldrishti_locate_watershed`, `jaldrishti_watersheds_geojson`, `jaldrishti_evidence_geojson`), grants least-privilege schema/table/sequence/RPC access to `service_role`, and asserts all 7 RPC signatures via `pg_proc` |

---

## AI and Environmental Analysis

- **NDVI:** Computed from genuine Sentinel-2 `B08` (NIR) and `B04` (Red) reflectance bands with spatial resampling/alignment, nodata masking, zero-denominator protection, and georeferenced GeoTIFF output.
- **NDWI:** Implements the **McFeeters NDWI** formula `(Green - NIR) / (Green + NIR)` using Sentinel-2 `B03` and `B08` (explicitly distinguished from MNDWI which uses SWIR).
- **Change Detection:** Aligns two multi-temporal Sentinel-2 scenes to matching CRS, resolution, and pixel dimensions, computes pixel-wise NDVI/NDWI differences, filters cloud/invalid pixels, and outputs changed vegetation/water area in hectares.
- **YOLOv11 Detection:**
  - Supports PyTorch (`.pt` via Ultralytics) and ONNX (`.onnx` via OpenCV DNN / ONNX Runtime) with CUDA, Apple MPS, and CPU fallback.
  - Maps pixel bounding boxes to WGS84 coordinates when GeoTIFF affine transforms, bounding boxes, or GPS geotags are provided.
  - **Current Status:** Trained weights are **not** bundled in the repository, and `yolo/data.yaml` defines only `0: watershed`. The 5 target environmental classes (`water_bodies`, `garbage_waste`, `encroachment`, `vegetation`, `drainage_systems`) are marked missing until a trained model is supplied via `yolo/weights/best.pt`, `yolo/weights/best.onnx`, or `YOLO_WEIGHTS_PATH`. See [yolo/README.md](yolo/README.md) for training and export instructions.

---

## Deployment

### Frontend on Vercel

- Configured via [vercel.json](vercel.json) (`framework: "vite"`, `buildCommand: "npm run build"`, `outputDirectory: "dist"`, SPA rewrite `/(.*) -> /index.html`, and security headers).
- Production backend URL is configured in [.env.production](.env.production) (`VITE_API_BASE_URL=https://jaldrishti-62s0.onrender.com`).
- Optional public Supabase variables (`VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY`) can be set in Vercel Project Settings.

### Backend on Render

- Configured via [render.yaml](render.yaml) (`runtime: docker`, `dockerfilePath: ./backend/Dockerfile`, `healthCheckPath: /api/health`, single Uvicorn worker with `PORT=8000`, memory/thread caps for GDAL/OpenBLAS, and `MAX_CONCURRENT_INFERENCE=2`).
- Configure `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_ANON_KEY`, and optionally `CDSE_CLIENT_ID` / `CDSE_CLIENT_SECRET` directly in the Render Dashboard Environment tab (`sync: false` in `render.yaml`).
- `ALLOWED_ORIGINS` in `render.yaml` includes the active Vercel and custom domains alongside `*.vercel.app` regex matching in `backend/app/main.py`.

### Supabase Setup

1. Create a Supabase project and enable the **PostGIS** extension.
2. Copy `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, and `SUPABASE_ANON_KEY` into Render's environment variables.
3. On startup, FastAPI automatically applies migrations `001`–`004` and runs `NOTIFY pgrst, 'reload schema';`.

---

## Testing

### Backend (`pytest`)

```bash
backend/.venv/bin/pytest backend/tests -v
```

Covers (`64` tests across `9` test modules):
- Satellite provider abstraction, retries, rate-limit handling & comparison (`test_satellite_providers.py`)
- NDVI, NDWI & change-detection spectral math and raster alignment (`test_ndvi_pipeline.py`, `test_ndwi_pipeline.py`, `test_change_detection_pipeline.py`)
- GIS spatial queries, UTM geodesic area, coordinate transforms & migrations (`test_gis_postgis.py`, `test_db_migrations.py`)
- Supabase storage upload/signed URL/rollback cleanup & auth guards (`test_supabase_integration.py`)
- YOLOv11 preprocessing, NMS decoding, georeferencing & missing-weights honesty (`test_yolo_pipeline.py`)
- End-to-end API route & schema integration audit (`test_api_integration_audit.py`)

### Frontend (`vitest` + Production Build)

```bash
npm test
npm run build
```

Covers (`16` tests across `3` test files):
- Coordinate validation, location-based fetching, before/after comparison slider, and NDVI/NDWI/Change legends (`SatelliteComparePanel.test.jsx`)
- YOLOv11 empty/missing-weights state, category filtering, and HTTP 503 error handling (`YoloDetectionPanel.test.jsx`)
- App-level API integration (`AppApiIntegration.test.jsx`)

---

## Security

- **Secret Isolation:** `SUPABASE_SERVICE_ROLE_KEY` and `DATABASE_URL` are strictly backend-only; frontend code only uses `VITE_API_BASE_URL` and optional public `VITE_SUPABASE_ANON_KEY`.
- **Optional JWT Enforcement:** Protected write, migration, and private storage endpoints validate `Authorization: Bearer <jwt>` via Supabase Auth (`verify_bearer_token`), and enforce authentication when `SUPABASE_REQUIRE_AUTH=true`.
- **Row Level Security (RLS):** Enabled across `watersheds`, `evidence_points`, `ai_detections`, `storage_objects`, `satellite_scenes`, `spectral_index_results`, `change_detection_results`, and `storage.objects`.
- **Least-Privilege Grants:** Migration `004` grants schema/table/sequence/RPC privileges only to `service_role`, without expanding `anon` or `authenticated` privileges.
- **CORS & Security Headers:** Strict CORS origin allowlist + `*.vercel.app` regex in FastAPI; `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`/`SAMEORIGIN`, and `Referrer-Policy` headers in middleware and `vercel.json`.
- **Upload & Body Limits:** `SecurityAndBodyLimitMiddleware` enforces `25 MB` max default JSON/request body and `50 MB` max raw upload body (`MAX_IMAGE_BYTES = 20 MB` in YOLO inference).

---

## Limitations

- **YOLOv11 Model Weights Absent:** Trained `.pt`/`.onnx` weights for the 5 environmental classes are not included in the repository; inference endpoints return HTTP `503` until weights are provided.
- **CDSE High-Res Process API Optional:** Without `CDSE_CLIENT_ID` and `CDSE_CLIENT_SECRET`, `copernicus_cdse` falls back to unauthenticated CDSE STAC + Quicklook (~320m) imagery while `sentinel2` uses Element84 Earth Search STAC (10m/20m/60m).
- **Render Free Tier Ephemeral Filesystem & Cold Starts:** Uploaded files should use Supabase Storage rather than local container disk, and free-tier Render instances spin down after inactivity.
- **Custom Domain DNS:** `www.jaldrishti.space` is configured in Vercel, while the active verified frontend URL is `https://jal-drishti-brown.vercel.app` until custom domain DNS records are pointed.

---

## Roadmap

- **Completed:**
  - Multi-provider satellite search & before-and-after comparison slider
  - Sentinel-2 NDVI, McFeeters NDWI, and hectare-level change detection with GeoTIFF export
  - PostGIS spatial engine, non-destructive migrations `001`–`004`, and `service_role` grants
  - Supabase Storage private buckets, signed URLs, and metadata synchronization
  - Render Docker blueprint and Vercel SPA deployment configuration
- **In Progress:**
  - Final live production verification of migration `004` (`postgisLive: true` and `databaseConnected: true`) on Render
  - Custom domain DNS setup for `jaldrishti.space`
- **Planned:**
  - Train and bundle multi-class YOLOv11 weights (`water_bodies`, `garbage_waste`, `encroachment`, `vegetation`, `drainage_systems`)
  - Extended browser end-to-end tests against live deployed environments

---

## Contributors

- **Saksham Kumar Jaiswal** ([@sxm-fr](https://github.com/sxm-fr)) — Project Lead & Developer

---

## Acknowledgements

- **Smart India Hackathon (SIH)** for the watershed monitoring problem context
- **Open-Source Geospatial & Web Ecosystem:** FastAPI, React, Vite, Leaflet, PostgreSQL/PostGIS, Rasterio, OpenCV, and Supabase
- **Satellite Data Providers:** Copernicus Data Space Ecosystem (ESA Sentinel-2), Element84 Earth Search STAC, and Esri World Imagery Wayback
