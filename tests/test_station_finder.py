from types import SimpleNamespace

from apps.route_plans.services.station_finder import stations_near_route


def _station(sid, lat, lon, status="SUCCESS", country="US"):
    return SimpleNamespace(
        id=sid,
        latitude=lat,
        longitude=lon,
        geocode_status=status,
        country_code=country,
    )


def test_stations_near_route_filters_and_orders():
    # Straight east-west line around lat 42.3 from lon -84.0 to -82.0 (Detroit/Windsor area)
    route_coords = [[-84.0, 42.3], [-83.0, 42.3], [-82.0, 42.3]]
    stations = [
        _station(1, 42.31, -82.5, status="SUCCESS", country="CA"),  # near east end (~1 mile off)
        _station(2, 42.305, -83.5, status="SUCCESS", country="US"),  # near west end
        _station(3, 43.0, -83.0, status="SUCCESS", country="US"),  # ~48 miles north -> excluded
        _station(4, None, None, status="PENDING", country="US"),  # no coords -> excluded
        _station(5, 42.30, -83.2, status="AMBIGUOUS", country="US"),  # ambiguous -> excluded
    ]

    matches = stations_near_route(route_coords, stations, corridor_miles=5.0)
    assert [m["station"].id for m in matches] == [2, 1]
    assert matches[0]["route_mile"] < matches[1]["route_mile"]
    assert matches[0]["offset_miles"] <= 5.0
    assert matches[1]["offset_miles"] <= 5.0
