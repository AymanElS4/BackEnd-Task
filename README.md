# Fuel Route Optimizer API

Django + Django REST Framework backend that computes optimal refueling stops along a US driving route using HeiGIT OpenRouteService, Photon geocoding, Shapely/PyProj spatial filtering, and a PostgreSQL-backed cache.

## Quick Start

### 1. Environment

```powershell
.venv\Scripts\Activate.ps1
copy .env.example .env
# Edit .env with your HEIGIT_API_KEY and database settings
```

### 2. Database

Start PostgreSQL with Docker Compose (or use `DB_ENGINE=sqlite3` in `.env` for local testing):

```powershell
docker compose up -d
python manage.py migrate
```

### 3. Import & Geocode Fuel Stations

Place `fuel-prices-for-be-assessment.xlsx` in `data/` and run:

```powershell
python manage.py import_fuel_prices
python manage.py geocode_fuel_stations --country US --limit 100
```

### 4. Run the API

```powershell
python manage.py runserver
```

### 5. Run Tests

```powershell
pytest
```

## Endpoints

- `POST /api/v1/route-plans/` — Compute or return cached fuel route plan (supports `Idempotency-Key` header).
- `GET /api/v1/route-plans/{id}/` — Retrieve a persisted route plan by ID.
- `GET /api/v1/health/` — Application and database health check.

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [Optimization Algorithm](docs/ALGORITHM.md)
- [Assumptions & Limitations](docs/ASSUMPTIONS.md)
- [Performance & Caching](docs/PERFORMANCE.md)
