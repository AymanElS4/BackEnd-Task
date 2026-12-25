from django.contrib import admin

from .models import (
    GeocodeCache,
    IdempotencyRecord,
    RouteGeometryCache,
    RoutePlanCache,
)

admin.site.register(GeocodeCache)
admin.site.register(RouteGeometryCache)
admin.site.register(RoutePlanCache)
admin.site.register(IdempotencyRecord)
