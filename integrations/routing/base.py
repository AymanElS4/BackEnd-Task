from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


class RoutingError(Exception):
    """Base error for routing provider failures."""


class RoutingTimeoutError(RoutingError):
    """Raised when routing provider times out."""


class RoutingRateLimitError(RoutingError):
    """Raised when routing provider returns 429 Too Many Requests."""


class RoutingUnavailableError(RoutingError):
    """Raised when routing provider returns 5xx or is unreachable."""


@dataclass(frozen=True)
class RouteResult:
    coordinates: list[list[float]]  # [[lon, lat], ...]
    distance_meters: float
    duration_seconds: float | None
    provider: str
    raw_geojson: dict[str, Any]


class RoutingProvider(ABC):
    @abstractmethod
    def get_driving_route(
        self, origin: dict[str, float], destination: dict[str, float]
    ) -> RouteResult:
        """Compute a driving route between [lat, lon] endpoints."""
