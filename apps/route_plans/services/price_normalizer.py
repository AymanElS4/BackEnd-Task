from dataclasses import dataclass
from decimal import Decimal

from django.conf import settings

LITERS_PER_US_GALLON = Decimal("3.785411784")


@dataclass(frozen=True)
class NormalizedPrice:
    usd_per_gallon: Decimal | None
    price_comparable: bool
    warning: str | None = None


def to_usd_per_gallon(
    raw_price: Decimal | str | float,
    currency: str,
    volume_unit: str,
    cad_per_usd: Decimal | str | float | None = None,
) -> Decimal:
    """Convert a raw price to USD per US gallon using Decimal arithmetic."""
    price = Decimal(str(raw_price))

    if volume_unit == "GALLON":
        price_per_gallon = price
    elif volume_unit == "LITER":
        price_per_gallon = price * LITERS_PER_US_GALLON
    else:
        raise ValueError(f"Unsupported volume unit: {volume_unit}")

    if currency == "USD":
        return price_per_gallon
    if currency == "CAD" and cad_per_usd is not None:
        rate = Decimal(str(cad_per_usd))
        if rate <= 0:
            raise ValueError("CAD_PER_USD must be positive")
        return price_per_gallon / rate

    raise ValueError("Price currency cannot be normalized to USD")


def normalize_country_price(
    raw_price: Decimal | str | float, country_code: str
) -> NormalizedPrice:
    """Normalize a station price based on configured country currency/unit policy."""
    code = country_code.upper()
    if code == "US":
        currency = settings.US_PRICE_CURRENCY
        unit = settings.US_PRICE_VOLUME_UNIT
    elif code == "CA":
        currency = settings.CA_PRICE_CURRENCY
        unit = settings.CA_PRICE_VOLUME_UNIT
    else:
        return NormalizedPrice(
            usd_per_gallon=None,
            price_comparable=False,
            warning=f"Unsupported country code for price normalization: {code}",
        )

    if not currency or not unit:
        return NormalizedPrice(
            usd_per_gallon=None,
            price_comparable=False,
            warning=(
                f"Currency/volume unit not confirmed for {code}; "
                "excluded from USD optimization."
            ),
        )

    try:
        usd_price = to_usd_per_gallon(
            raw_price=raw_price,
            currency=currency,
            volume_unit=unit,
            cad_per_usd=settings.CAD_PER_USD,
        )
    except ValueError as exc:
        return NormalizedPrice(
            usd_per_gallon=None,
            price_comparable=False,
            warning=f"Cannot normalize {code} price: {exc}",
        )

    return NormalizedPrice(usd_per_gallon=usd_price, price_comparable=True)
