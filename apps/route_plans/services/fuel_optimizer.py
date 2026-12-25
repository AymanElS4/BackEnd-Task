from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class CandidateStation:
    station_id: int
    name: str
    country_code: str
    route_mile: float
    price_usd_per_gallon: Decimal
    price_quality: str = "SINGLE_OBSERVATION"


class RouteNotFeasible(Exception):
    """Raised when the route cannot be completed within vehicle range constraints."""


def optimize_refueling(
    stations: list[CandidateStation],
    destination_miles: float,
    starting_station_id: int | None,
    starting_price: Decimal | None,
    mpg: float = 10.0,
    max_range_miles: float = 500.0,
    starting_fuel_miles: float = 500.0,
) -> dict:
    """Optimize refueling stops along a fixed route with divisible fuel.

    The vehicle starts with `starting_fuel_miles` in the tank. When
    `starting_station_id` and `starting_price` are provided, they identify
    the initial fill accounted for separately in the trip summary.
    """
    if mpg <= 0 or max_range_miles <= 0:
        raise ValueError("MPG and maximum range must be positive")
    if not 0 <= starting_fuel_miles <= max_range_miles:
        raise ValueError("Invalid starting fuel range")
    if destination_miles < 0:
        raise ValueError("Destination distance cannot be negative")

    ordered = sorted(
        (s for s in stations if 0 < s.route_mile < destination_miles),
        key=lambda s: s.route_mile,
    )

    position = 0.0
    remaining = float(starting_fuel_miles)
    current_price = Decimal(str(starting_price)) if starting_price is not None else None
    current_station_id = starting_station_id
    current_station_meta: CandidateStation | None = None
    stops: list[dict] = []
    epsilon = 1e-7

    while destination_miles - position > remaining + epsilon:
        full_tank_limit = position + max_range_miles
        destination_distance = destination_miles - position

        cheaper = None
        if current_price is not None:
            cheaper = next(
                (
                    station
                    for station in ordered
                    if position < station.route_mile <= min(full_tank_limit, destination_miles)
                    and station.price_usd_per_gallon <= current_price
                ),
                None,
            )

        if cheaper is not None:
            target_position = cheaper.route_mile
            target_station = cheaper
            reason = "NEXT_STATION_AT_OR_BELOW_CURRENT_PRICE"
            range_to_buy = max(0.0, target_position - position - remaining)
        elif destination_distance <= max_range_miles:
            target_position = destination_miles
            target_station = None
            reason = "DESTINATION_REACHABLE"
            range_to_buy = max(0.0, target_position - position - remaining)
        else:
            next_station = next(
                (station for station in ordered if station.route_mile > position),
                None,
            )
            if (
                next_station is None
                or next_station.route_mile - position > max_range_miles + epsilon
            ):
                raise RouteNotFeasible(
                    f"No fuel station reachable after route mile {position:.1f}"
                )

            target_station = next_station
            target_position = target_station.route_mile
            reason = "NO_CHEAPER_STATION_IN_RANGE"
            range_to_buy = max(0.0, max_range_miles - remaining)

        if range_to_buy > epsilon:
            if current_price is None or current_station_id is None:
                raise RouteNotFeasible(
                    f"Cannot refuel at route mile {position:.1f} without a valid station"
                )
            gallons_to_buy = Decimal(str(range_to_buy)) / Decimal(str(mpg))
            purchase_cost = gallons_to_buy * current_price
            stops.append(
                {
                    "station_id": current_station_id,
                    "name": current_station_meta.name if current_station_meta else None,
                    "country_code": (
                        current_station_meta.country_code
                        if current_station_meta
                        else None
                    ),
                    "route_mile": round(position, 3),
                    "price_usd_per_gallon": current_price,
                    "gallons_to_buy": gallons_to_buy,
                    "estimated_cost_usd": purchase_cost,
                    "decision_reason": reason,
                    "price_quality": (
                        current_station_meta.price_quality
                        if current_station_meta
                        else "SINGLE_OBSERVATION"
                    ),
                }
            )

        remaining = min(max_range_miles, remaining + range_to_buy)
        distance_to_target = target_position - position
        if distance_to_target > remaining + epsilon:
            raise RouteNotFeasible("Target cannot be reached with available fuel")
        remaining -= distance_to_target
        position = target_position

        if target_station is None:
            break

        current_station_id = target_station.station_id
        current_price = target_station.price_usd_per_gallon
        current_station_meta = target_station

    return {
        "stops": stops,
        "remaining_range_miles": max(0.0, remaining),
        "route_distance_miles": destination_miles,
    }
