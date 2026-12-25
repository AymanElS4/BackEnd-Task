import time
from decimal import Decimal

from django.conf import settings

from apps.fuel.models import FuelDatasetImport, FuelStation
from apps.fuel.price_resolver import resolve_station_price
from integrations.geocoding.base import (
    GeocodingError,
    GeocodingProvider,
    GeocodingRateLimitError,
    GeocodingTimeoutError,
    GeocodingUnavailableError,
)
from integrations.geocoding.photon_client import PhotonGeocoder
from integrations.routing.base import (
    RoutingError,
    RoutingProvider,
    RoutingRateLimitError,
    RoutingTimeoutError,
    RoutingUnavailableError,
)
from integrations.routing.heigit_client import HeiGITDirectionsClient

from .cache_service import (
    build_geocode_key,
    build_route_geometry_key,
    build_route_plan_key,
    get_cached_geocode,
    get_cached_geometry,
    get_cached_plan,
    save_cached_geocode,
    save_cached_geometry,
    save_cached_plan,
)
from .cost_calculator import calculate_fuel_summary, round_gallons, round_money
from .fuel_optimizer import CandidateStation, optimize_refueling
from .price_normalizer import normalize_country_price
from .station_finder import find_nearest_station_to_point, stations_near_route

METERS_PER_MILE = 1609.344


class RoutePlanDomainError(Exception):
    """Base error for route plan orchestration."""


class EndpointNotInUSException(RoutePlanDomainError):
    """Raised when origin or destination is outside the United States."""


class EndpointGeocodingError(RoutePlanDomainError):
    """Raised when an endpoint address cannot be uniquely geocoded."""


class ProviderTimeoutError(RoutePlanDomainError):
    """Raised when an upstream provider times out."""


class ProviderUnavailableError(RoutePlanDomainError):
    """Raised when an upstream provider is unavailable or rate-limited."""


class ProviderBadResponseError(RoutePlanDomainError):
    """Raised when an upstream provider returns an invalid response."""


def _get_dataset_version() -> str:
    latest = FuelDatasetImport.objects.order_by("-imported_at").first()
    if latest is None:
        return "none"
    return f"sha256:{latest.file_hash}"


def _resolve_endpoint(
    location: dict,
    role: str,
    geocoder: GeocodingProvider,
    metrics: dict,
) -> dict[str, float]:
    if "latitude" in location and "longitude" in location:
        return {
            "latitude": float(location["latitude"]),
            "longitude": float(location["longitude"]),
        }

    query = location["address"].strip()
    cache_key = build_geocode_key(query)
    cached = get_cached_geocode(cache_key)
    if cached is not None:
        if cached.country_code and cached.country_code != "US":
            raise EndpointNotInUSException(
                f"{role.capitalize()} must be located in the United States "
                f"(resolved country: {cached.country_code})."
            )
        return {"latitude": cached.latitude, "longitude": cached.longitude}

    metrics["geocoding_api_calls"] += 1
    try:
        candidates = geocoder.search(query=query, limit=5)
    except GeocodingTimeoutError as exc:
        raise ProviderTimeoutError(str(exc)) from exc
    except (GeocodingRateLimitError, GeocodingUnavailableError) as exc:
        raise ProviderUnavailableError(str(exc)) from exc
    except GeocodingError as exc:
        raise ProviderBadResponseError(str(exc)) from exc

    if not candidates:
        raise EndpointGeocodingError(
            f"Could not geocode {role} address: '{query}'."
        )

    best = candidates[0]
    if best.country_code != "US":
        raise EndpointNotInUSException(
            f"{role.capitalize()} must be located in the United States "
            f"(resolved country: {best.country_code or 'unknown'})."
        )

    save_cached_geocode(
        cache_key=cache_key,
        query=query,
        country_code=best.country_code,
        latitude=best.latitude,
        longitude=best.longitude,
        response_data=best.raw,
    )
    return {"latitude": best.latitude, "longitude": best.longitude}


def _resolve_station_normalized_price(station: FuelStation):
    prices = [obs.retail_price for obs in station.price_observations.all()]
    if not prices:
        return None, None, "Station has no price observations."
    resolved = resolve_station_price(prices)
    normalized = normalize_country_price(resolved.price, station.country_code)
    if not normalized.price_comparable or normalized.usd_per_gallon is None:
        return None, resolved, normalized.warning
    return normalized.usd_per_gallon, resolved, None


def build_route_plan(
    request_data: dict,
    geocoder: GeocodingProvider | None = None,
    routing_client: RoutingProvider | None = None,
) -> dict:
    """Orchestrate endpoint resolution, routing, station matching, and optimization."""
    started = time.perf_counter()
    metrics = {
        "routing_api_calls": 0,
        "geocoding_api_calls": 0,
        "stations_loaded": 0,
        "stations_inside_corridor": 0,
        "optimization_time_ms": 0.0,
    }

    geocoder = geocoder or PhotonGeocoder(
        api_key=settings.HEIGIT_API_KEY,
        base_url=settings.HEIGIT_PHOTON_BASE_URL,
    )
    routing_client = routing_client or HeiGITDirectionsClient(
        api_key=settings.HEIGIT_API_KEY,
        base_url=settings.HEIGIT_ROUTING_BASE_URL,
    )

    origin = _resolve_endpoint(request_data["origin"], "origin", geocoder, metrics)
    destination = _resolve_endpoint(
        request_data["destination"], "destination", geocoder, metrics
    )

    mpg = float(settings.DEFAULT_VEHICLE_MPG)
    max_range_miles = float(settings.DEFAULT_VEHICLE_MAX_RANGE_MILES)
    corridor_miles = float(
        request_data.get("corridor_miles", settings.ROUTE_CORRIDOR_MILES)
    )

    provider_name = getattr(routing_client, "PROVIDER_NAME", "heigit-ors-v2")
    geometry_key = build_route_geometry_key(origin, destination, provider=provider_name)
    cached_geom = get_cached_geometry(geometry_key)

    if cached_geom is not None:
        route_payload = cached_geom.response_data
    else:
        metrics["routing_api_calls"] += 1
        try:
            route_result = routing_client.get_driving_route(origin, destination)
        except RoutingTimeoutError as exc:
            raise ProviderTimeoutError(str(exc)) from exc
        except (RoutingRateLimitError, RoutingUnavailableError) as exc:
            raise ProviderUnavailableError(str(exc)) from exc
        except RoutingError as exc:
            raise ProviderBadResponseError(str(exc)) from exc

        route_payload = {
            "coordinates": route_result.coordinates,
            "distance_meters": route_result.distance_meters,
            "duration_seconds": route_result.duration_seconds,
            "provider": route_result.provider,
        }
        save_cached_geometry(geometry_key, route_result.provider, route_payload)

    dataset_version = _get_dataset_version()
    plan_key = build_route_plan_key(
        geometry_key=geometry_key,
        mpg=mpg,
        max_range_miles=max_range_miles,
        corridor_miles=corridor_miles,
        dataset_version=dataset_version,
        pricing_policy_version=settings.PRICING_POLICY_VERSION,
        algorithm_version=settings.ALGORITHM_VERSION,
        initial_tank_policy_version=settings.INITIAL_TANK_POLICY_VERSION,
    )

    cached_plan = get_cached_plan(plan_key)
    if cached_plan is not None:
        response = dict(cached_plan.response_data)
        elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
        response["meta"] = {
            **response.get("meta", {}),
            "plan_id": cached_plan.id,
            "cache_hit": True,
            "routing_api_calls": metrics["routing_api_calls"],
            "geocoding_api_calls": metrics["geocoding_api_calls"],
            "total_processing_time_ms": elapsed_ms,
        }
        return response

    route_coordinates = route_payload["coordinates"]
    distance_miles = route_payload["distance_meters"] / METERS_PER_MILE
    duration_seconds = route_payload.get("duration_seconds")
    duration_minutes = (
        round(duration_seconds / 60.0, 1) if duration_seconds is not None else None
    )

    stations_qs = (
        FuelStation.objects.filter(
            geocode_status=FuelStation.GeocodeStatus.SUCCESS,
            latitude__isnull=False,
            longitude__isnull=False,
        )
        .prefetch_related("price_observations")
        .all()
    )
    stations = list(stations_qs)
    metrics["stations_loaded"] = len(stations)

    corridor_matches = stations_near_route(
        route_coordinates=route_coordinates,
        stations=stations,
        corridor_miles=corridor_miles,
    )
    metrics["stations_inside_corridor"] = len(corridor_matches)

    warnings: list[str] = []
    seen_warnings: set[str] = set()

    def add_warning(msg: str | None):
        if msg and msg not in seen_warnings:
            seen_warnings.add(msg)
            warnings.append(msg)

    candidates: list[CandidateStation] = []
    for match in corridor_matches:
        station = match["station"]
        usd_price, resolved, warn = _resolve_station_normalized_price(station)
        if usd_price is None or resolved is None:
            add_warning(warn)
            continue
        candidates.append(
            CandidateStation(
                station_id=station.id,
                name=station.name,
                country_code=station.country_code,
                route_mile=match["route_mile"],
                price_usd_per_gallon=usd_price,
                price_quality=resolved.price_quality,
            )
        )

    initial_match = find_nearest_station_to_point(
        latitude=origin["latitude"],
        longitude=origin["longitude"],
        stations=stations,
        radius_miles=corridor_miles,
    )
    initial_fill_data = None
    initial_fill_price: Decimal | None = None
    initial_station_id: int | None = None

    if initial_match is not None:
        init_station = initial_match["station"]
        init_price, _, init_warn = _resolve_station_normalized_price(init_station)
        if init_price is not None:
            tank_capacity = Decimal(str(max_range_miles)) / Decimal(str(mpg))
            initial_fill_price = init_price
            initial_station_id = init_station.id
            initial_fill_data = {
                "station_id": init_station.id,
                "name": init_station.name,
                "country_code": init_station.country_code,
                "gallons": round_gallons(tank_capacity),
                "price_usd_per_gallon": float(
                    init_price.quantize(Decimal("0.0001"))
                ),
                "estimated_cost_usd": round_money(tank_capacity * init_price),
            }
        else:
            add_warning(
                f"Initial fill price unavailable near origin ({init_warn}); "
                "total cost excludes initial tank fill."
            )
    else:
        add_warning(
            "No geocoded fuel station found near origin for initial tank pricing; "
            "total cost excludes initial tank fill."
        )

    opt_started = time.perf_counter()
    optimization = optimize_refueling(
        stations=candidates,
        destination_miles=distance_miles,
        starting_station_id=initial_station_id,
        starting_price=initial_fill_price,
        mpg=mpg,
        max_range_miles=max_range_miles,
        starting_fuel_miles=max_range_miles,
    )
    metrics["optimization_time_ms"] = round(
        (time.perf_counter() - opt_started) * 1000, 2
    )

    fuel_summary = calculate_fuel_summary(
        distance_miles=distance_miles,
        mpg=mpg,
        max_range_miles=max_range_miles,
        remaining_range_miles=optimization["remaining_range_miles"],
        stops=optimization["stops"],
        initial_fill_price=initial_fill_price,
    )

    serialized_stops = [
        {
            "station_id": stop["station_id"],
            "name": stop["name"],
            "country_code": stop["country_code"],
            "route_mile": stop["route_mile"],
            "price_usd_per_gallon": float(
                stop["price_usd_per_gallon"].quantize(Decimal("0.0001"))
            ),
            "gallons_to_buy": round_gallons(stop["gallons_to_buy"]),
            "estimated_cost_usd": round_money(stop["estimated_cost_usd"]),
            "decision_reason": stop["decision_reason"],
            "price_quality": stop["price_quality"],
        }
        for stop in optimization["stops"]
    ]

    total_ms = round((time.perf_counter() - started) * 1000, 2)
    response_data = {
        "route": {
            "distance_miles": round(distance_miles, 2),
            "duration_minutes": duration_minutes,
            "geometry": {
                "type": "LineString",
                "coordinates": route_coordinates,
            },
        },
        "vehicle": {
            "mpg": mpg,
            "max_range_miles": max_range_miles,
            "tank_capacity_gallons": round(max_range_miles / mpg, 2),
        },
        "initial_fill": initial_fill_data,
        "fuel_stops": serialized_stops,
        "fuel_summary": fuel_summary,
        "meta": {
            "cache_hit": False,
            "routing_api_calls": metrics["routing_api_calls"],
            "geocoding_api_calls": metrics["geocoding_api_calls"],
            "stations_loaded": metrics["stations_loaded"],
            "stations_inside_corridor": metrics["stations_inside_corridor"],
            "optimization_time_ms": metrics["optimization_time_ms"],
            "total_processing_time_ms": total_ms,
            "dataset_version": dataset_version,
            "assumptions": [
                "Vehicle starts with a full tank (500-mile range at 10 MPG).",
                "Station proximity is measured geometrically, not by road detour.",
                "Excel prices have no observation date; multiple prices use the median.",
            ],
            "warnings": warnings,
        },
    }

    saved_plan = save_cached_plan(
        cache_key=plan_key,
        response_data=response_data,
        dataset_version=dataset_version,
        pricing_policy_version=settings.PRICING_POLICY_VERSION,
    )
    response_data["meta"]["plan_id"] = saved_plan.id
    return response_data
