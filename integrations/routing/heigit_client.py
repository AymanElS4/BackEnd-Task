import httpx

from .base import (
    RouteResult,
    RoutingError,
    RoutingProvider,
    RoutingRateLimitError,
    RoutingTimeoutError,
    RoutingUnavailableError,
)


class HeiGITDirectionsClient(RoutingProvider):
    """HeiGIT OpenRouteService v2 GeoJSON directions client."""

    PROVIDER_NAME = "heigit-ors-v2"

    def __init__(self, api_key: str, base_url: str, timeout: float = 25.0):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout

    def get_driving_route(
        self, origin: dict[str, float], destination: dict[str, float]
    ) -> RouteResult:
        body = {
            "coordinates": [
                [origin["longitude"], origin["latitude"]],
                [destination["longitude"], destination["latitude"]],
            ]
        }
        headers = {"Authorization": self.api_key} if self.api_key else {}

        try:
            response = httpx.post(
                f"{self.base_url}/directions/driving-car/geojson",
                json=body,
                headers=headers,
                timeout=self.timeout,
            )
            response.raise_for_status()
        except httpx.TimeoutException as exc:
            raise RoutingTimeoutError(f"Routing request timed out: {exc}") from exc
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            if status == 429:
                raise RoutingRateLimitError("Routing rate limit exceeded") from exc
            if status >= 500:
                raise RoutingUnavailableError(
                    f"Routing upstream error ({status})"
                ) from exc
            raise RoutingError(f"Routing request failed ({status})") from exc
        except httpx.HTTPError as exc:
            raise RoutingUnavailableError(
                f"Routing connection error: {exc}"
            ) from exc

        try:
            payload = response.json()
        except ValueError as exc:
            raise RoutingError("Routing provider returned invalid JSON") from exc

        features = payload.get("features")
        if not features:
            raise RoutingError("Routing provider returned no route")

        feature = features[0]
        geometry = feature.get("geometry") or {}
        coordinates = geometry.get("coordinates")
        if not coordinates or geometry.get("type") != "LineString":
            raise RoutingError("Routing provider returned invalid route geometry")

        summary = (feature.get("properties") or {}).get("summary") or {}
        distance = summary.get("distance")
        if distance is None:
            raise RoutingError("Routing provider response missing distance")

        duration = summary.get("duration")

        return RouteResult(
            coordinates=coordinates,
            distance_meters=float(distance),
            duration_seconds=float(duration) if duration is not None else None,
            provider=self.PROVIDER_NAME,
            raw_geojson=payload,
        )
