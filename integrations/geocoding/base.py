from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


class GeocodingError(Exception):
    """Base error for geocoding provider failures."""


class GeocodingTimeoutError(GeocodingError):
    """Raised when geocoding provider times out."""


class GeocodingRateLimitError(GeocodingError):
    """Raised when geocoding provider returns 429 Too Many Requests."""


class GeocodingUnavailableError(GeocodingError):
    """Raised when geocoding provider returns 5xx or is unreachable."""


@dataclass(frozen=True)
class GeocodingCandidate:
    latitude: float
    longitude: float
    country_code: str
    confidence: float | None
    label: str
    raw: dict[str, Any]


class GeocodingProvider(ABC):
    @abstractmethod
    def search(
        self, query: str, country_code: str | None = None, limit: int = 5
    ) -> list[GeocodingCandidate]:
        """Return candidate coordinates for a free-text query."""
