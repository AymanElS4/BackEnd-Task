from collections import Counter, defaultdict
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from pathlib import Path

from django.db import transaction
from openpyxl import load_workbook

from .models import FuelDatasetImport, FuelPriceObservation, FuelStation

CANADIAN_REGIONS = {"AB", "BC", "MB", "NB", "NS", "ON", "QC", "SK", "YT"}
US_REGIONS = {
    "AL", "AR", "AZ", "CA", "CO", "CT", "DE", "FL", "GA",
    "AK", "DC", "HI", "IA", "ID", "IL", "IN", "KS", "KY",
    "LA", "MA", "MD", "ME", "MI", "MN", "MO", "MS", "MT",
    "NC", "ND", "NE", "NH", "NJ", "NM", "NV", "NY", "OH",
    "OK", "OR", "PA", "RI", "SC", "SD", "TN", "TX", "UT",
    "VA", "VT", "WA", "WI", "WV", "WY",
}
EXPECTED_COLUMNS = {
    "OPIS Truckstop ID",
    "Truckstop Name",
    "Address",
    "City",
    "State",
    "Rack ID",
    "Retail Price",
}


@dataclass
class ImportReport:
    file_hash: str
    rows_read: int = 0
    duplicates_skipped: int = 0
    stations_created: int = 0
    stations_updated: int = 0
    observations_created: int = 0
    conflicts: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


def identify_country(region_code: str) -> str:
    """Classify a 2-letter state/province code as US or CA."""
    code = region_code.strip().upper()
    if code in CANADIAN_REGIONS:
        return "CA"
    if code in US_REGIONS:
        return "US"
    raise ValueError(f"Unknown state/province code: {region_code}")


def compute_file_sha256(path: str | Path) -> str:
    hasher = sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def load_price_rows(path: str | Path, stats: dict | None = None):
    """Stream validated, deduplicated rows from the fuel prices Excel workbook."""
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        worksheet = workbook.active
        header_row = next(worksheet.iter_rows(min_row=1, max_row=1), None)
        if header_row is None:
            raise ValueError("Excel worksheet is empty")

        headers = [cell.value for cell in header_row]
        missing = EXPECTED_COLUMNS.difference(headers)
        if missing:
            raise ValueError(f"Missing columns: {sorted(missing)}")

        index = {name: headers.index(name) for name in EXPECTED_COLUMNS}
        seen_hashes: set[str] = set()

        for row_number, row in enumerate(
            worksheet.iter_rows(min_row=2, values_only=True), start=2
        ):
            if stats is not None:
                stats["rows_read"] = stats.get("rows_read", 0) + 1

            try:
                opis_id = int(row[index["OPIS Truckstop ID"]])
                name = str(row[index["Truckstop Name"]]).strip()
                address = str(row[index["Address"]]).strip()
                city = str(row[index["City"]]).strip()
                region = str(row[index["State"]]).strip().upper()
                rack_id = int(row[index["Rack ID"]])
                price = Decimal(str(row[index["Retail Price"]]))
            except (TypeError, ValueError, InvalidOperation) as exc:
                raise ValueError(
                    f"Invalid data at Excel row {row_number}: {exc}"
                ) from exc

            if not name or not address or not city:
                raise ValueError(f"Empty station field at Excel row {row_number}")
            if not price.is_finite() or price <= 0:
                raise ValueError(f"Invalid Retail Price at Excel row {row_number}")

            country = identify_country(region)
            raw_record = "|".join(
                [
                    str(opis_id),
                    name,
                    address,
                    city,
                    region,
                    str(rack_id),
                    format(price, "f"),
                ]
            )
            record_hash = sha256(raw_record.encode("utf-8")).hexdigest()

            if record_hash in seen_hashes:
                if stats is not None:
                    stats["duplicates_skipped"] = stats.get("duplicates_skipped", 0) + 1
                continue
            seen_hashes.add(record_hash)

            yield {
                "opis_id": opis_id,
                "name": name,
                "address": address,
                "city": city,
                "region_code": region,
                "country_code": country,
                "rack_id": rack_id,
                "retail_price": price,
                "source_row": row_number,
                "source_record_hash": record_hash,
            }
    finally:
        workbook.close()


def import_fuel_dataset(path: str | Path) -> ImportReport:
    """Idempotently import fuel stations and price observations from Excel."""
    dataset_path = Path(path)
    if not dataset_path.exists():
        raise FileNotFoundError(f"Fuel dataset not found: {dataset_path}")

    file_hash = compute_file_sha256(dataset_path)
    stats = {"rows_read": 0, "duplicates_skipped": 0}
    grouped: dict[tuple[int, str], list[dict]] = defaultdict(list)

    for row in load_price_rows(dataset_path, stats=stats):
        grouped[(row["opis_id"], row["country_code"])].append(row)

    report = ImportReport(
        file_hash=file_hash,
        rows_read=stats["rows_read"],
        duplicates_skipped=stats["duplicates_skipped"],
    )

    with transaction.atomic():
        existing_stations = {
            (s.opis_id, s.country_code): s
            for s in FuelStation.objects.all()
        }
        existing_hashes = set(
            FuelPriceObservation.objects.values_list("source_record_hash", flat=True)
        )

        observations_to_create: list[FuelPriceObservation] = []

        for (opis_id, country_code), rows in grouped.items():
            addresses = {r["address"] for r in rows}
            cities = {r["city"] for r in rows}
            regions = {r["region_code"] for r in rows}
            rack_ids = {r["rack_id"] for r in rows}

            if (
                len(addresses) > 1
                or len(cities) > 1
                or len(regions) > 1
                or len(rack_ids) > 1
            ):
                report.conflicts.append(
                    f"Inconsistent station attributes for OPIS {opis_id} ({country_code})"
                )

            name_counts = Counter(r["name"] for r in rows)
            canonical_name = name_counts.most_common(1)[0][0]
            name_variants = sorted(name_counts.keys())
            first = rows[0]

            station = existing_stations.get((opis_id, country_code))
            if station is None:
                station = FuelStation.objects.create(
                    opis_id=opis_id,
                    country_code=country_code,
                    name=canonical_name,
                    name_variants=name_variants,
                    address=first["address"],
                    city=first["city"],
                    region_code=first["region_code"],
                    rack_id=first["rack_id"],
                )
                existing_stations[(opis_id, country_code)] = station
                report.stations_created += 1
            else:
                merged_variants = sorted(set(station.name_variants or []) | set(name_variants))
                changed = False
                if station.name != canonical_name:
                    station.name = canonical_name
                    changed = True
                if station.name_variants != merged_variants:
                    station.name_variants = merged_variants
                    changed = True
                if changed:
                    station.save(update_fields=["name", "name_variants"])
                    report.stations_updated += 1

            for row in rows:
                if row["source_record_hash"] in existing_hashes:
                    continue
                existing_hashes.add(row["source_record_hash"])
                observations_to_create.append(
                    FuelPriceObservation(
                        station=station,
                        retail_price=row["retail_price"],
                        source_row=row["source_row"],
                        source_record_hash=row["source_record_hash"],
                    )
                )

        if observations_to_create:
            FuelPriceObservation.objects.bulk_create(
                observations_to_create, batch_size=1000
            )
            report.observations_created = len(observations_to_create)

        FuelDatasetImport.objects.create(
            file_hash=file_hash,
            source_path=str(dataset_path),
            rows_read=report.rows_read,
            duplicates_skipped=report.duplicates_skipped,
            stations_created=report.stations_created,
            stations_updated=report.stations_updated,
            observations_created=report.observations_created,
            conflicts_count=len(report.conflicts),
        )

    return report
