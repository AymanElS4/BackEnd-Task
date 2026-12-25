from dataclasses import dataclass
from decimal import Decimal
from typing import Iterable


@dataclass(frozen=True)
class ResolvedPrice:
    price: Decimal
    observations_count: int
    min_observed_price: Decimal
    max_observed_price: Decimal
    price_quality: str


def median_decimal(values: list[Decimal]) -> Decimal:
    """Return the exact median of a non-empty list of Decimal values."""
    ordered = sorted(values)
    if not ordered:
        raise ValueError("Station has no valid prices")

    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / Decimal("2")


def resolve_station_price(prices: Iterable[Decimal]) -> ResolvedPrice:
    """Resolve a single representative price from undated price observations."""
    values = [Decimal(str(p)) for p in prices]
    if not values:
        raise ValueError("Station has no valid prices")

    distinct_values = sorted(set(values))
    price = median_decimal(distinct_values)
    quality = (
        "SINGLE_OBSERVATION"
        if len(distinct_values) == 1
        else "MULTIPLE_UNDATED_OBSERVATIONS"
    )
    return ResolvedPrice(
        price=price,
        observations_count=len(values),
        min_observed_price=min(values),
        max_observed_price=max(values),
        price_quality=quality,
    )
