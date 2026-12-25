from decimal import Decimal
import pytest

from apps.fuel.price_resolver import median_decimal, resolve_station_price


def test_median_decimal_odd_and_even():
    assert median_decimal([Decimal("3.50"), Decimal("3.10"), Decimal("3.30")]) == Decimal("3.30")
    assert median_decimal([Decimal("3.10"), Decimal("3.30"), Decimal("3.50"), Decimal("3.70")]) == Decimal("3.40")


def test_median_decimal_empty_raises():
    with pytest.raises(ValueError):
        median_decimal([])


def test_resolve_station_price_quality_labels():
    single = resolve_station_price([Decimal("3.25")])
    assert single.price == Decimal("3.25")
    assert single.price_quality == "SINGLE_OBSERVATION"
    assert single.observations_count == 1

    multi = resolve_station_price([Decimal("3.10"), Decimal("3.50"), Decimal("3.30")])
    assert multi.price == Decimal("3.30")
    assert multi.min_observed_price == Decimal("3.10")
    assert multi.max_observed_price == Decimal("3.50")
    assert multi.price_quality == "MULTIPLE_UNDATED_OBSERVATIONS"
