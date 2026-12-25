from decimal import Decimal, ROUND_HALF_UP


def round_money(value: Decimal) -> float:
    return float(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def round_gallons(value: Decimal) -> float:
    return float(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def calculate_fuel_summary(
    distance_miles: float,
    mpg: float,
    max_range_miles: float,
    remaining_range_miles: float,
    stops: list[dict],
    initial_fill_price: Decimal | None,
) -> dict:
    """Calculate exact Decimal fuel consumption, purchases, and costs."""
    tank_capacity_gallons = Decimal(str(max_range_miles)) / Decimal(str(mpg))
    fuel_consumed = Decimal(str(distance_miles)) / Decimal(str(mpg))
    remaining_fuel = Decimal(str(remaining_range_miles)) / Decimal(str(mpg))

    en_route_gallons = sum(
        (stop["gallons_to_buy"] for stop in stops),
        Decimal("0"),
    )
    en_route_cost = sum(
        (stop["estimated_cost_usd"] for stop in stops),
        Decimal("0"),
    )

    if initial_fill_price is not None:
        initial_fill_cost: Decimal | None = tank_capacity_gallons * initial_fill_price
        total_purchased = tank_capacity_gallons + en_route_gallons
        total_cost: Decimal | None = initial_fill_cost + en_route_cost
    else:
        initial_fill_cost = None
        total_purchased = en_route_gallons
        total_cost = None

    return {
        "fuel_consumed_gallons": round_gallons(fuel_consumed),
        "fuel_purchased_gallons": round_gallons(total_purchased),
        "remaining_fuel_gallons": round_gallons(remaining_fuel),
        "initial_fill_cost_usd": (
            round_money(initial_fill_cost) if initial_fill_cost is not None else None
        ),
        "en_route_refueling_cost_usd": round_money(en_route_cost),
        "total_estimated_fuel_cost_usd": (
            round_money(total_cost) if total_cost is not None else None
        ),
        "total_cost_is_partial": initial_fill_cost is None,
    }
