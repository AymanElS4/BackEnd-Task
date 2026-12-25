from typing import Iterable

from pyproj import CRS, Transformer
from shapely.geometry import LineString, Point
from shapely.ops import transform

METERS_PER_MILE = 1609.344


def _build_local_projector(center_lon: float, center_lat: float):
    local_crs = CRS.from_proj4(
        f"+proj=aeqd +lat_0={center_lat} +lon_0={center_lon} "
        "+datum=WGS84 +units=m +no_defs"
    )
    transformer = Transformer.from_crs("EPSG:4326", local_crs, always_xy=True)
    return transformer.transform


def stations_near_route(
    route_coordinates: list[list[float]],
    stations: Iterable,
    corridor_miles: float = 5.0,
) -> list[dict]:
    """Find geocoded stations within corridor_miles of a GeoJSON LineString."""
    if len(route_coordinates) < 2:
        raise ValueError("Route geometry must contain at least two coordinates")

    route_wgs84 = LineString(route_coordinates)
    center = route_wgs84.centroid
    project = _build_local_projector(center.x, center.y)

    route_metric = transform(project, route_wgs84)
    corridor_m = corridor_miles * METERS_PER_MILE

    matches: list[dict] = []
    for station in stations:
        if station.latitude is None or station.longitude is None:
            continue
        if station.geocode_status != "SUCCESS":
            continue

        point = transform(project, Point(station.longitude, station.latitude))
        offset_m = route_metric.distance(point)
        if offset_m > corridor_m:
            continue

        route_position_m = route_metric.project(point)
        matches.append(
            {
                "station": station,
                "route_mile": route_position_m / METERS_PER_MILE,
                "offset_miles": offset_m / METERS_PER_MILE,
            }
        )

    return sorted(matches, key=lambda item: item["route_mile"])


def find_nearest_station_to_point(
    latitude: float,
    longitude: float,
    stations: Iterable,
    radius_miles: float = 5.0,
) -> dict | None:
    """Find the closest geocoded station within radius_miles of a point."""
    project = _build_local_projector(longitude, latitude)
    origin_metric = transform(project, Point(longitude, latitude))
    radius_m = radius_miles * METERS_PER_MILE

    best: dict | None = None
    for station in stations:
        if station.latitude is None or station.longitude is None:
            continue
        if station.geocode_status != "SUCCESS":
            continue

        point = transform(project, Point(station.longitude, station.latitude))
        distance_m = origin_metric.distance(point)
        if distance_m <= radius_m:
            if best is None or distance_m < best["distance_m"]:
                best = {
                    "station": station,
                    "distance_m": distance_m,
                    "distance_miles": distance_m / METERS_PER_MILE,
                }

    return best
