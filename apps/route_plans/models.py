from django.db import models


class GeocodeCache(models.Model):
    cache_key = models.CharField(max_length=64, unique=True)
    query = models.CharField(max_length=500)
    country_code = models.CharField(max_length=4, blank=True)
    latitude = models.FloatField()
    longitude = models.FloatField()
    response_data = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(db_index=True)


class RouteGeometryCache(models.Model):
    cache_key = models.CharField(max_length=64, unique=True)
    provider = models.CharField(max_length=40)
    response_data = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(db_index=True)


class RoutePlanCache(models.Model):
    cache_key = models.CharField(max_length=64, unique=True)
    response_data = models.JSONField()
    dataset_version = models.CharField(max_length=64)
    pricing_policy_version = models.CharField(max_length=40)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(db_index=True)


class IdempotencyRecord(models.Model):
    idempotency_key = models.CharField(max_length=128, unique=True)
    request_hash = models.CharField(max_length=64)
    status_code = models.PositiveSmallIntegerField()
    response_data = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)
