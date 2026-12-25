# Architecture

## Overview

The Fuel Route Optimizer is organized into three main layers:

1. **Data & ETL (`apps/fuel`)**:
   - `FuelStation`, `FuelPriceObservation`, and `FuelDatasetImport` separate station identity from undated price observations.
   - `import_fuel_prices` idempotently imports and deduplicates rows from `fuel-prices-for-be-assessment.xlsx`.
   - `geocode_fuel_stations` resolves coordinates offline in resumable batches.

2. **External Integrations (`integrations`)**:
   - `integrations/geocoding`: `GeocodingProvider` interface and `PhotonGeocoder` (`https://api.heigit.org/photon/v1/api`).
   - `integrations/routing`: `RoutingProvider` interface and `HeiGITDirectionsClient` (`https://api.heigit.org/openrouteservice/v2/directions/driving-car/geojson`).

3. **Route Planning & Optimization (`apps/route_plans`)**:
   - `orchestration.py`: Coordinates endpoint resolution, route caching, corridor station lookup, price normalization, refueling optimization, and cost calculation.
   - `station_finder.py`: Projects WGS84 coordinates to a local Azimuthal Equidistant CRS (`pyproj` + `shapely`) to measure perpendicular corridor distance and cumulative route miles.
   - `fuel_optimizer.py`: Greedy refueling optimizer along a fixed route.
   - `cost_calculator.py`: `Decimal`-based cost aggregation and rounding.
   - `cache_service.py`: PostgreSQL-backed `GeocodeCache`, `RouteGeometryCache`, `RoutePlanCache`, and `IdempotencyRecord`.
