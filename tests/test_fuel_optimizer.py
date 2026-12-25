from decimal import Decimal
import pytest

from apps.route_plans.services.fuel_optimizer import (
    CandidateStation,
    RouteNotFeasible,
    optimize_refueling,
)


def _station(sid, mile, price):
    return CandidateStation(
        station_id=sid,
        name=f"Station {sid}",
        country_code="US",
        route_mile=mile,
        price_usd_per_gallon=Decimal(str(price)),
    )


def test_destination_within_initial_tank_requires_no_stops():
    result = optimize_refueling(
        stations=[_station(1, 200.0, "2.50")],
        destination_miles=450.0,
        starting_station_id=99,
        starting_price=Decimal("3.50"),
    )
    assert result["stops"] == []
    assert result["remaining_range_miles"] == pytest.approx(50.0)


def test_buys_only_enough_to_reach_cheaper_station():
    # Start at mile 0 with full 500-mile tank at $3.50.
    # Station 1 at mile 300 ($3.40) is cheaper -> reach with initial tank (0 bought).
    # From mile 300, Station 2 at mile 600 ($2.80) is cheaper and within 500 miles.
    # Remaining fuel at mile 300 is 200 miles; need 300 miles to reach mile 600 -> buy 100 miles (10 gal).
    # From mile 600, destination at mile 900 is 300 miles away -> buy 300 miles (30 gal) at $2.80.
    stations = [
        _station(1, 300.0, "3.40"),
        _station(2, 600.0, "2.80"),
    ]
    result = optimize_refueling(
        stations=stations,
        destination_miles=900.0,
        starting_station_id=99,
        starting_price=Decimal("3.50"),
    )
    stops = result["stops"]
    assert len(stops) == 2
    assert stops[0]["station_id"] == 1
    assert stops[0]["gallons_to_buy"] == Decimal("10")
    assert stops[1]["station_id"] == 2
    assert stops[1]["gallons_to_buy"] == Decimal("30")
    assert result["remaining_range_miles"] == pytest.approx(0.0)


def test_fills_tank_when_no_cheaper_station_in_range():
    # Station 1 at mile 400 ($3.00), Station 2 at mile 700 ($3.80), Destination at mile 1000.
    # At mile 400 ($3.00), remaining = 100 miles. No station <= $3.00 in range, destination is 600 > 500.
    # Must fill tank (+400 miles = 40 gal at $3.00) and advance to Station 2 (mile 700).
    # At mile 700 ($3.80), remaining = 200 miles, destination is 300 miles -> buy 100 miles (10 gal at $3.80).
    stations = [
        _station(1, 400.0, "3.00"),
        _station(2, 700.0, "3.80"),
    ]
    result = optimize_refueling(
        stations=stations,
        destination_miles=1000.0,
        starting_station_id=99,
        starting_price=Decimal("3.50"),
    )
    stops = result["stops"]
    assert len(stops) == 2
    assert stops[0]["station_id"] == 1
    assert stops[0]["gallons_to_buy"] == Decimal("40")
    assert stops[0]["decision_reason"] == "NO_CHEAPER_STATION_IN_RANGE"
    assert stops[1]["station_id"] == 2
    assert stops[1]["gallons_to_buy"] == Decimal("10")
    assert stops[1]["decision_reason"] == "DESTINATION_REACHABLE"


def test_gap_over_500_miles_raises_route_not_feasible():
    stations = [
        _station(1, 200.0, "3.00"),
        _station(2, 750.0, "2.90"),  # 550-mile gap
    ]
    with pytest.raises(RouteNotFeasible):
        optimize_refueling(
            stations=stations,
            destination_miles=1000.0,
            starting_station_id=99,
            starting_price=Decimal("3.50"),
        )


def test_greedy_matches_dp_on_discretized_small_instance():
    # Compare greedy cost against exact DP on 100-mile step grid (max_range=500, mpg=10).
    stations = [
        _station(1, 200.0, "3.50"),
        _station(2, 400.0, "2.90"),
        _station(3, 600.0, "3.80"),
        _station(4, 800.0, "2.70"),
    ]
    destination = 1100.0
    greedy = optimize_refueling(
        stations=stations,
        destination_miles=destination,
        starting_station_id=99,
        starting_price=Decimal("3.60"),
    )
    greedy_cost = sum(s["estimated_cost_usd"] for s in greedy["stops"])

    # Exact DP over (station_index, remaining_hundreds_of_miles in 0..5)
    nodes = [(0.0, Decimal("3.60"))] + [
        (s.route_mile, s.price_usd_per_gallon) for s in stations
    ] + [(destination, Decimal("0"))]
    INF = Decimal("999999999")
    dp = [[INF] * 6 for _ in range(len(nodes))]
    dp[0][5] = Decimal("0")  # start at mile 0 with full tank (500 mi = 5 * 100)

    for i in range(len(nodes) - 1):
        dist_units = int((nodes[i + 1][0] - nodes[i][0]) // 100)
        price = nodes[i][1]
        for rem in range(6):
            if dp[i][rem] == INF:
                continue
            for buy in range(6 - rem):
                new_tank = rem + buy
                if new_tank >= dist_units:
                    next_rem = new_tank - dist_units
                    cost = dp[i][rem] + Decimal(buy * 10) * price
                    if cost < dp[i + 1][next_rem]:
                        dp[i + 1][next_rem] = cost

    dp_min_cost = min(dp[-1])
    assert greedy_cost == dp_min_cost
