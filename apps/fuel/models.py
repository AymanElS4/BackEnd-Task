from django.db import models


class FuelStation(models.Model):
    class GeocodeStatus(models.TextChoices):
        PENDING = "PENDING", "Pending"
        SUCCESS = "SUCCESS", "Success"
        AMBIGUOUS = "AMBIGUOUS", "Ambiguous"
        FAILED = "FAILED", "Failed"

    opis_id = models.PositiveIntegerField()
    name = models.CharField(max_length=255)
    name_variants = models.JSONField(default=list, blank=True)
    address = models.CharField(max_length=500)
    city = models.CharField(max_length=120)
    region_code = models.CharField(max_length=2)
    country_code = models.CharField(max_length=2)  # US or CA
    rack_id = models.PositiveIntegerField()

    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    geocode_status = models.CharField(
        max_length=12,
        choices=GeocodeStatus.choices,
        default=GeocodeStatus.PENDING,
    )
    geocode_confidence = models.FloatField(null=True, blank=True)
    geocode_source = models.CharField(max_length=80, blank=True)
    geocode_metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["opis_id", "country_code"],
                name="uniq_opis_station_country",
            )
        ]
        indexes = [
            models.Index(fields=["country_code", "region_code"]),
            models.Index(fields=["geocode_status"]),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.opis_id})"


class FuelPriceObservation(models.Model):
    station = models.ForeignKey(
        FuelStation,
        on_delete=models.CASCADE,
        related_name="price_observations",
    )
    retail_price = models.DecimalField(max_digits=12, decimal_places=8)
    source_row = models.PositiveIntegerField()
    source_record_hash = models.CharField(max_length=64, unique=True)

    # The Excel dataset does not provide observation date, currency, or volume unit.
    observed_at = models.DateTimeField(null=True, blank=True)
    source_currency = models.CharField(max_length=3, null=True, blank=True)
    source_volume_unit = models.CharField(max_length=12, null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["station", "retail_price"])]

    def __str__(self) -> str:
        return f"{self.station_id}: {self.retail_price}"


class FuelDatasetImport(models.Model):
    file_hash = models.CharField(max_length=64)
    source_path = models.CharField(max_length=500)
    rows_read = models.PositiveIntegerField(default=0)
    duplicates_skipped = models.PositiveIntegerField(default=0)
    stations_created = models.PositiveIntegerField(default=0)
    stations_updated = models.PositiveIntegerField(default=0)
    observations_created = models.PositiveIntegerField(default=0)
    conflicts_count = models.PositiveIntegerField(default=0)
    imported_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-imported_at"]

    def __str__(self) -> str:
        return f"Import {self.file_hash[:12]} at {self.imported_at}"
