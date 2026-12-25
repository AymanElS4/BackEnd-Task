from decimal import Decimal
import pytest

from apps.route_plans.services.price_normalizer import (
    LITERS_PER_US_GALLON,
    normalize_country_price,
    to_usd_per_gallon,
)


def test_to_usd_per_gallon_usd_gallon():
    result = to_usd_per_gallon("3.459", "USD", "GALLON")
    assert result == Decimal("3.459")


def test_to_usd_per_gallon_cad_liter_with_rate():
    result = to_usd_per_gallon("1.50", "CAD", "LITER", cad_per_usd="1.35")
    expected = (Decimal("1.50") * LITERS_PER_US_GALLON) / Decimal("1.35")
    assert result == expected


def test_to_usd_per_gallon_cad_without_rate_raises():
    with pytest.raises(ValueError, match="cannot be normalized"):
        to_usd_per_gallon("1.50", "CAD", "LITER", cad_per_usd=None)


def test_normalize_country_price_blocks_unconfigured_canada(settings):
    settings.US_PRICE_CURRENCY = "USD"
    settings.US_PRICE_VOLUME_UNIT = "GALLON"
    settings.CA_PRICE_CURRENCY = None
    settings.CA_PRICE_VOLUME_UNIT = None
    settings.CAD_PER_USD = None

    us_res = normalize_country_price(Decimal("3.20"), "US")
    assert us_res.price_comparable is True
    assert us_res.usd_per_gallon == Decimal("3.20")

    ca_res = normalize_country_price(Decimal("1.60"), "CA")
    assert ca_res.price_comparable is False
    assert ca_res.usd_per_gallon is None
    assert ca_res.warning is not None
