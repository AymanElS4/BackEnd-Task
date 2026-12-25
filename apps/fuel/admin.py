from django.contrib import admin

from .models import FuelDatasetImport, FuelPriceObservation, FuelStation


@admin.register(FuelStation)
class FuelStationAdmin(admin.ModelAdmin):
    list_display = (
        "opis_id",
        "name",
        "city",
        "region_code",
        "country_code",
        "geocode_status",
    )
    list_filter = ("country_code", "geocode_status", "region_code")
    search_fields = ("opis_id", "name", "city", "address")


@admin.register(FuelPriceObservation)
class FuelPriceObservationAdmin(admin.ModelAdmin):
    list_display = ("station", "retail_price", "source_row")
    search_fields = ("station__name", "station__opis_id")


@admin.register(FuelDatasetImport)
class FuelDatasetImportAdmin(admin.ModelAdmin):
    list_display = (
        "file_hash",
        "rows_read",
        "stations_created",
        "observations_created",
        "imported_at",
    )
