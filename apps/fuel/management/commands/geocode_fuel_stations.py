import time

from django.conf import settings
from django.core.management.base import BaseCommand

from apps.fuel.models import FuelStation
from integrations.geocoding.base import (
    GeocodingCandidate,
    GeocodingError,
    GeocodingRateLimitError,
    GeocodingTimeoutError,
    GeocodingUnavailableError,
)
from integrations.geocoding.photon_client import PhotonGeocoder


COUNTRY_NAMES = {"US": "USA", "CA": "Canada"}


def select_best_candidate(
    candidates: list[GeocodingCandidate], expected_country: str
) -> tuple[GeocodingCandidate | None, str]:
    """Select a matching candidate or classify as AMBIGUOUS / FAILED."""
    country_matches = [
        c for c in candidates if c.country_code == expected_country.upper()
    ]
    if not country_matches:
        return None, FuelStation.GeocodeStatus.FAILED

    if len(country_matches) == 1:
        return country_matches[0], FuelStation.GeocodeStatus.SUCCESS

    top = country_matches[0]
    second = country_matches[1]
    if top.confidence is not None and second.confidence is not None:
        if top.confidence - second.confidence < 0.1 and top.confidence < 0.7:
            return None, FuelStation.GeocodeStatus.AMBIGUOUS

    return top, FuelStation.GeocodeStatus.SUCCESS


class Command(BaseCommand):
    help = "Geocode pending or failed fuel stations in batches."

    def add_arguments(self, parser):
        parser.add_argument(
            "--country",
            choices=["US", "CA"],
            default=None,
            help="Filter stations by country code.",
        )
        parser.add_argument(
            "--state",
            default=None,
            help="Filter stations by 2-letter state/province code (e.g., MT, WA).",
        )
        parser.add_argument(
            "--limit",
            type=int,
            default=100,
            help="Maximum number of stations to geocode in this run.",
        )
        parser.add_argument(
            "--retry-failed",
            action="store_true",
            help="Include previously FAILED stations.",
        )

    def handle(self, *args, **options):
        statuses = [FuelStation.GeocodeStatus.PENDING]
        if options["retry_failed"]:
            statuses.append(FuelStation.GeocodeStatus.FAILED)

        qs = FuelStation.objects.filter(geocode_status__in=statuses).order_by("id")
        if options["country"]:
            qs = qs.filter(country_code=options["country"])
        if options["state"]:
            qs = qs.filter(region_code=options["state"].strip().upper())
        stations = list(qs[: options["limit"]])

        geocoder = PhotonGeocoder(
            api_key=settings.HEIGIT_API_KEY,
            base_url=settings.HEIGIT_PHOTON_BASE_URL,
        )

        counts = {"SUCCESS": 0, "AMBIGUOUS": 0, "FAILED": 0}
        for station in stations:
            country_label = COUNTRY_NAMES.get(station.country_code, station.country_code)
            query = f"{station.address}, {station.city}, {station.region_code}, {country_label}"

            candidates = self._search_with_retry(geocoder, query, station.country_code)
            if candidates is None:
                station.geocode_status = FuelStation.GeocodeStatus.FAILED
                station.geocode_source = "photon"
                station.save(update_fields=["geocode_status", "geocode_source"])
                counts["FAILED"] += 1
                continue

            best, status = select_best_candidate(candidates, station.country_code)
            station.geocode_status = status
            station.geocode_source = "photon"
            station.geocode_metadata = {
                "query": query,
                "candidates": [c.raw for c in candidates],
            }
            if best is not None:
                station.latitude = best.latitude
                station.longitude = best.longitude
                station.geocode_confidence = best.confidence
            station.save(
                update_fields=[
                    "latitude",
                    "longitude",
                    "geocode_status",
                    "geocode_confidence",
                    "geocode_source",
                    "geocode_metadata",
                ]
            )
            counts[status] += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Geocoding finished: processed={len(stations)}, "
                f"success={counts['SUCCESS']}, "
                f"ambiguous={counts['AMBIGUOUS']}, "
                f"failed={counts['FAILED']}"
            )
        )

    def _search_with_retry(
        self, geocoder: PhotonGeocoder, query: str, country_code: str, max_retries: int = 3
    ) -> list[GeocodingCandidate] | None:
        for attempt in range(max_retries):
            try:
                return geocoder.search(query=query, country_code=country_code, limit=5)
            except (
                GeocodingTimeoutError,
                GeocodingRateLimitError,
                GeocodingUnavailableError,
            ):
                if attempt == max_retries - 1:
                    return None
                time.sleep(1.5 * (2**attempt))
            except GeocodingError:
                return None
        return None
