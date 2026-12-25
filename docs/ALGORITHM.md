# Refueling Optimization Algorithm

## Problem Formulation

Given a fixed driving route of total length $D$ miles, a vehicle with constant fuel efficiency (`10` MPG) and maximum range (`500` miles, `50` gallons), and an ordered sequence of candidate fuel stations along the route:

1. **Lookahead for cheaper or equal price:** From the current position $p$ with remaining range $r$ and current station price $c$, search for the first reachable station (within $p + \text{max\_range}$) whose normalized price is $\le c$.
   - If found, purchase only the minimum fuel needed to reach that station: $\max(0, p_{\text{next}} - p - r)$.
2. **Destination reachable:** If no cheaper/equal station is in range and the destination is within $\text{max\_range}$, buy only $\max(0, D - p - r)$ and finish.
3. **No cheaper/equal station in range:** Fill the tank to capacity ($\text{max\_range} - r$) at the current station and advance to the next candidate station on the route to re-evaluate.

## Complexity & Optimality

- Time complexity is $O(N)$ over candidate stations in the corridor.
- Under the assumptions of fixed route, divisible fuel, constant MPG, and zero per-stop fees, this greedy strategy produces the global minimum cost (verified against discretized dynamic programming in `tests/test_fuel_optimizer.py`).
