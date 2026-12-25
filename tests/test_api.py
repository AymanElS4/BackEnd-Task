from decimal import Decimal
from unittest.mock import patch

import pytest
from rest_framework.test import APIClient

from apps.fuel.models import FuelPriceObservation, FuelStation
from integrations.geocoding.base import GeocodingCandidate
from integrations.routing.base import RouteResult, RoutingError, RoutingTimeoutError


def _seed_us_stations():
    s1 = FuelStation.objects.create(
        opis_id=1,
        name="Origin Stop",
        address="Exit 1",
        city="Seattle",
        region_code="WA",
        country_code="US",
        rack_id=10,
        latitude=47.6062,
        longitude=-122.3321,
        geocode_status=FuelStation.GeocodeStatus.SUCCESS,
    )
    FuelPriceObservation.objects.create(
        station=s1, retail_price=Decimal("3.50"), source_row=2, source_record_hash="h1"
    )
    s2 = FuelStation.objects.create(
        opis_id=2,
        name="Midway Stop",
        address="Exit 200",
        city="Spokane",
        region_code="WA",
        country_code="US",
        rack_id=11,
        latitude=47.6588,
        longitude=-117.4260,
        geocode_status=FuelStation.GeocodeStatus.SUCCESS,
    )
    FuelPriceObservation.objects.create(
        station=s2, retail_price=Decimal("3.10"), source_row=3, source_record_hash="h2"
    )


@pytest.mark.django_db
def test_health_endpoint():
    client = APIClient()
    resp = client.get("/api/v1/health/")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


@pytest.mark.django_db
def test_rejects_canadian_origin():
    client = APIClient()
    canadian_candidate = [
        GeocodingCandidate(
            latitude=49.2827,
            longitude=-123.1207,
            country_code="CA",
            confidence=0.95,
            label="Vancouver, BC, CA",
            raw={},
        )
    ]
    with patch(
        "apps.route_plans.services.orchestration.PhotonGeocoder.search",
        return_value=canadian_candidate,
    ):
        resp = client.post(
            "/api/v1/route-plans/",
            {
                "origin": {"address": "Vancouver, BC, Canada"},
                "destination": {"latitude": 47.6062, "longitude": -122.3321},
            },
            format="json",
        )
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "ENDPOINT_OUTSIDE_US"


@pytest.mark.django_db
def test_route_plan_success_and_lon_lat_order():
    _seed_us_stations()
    client = APIClient()
    fake_route = RouteResult(
        coordinates=[[-122.3321, 47.6062], [-117.4260, 47.6588], [-114.0, 46.8]],
        distance_meters=450 * 1609.344,
        duration_seconds=25000.0,
        provider="heigit-ors-v2",
        raw_geojson={},
    )

    with patch(
        "apps.route_plans.services.orchestration.HeiGITDirectionsClient.get_driving_route",
        return_value=fake_route,
    ) as mock_route:
        resp = client.post(
            "/api/v1/route-plans/",
            {
                "origin": {"latitude": 47.6062, "longitude": -122.3321},
                "destination": {"latitude": 46.8, "longitude": -114.0},
            },
            format="json",
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["route"]["distance_miles"] == 450.0
    assert data["initial_fill"]["station_id"] is not None
    assert data["meta"]["routing_api_calls"] == 1
    mock_route.assert_called_once()

    plan_id = data["meta"]["plan_id"]
    detail_resp = client.get(f"/api/v1/route-plans/{plan_id}/")
    assert detail_resp.status_code == 200


@pytest.mark.django_db
def test_provider_timeout_returns_504():
    client = APIClient()
    with patch(
        "apps.route_plans.services.orchestration.HeiGITDirectionsClient.get_driving_route",
        side_effect=RoutingTimeoutError("timed out"),
    ):
        resp = client.post(
            "/api/v1/route-plans/",
            {
                "origin": {"latitude": 47.6062, "longitude": -122.3321},
                "destination": {"latitude": 46.8, "longitude": -114.0},
            },
            format="json",
        )
    assert resp.status_code == 504


@pytest.mark.django_db
def test_provider_bad_response_returns_502():
    client = APIClient()
    with patch(
        "apps.route_plans.services.orchestration.HeiGITDirectionsClient.get_driving_route",
        side_effect=RoutingError("empty features"),
    ):
        resp = client.post(
            "/api/v1/route-plans/",
            {
                "origin": {"latitude": 47.6062, "longitude": -122.3321},
                "destination": {"latitude": 46.8, "longitude": -114.0},
            },
            format="json",
        )
    assert resp.status_code == 502
