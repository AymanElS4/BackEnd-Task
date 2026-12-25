from decimal import Decimal
from unittest.mock import patch

import pytest
from rest_framework.test import APIClient

from apps.fuel.models import FuelDatasetImport, FuelPriceObservation, FuelStation
from integrations.routing.base import RouteResult


def _seed_station():
    s = FuelStation.objects.create(
        opis_id=10,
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
        station=s, retail_price=Decimal("3.40"), source_row=2, source_record_hash="h10"
    )


@pytest.mark.django_db
def test_plan_cache_hit_and_dataset_version_invalidation():
    _seed_station()
    client = APIClient()
    payload = {
        "origin": {"latitude": 47.6062, "longitude": -122.3321},
        "destination": {"latitude": 46.8, "longitude": -114.0},
    }
    fake_route = RouteResult(
        coordinates=[[-122.3321, 47.6062], [-114.0, 46.8]],
        distance_meters=300 * 1609.344,
        duration_seconds=18000.0,
        provider="heigit-ors-v2",
        raw_geojson={},
    )

    with patch(
        "apps.route_plans.services.orchestration.HeiGITDirectionsClient.get_driving_route",
        return_value=fake_route,
    ) as mock_route:
        first = client.post("/api/v1/route-plans/", payload, format="json")
        second = client.post("/api/v1/route-plans/", payload, format="json")

        assert first.status_code == 200
        assert first.json()["meta"]["cache_hit"] is False
        assert first.json()["meta"]["routing_api_calls"] == 1

        assert second.status_code == 200
        assert second.json()["meta"]["cache_hit"] is True
        assert second.json()["meta"]["routing_api_calls"] == 0
        assert mock_route.call_count == 1

        # New dataset import invalidates plan cache but reuses geometry cache
        FuelDatasetImport.objects.create(file_hash="new-hash-123", source_path="data/fuel.xlsx")
        third = client.post("/api/v1/route-plans/", payload, format="json")
        assert third.status_code == 200
        assert third.json()["meta"]["cache_hit"] is False
        assert third.json()["meta"]["routing_api_calls"] == 0
        assert mock_route.call_count == 1


@pytest.mark.django_db
def test_idempotency_key_replay_and_conflict():
    _seed_station()
    client = APIClient()
    payload_a = {
        "origin": {"latitude": 47.6062, "longitude": -122.3321},
        "destination": {"latitude": 46.8, "longitude": -114.0},
    }
    payload_b = {
        "origin": {"latitude": 47.6062, "longitude": -122.3321},
        "destination": {"latitude": 45.5, "longitude": -122.6},
    }
    fake_route = RouteResult(
        coordinates=[[-122.3321, 47.6062], [-114.0, 46.8]],
        distance_meters=300 * 1609.344,
        duration_seconds=18000.0,
        provider="heigit-ors-v2",
        raw_geojson={},
    )

    with patch(
        "apps.route_plans.services.orchestration.HeiGITDirectionsClient.get_driving_route",
        return_value=fake_route,
    ):
        r1 = client.post(
            "/api/v1/route-plans/",
            payload_a,
            format="json",
            HTTP_IDEMPOTENCY_KEY="idem-123",
        )
        r2 = client.post(
            "/api/v1/route-plans/",
            payload_a,
            format="json",
            HTTP_IDEMPOTENCY_KEY="idem-123",
        )
        r3 = client.post(
            "/api/v1/route-plans/",
            payload_b,
            format="json",
            HTTP_IDEMPOTENCY_KEY="idem-123",
        )

    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r1.json() == r2.json()
    assert r3.status_code == 409
    assert r3.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"
