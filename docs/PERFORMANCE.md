# Performance & Caching

## Observed Metrics in API Responses

Every `POST /api/v1/route-plans/` response includes real measured metrics under `meta`:

- `cache_hit`
- `routing_api_calls`
- `geocoding_api_calls`
- `stations_loaded`
- `stations_inside_corridor`
- `optimization_time_ms`
- `total_processing_time_ms`

## Caching Layers

1. **GeocodeCache:** Caches endpoint address lookups (`ttl=168h`).
2. **RouteGeometryCache:** Caches routing provider GeoJSON geometry and distance (`ttl=168h`).
3. **RoutePlanCache:** Caches the full plan keyed by geometry key, vehicle params, corridor width, dataset `file_hash`, pricing policy, and algorithm version (`ttl=24h`).
4. **IdempotencyRecord:** Handles `Idempotency-Key` retries (`200` on identical body, `409 Conflict` on different body).
