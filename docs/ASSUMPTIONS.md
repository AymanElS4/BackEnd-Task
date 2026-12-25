# Explicit Assumptions & Limitations

1. **US Endpoints, Cross-Border Routes:** Origin and destination must resolve to `US`. Routes may cross Canada, so `CA` stations are retained as candidates if they lie within the route corridor and have normalized prices.
2. **Vehicle Parameters:** Constant `10 MPG` and `500-mile` max range (`50` gallons tank capacity).
3. **Initial Tank Policy:** The vehicle starts with a full tank (`50` gallons). Initial fill cost is estimated using the nearest geocoded station with a comparable price within the origin radius. If unavailable, `initial_fill` is `null` and `fuel_summary.total_cost_is_partial` is `true`.
4. **Price Normalization:** The Excel dataset omits currency, volume unit, and observation date. `US` prices default to `USD/GALLON`. `CA` prices are excluded from optimization (`price_comparable=false`) unless `CA_PRICE_CURRENCY`, `CA_PRICE_VOLUME_UNIT`, and `CAD_PER_USD` are explicitly configured.
5. **Undated Observations:** Multiple distinct prices for the same OPIS station are resolved using their exact `Decimal` median and tagged `MULTIPLE_UNDATED_OBSERVATIONS`.
6. **Geometric Proximity:** Station distance to the route is measured perpendicularly in a local metric projection (`aeqd`), not by actual road detour distance.
