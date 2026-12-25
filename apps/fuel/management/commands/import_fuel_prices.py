from django.conf import settings
from django.core.management.base import BaseCommand

from apps.fuel.importer import import_fuel_dataset


class Command(BaseCommand):
    help = "Idempotently import fuel stations and price observations from Excel."

    def add_arguments(self, parser):
        parser.add_argument(
            "--path",
            default=settings.FUEL_DATASET_PATH,
            help="Path to the fuel prices Excel workbook.",
        )

    def handle(self, *args, **options):
        path = options["path"]
        self.stdout.write(f"Importing fuel dataset from: {path}")
        report = import_fuel_dataset(path)

        self.stdout.write(
            self.style.SUCCESS(
                f"Import complete (sha256:{report.file_hash[:12]}): "
                f"rows_read={report.rows_read}, "
                f"duplicates_skipped={report.duplicates_skipped}, "
                f"stations_created={report.stations_created}, "
                f"stations_updated={report.stations_updated}, "
                f"observations_created={report.observations_created}, "
                f"conflicts={len(report.conflicts)}"
            )
        )
        for conflict in report.conflicts[:10]:
            self.stdout.write(self.style.WARNING(f"  Conflict: {conflict}"))
