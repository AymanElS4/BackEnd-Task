from datetime import timedelta
from hashlib import sha256
import json

from django.conf import settings
from django.utils import timezone

from apps.route_plans.models import (
    GeocodeCache,
    RouteGeometryCache,
    RoutePlanCache,
)


def _sha256_json(payload: dict) -> str:
    serialized = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return sha256(serialized.encode("utf-8")).hexdigest()


def build_geocode_key(query: str, country_code: str = "") -> str:
    return _sha256_json({"q": query.strip().lower(), "country": country_code.upper()})


def build_route_geometry_key(
    origin: dict[str, float],
    destination: dict[str, float],
    provider: str,
    profile: str = "driving-car",
) -> str:
    return _sha256_json(
        {
            "origin": [round(origin["longitude"], 6), round(origin["latitude"], 6)],
            "destination": [
                round(destination["longitude"], 6),
                round(destination["latitude"], 6),
            ],
            "provider": provider,
            "profile": profile,
        }
    )


def build_route_plan_key(
    geometry_key: str,
    mpg: float,
    max_range_miles: float,
    corridor_miles: float,
    dataset_version: str,
    pricing_policy_version: str,
    algorithm_version: str,
    initial_tank_policy_version: str,
) -> str:
    return _sha256_json(
        {
            "geometry_key": geometry_key,
            "mpg": mpg,
            "max_range_miles": max_range_miles,
            "corridor_miles": corridor_miles,
            "dataset_version": dataset_version,
            "pricing_policy_version": pricing_policy_version,
            "algorithm_version": algorithm_version,
            "initial_tank_policy_version": initial_tank_policy_version,
            "us_currency": settings.US_PRICE_CURRENCY,
            "us_unit": settings.US_PRICE_VOLUME_UNIT,
            "ca_currency": settings.CA_PRICE_CURRENCY,
            "ca_unit": settings.CA_PRICE_VOLUME_UNIT,
            "cad_per_usd": settings.CAD_PER_USD,
        }
    )


def build_request_body_hash(data: dict) -> str:
    return _sha256_json(data)


def get_cached_geocode(cache_key: str) -> GeocodeCache | None:
    return GeocodeCache.objects.filter(
        cache_key=cache_key, expires_at__gt=timezone.now()
    ).first()


def save_cached_geocode(
    cache_key: str,
    query: str,
    country_code: str,
    latitude: float,
    longitude: float,
    response_data: dict,
    ttl_hours: int = 168,
) -> GeocodeCache:
    expires_at = timezone.now() + timedelta(hours=ttl_hours)
    obj, _ = GeocodeCache.objects.update_or_create(
        cache_key=cache_key,
        defaults={
            "query": query,
            "country_code": country_code,
            "latitude": latitude,
            "longitude": longitude,
            "response_data": response_data,
            "expires_at": expires_at,
        },
    )
    return obj


def get_cached_geometry(cache_key: str) -> RouteGeometryCache | None:
    return RouteGeometryCache.objects.filter(
        cache_key=cache_key, expires_at__gt=timezone.now()
    ).first()


def save_cached_geometry(
    cache_key: str,
    provider: str,
    response_data: dict,
    ttl_hours: int | None = None,
) -> RouteGeometryCache:
    ttl = ttl_hours if ttl_hours is not None else settings.ROUTE_CACHE_TTL_HOURS
    expires_at = timezone.now() + timedelta(hours=ttl)
    obj, _ = RouteGeometryCache.objects.update_or_create(
        cache_key=cache_key,
        defaults={
            "provider": provider,
            "response_data": response_data,
            "expires_at": expires_at,
        },
    )
    return obj


def get_cached_plan(cache_key: str) -> RoutePlanCache | None:
    return RoutePlanCache.objects.filter(
        cache_key=cache_key, expires_at__gt=timezone.now()
    ).first()


def save_cached_plan(
    cache_key: str,
    response_data: dict,
    dataset_version: str,
    pricing_policy_version: str,
    ttl_hours: int | None = None,
) -> RoutePlanCache:
    ttl = ttl_hours if ttl_hours is not None else settings.PLAN_CACHE_TTL_HOURS
    expires_at = timezone.now() + timedelta(hours=ttl)
    obj, _ = RoutePlanCache.objects.update_or_create(
        cache_key=cache_key,
        defaults={
            "response_data": response_data,
            "dataset_version": dataset_version,
            "pricing_policy_version": pricing_policy_version,
            "expires_at": expires_at,
        },
    )
    return obj
