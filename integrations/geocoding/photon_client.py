from typing import Any

import httpx

from .base import (
    GeocodingCandidate,
    GeocodingError,
    GeocodingProvider,
    GeocodingRateLimitError,
    GeocodingTimeoutError,
    GeocodingUnavailableError,
)


class PhotonGeocoder(GeocodingProvider):
    """HeiGIT Photon geocoding client."""

    def __init__(self, api_key: str, base_url: str, timeout: float = 15.0):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout

    def search(
        self, query: str, country_code: str | None = None, limit: int = 5
    ) -> list[GeocodingCandidate]:
        params: dict[str, Any] = {"q": query, "limit": limit}
        if country_code:
            params["countrycode"] = country_code.lower()

        headers = {"Authorization": self.api_key} if self.api_key else {}

        try:
            response = httpx.get(
                f"{self.base_url}/api",
                params=params,
                headers=headers,
                timeout=self.timeout,
            )
            response.raise_for_status()
        except httpx.TimeoutException as exc:
            raise GeocodingTimeoutError(f"Photon request timed out: {exc}") from exc
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            if status == 429:
                raise GeocodingRateLimitError("Photon rate limit exceeded") from exc
            if status >= 500:
                raise GeocodingUnavailableError(
                    f"Photon upstream error ({status})"
                ) from exc
            raise GeocodingError(f"Photon request failed ({status})") from exc
        except httpx.HTTPError as exc:
            raise GeocodingUnavailableError(
                f"Photon connection error: {exc}"
            ) from exc

        try:
            payload = response.json()
        except ValueError as exc:
            raise GeocodingError("Photon returned invalid JSON") from exc

        features = payload.get("features")
        if not isinstance(features, list):
            raise GeocodingError("Photon payload missing 'features' list")

        candidates: list[GeocodingCandidate] = []
        for feature in features:
            geometry = feature.get("geometry") or {}
            coords = geometry.get("coordinates") or []
            props = feature.get("properties") or {}
            if len(coords) < 2:
                continue

            lon, lat = float(coords[0]), float(coords[1])
            cc = str(props.get("countrycode") or "").upper()
            name = str(props.get("name") or "")
            city = str(props.get("city") or "")
            state = str(props.get("state") or "")
            label = ", ".join(part for part in (name, city, state, cc) if part)
            confidence = props.get("confidence")
            candidates.append(
                GeocodingCandidate(
                    latitude=lat,
                    longitude=lon,
                    country_code=cc,
                    confidence=float(confidence) if confidence is not None else None,
                    label=label,
                    raw=feature,
                )
            )
        return candidates
