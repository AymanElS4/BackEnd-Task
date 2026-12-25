from django.db import IntegrityError, connection, transaction
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import IdempotencyRecord, RoutePlanCache
from .serializers import RoutePlanRequestSerializer
from .services.cache_service import build_request_body_hash
from .services.fuel_optimizer import RouteNotFeasible
from .services.orchestration import (
    EndpointGeocodingError,
    EndpointNotInUSException,
    ProviderBadResponseError,
    ProviderTimeoutError,
    ProviderUnavailableError,
    build_route_plan,
)


class RoutePlanView(APIView):
    def post(self, request):
        serializer = RoutePlanRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        idempotency_key = request.headers.get("Idempotency-Key")
        request_hash = build_request_body_hash(serializer.validated_data)

        if idempotency_key:
            existing = IdempotencyRecord.objects.filter(
                idempotency_key=idempotency_key
            ).first()
            if existing is not None:
                if existing.request_hash != request_hash:
                    return Response(
                        {
                            "error": {
                                "code": "IDEMPOTENCY_CONFLICT",
                                "message": (
                                    "Idempotency-Key was already used with a "
                                    "different request payload."
                                ),
                            }
                        },
                        status=status.HTTP_409_CONFLICT,
                    )
                return Response(existing.response_data, status=existing.status_code)

        try:
            result = build_route_plan(serializer.validated_data)
            response_status = status.HTTP_200_OK
        except EndpointNotInUSException as exc:
            return Response(
                {"error": {"code": "ENDPOINT_OUTSIDE_US", "message": str(exc)}},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )
        except EndpointGeocodingError as exc:
            return Response(
                {"error": {"code": "GEOCODING_FAILED", "message": str(exc)}},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )
        except RouteNotFeasible as exc:
            return Response(
                {"error": {"code": "ROUTE_NOT_FEASIBLE", "message": str(exc)}},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )
        except ProviderBadResponseError as exc:
            return Response(
                {"error": {"code": "BAD_GATEWAY", "message": str(exc)}},
                status=status.HTTP_502_BAD_GATEWAY,
            )
        except ProviderUnavailableError as exc:
            return Response(
                {"error": {"code": "SERVICE_UNAVAILABLE", "message": str(exc)}},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except ProviderTimeoutError as exc:
            return Response(
                {"error": {"code": "GATEWAY_TIMEOUT", "message": str(exc)}},
                status=status.HTTP_504_GATEWAY_TIMEOUT,
            )

        if idempotency_key:
            try:
                with transaction.atomic():
                    IdempotencyRecord.objects.create(
                        idempotency_key=idempotency_key,
                        request_hash=request_hash,
                        status_code=response_status,
                        response_data=result,
                    )
            except IntegrityError:
                existing = IdempotencyRecord.objects.get(
                    idempotency_key=idempotency_key
                )
                if existing.request_hash != request_hash:
                    return Response(
                        {
                            "error": {
                                "code": "IDEMPOTENCY_CONFLICT",
                                "message": (
                                    "Idempotency-Key was already used with a "
                                    "different request payload."
                                ),
                            }
                        },
                        status=status.HTTP_409_CONFLICT,
                    )
                return Response(existing.response_data, status=existing.status_code)

        return Response(result, status=response_status)


class RoutePlanDetailView(APIView):
    def get(self, request, plan_id: int):
        plan = RoutePlanCache.objects.filter(id=plan_id).first()
        if plan is None:
            return Response(
                {"error": {"code": "NOT_FOUND", "message": "Route plan not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(plan.response_data, status=status.HTTP_200_OK)


class HealthCheckView(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        return Response({"status": "ok", "database": "connected"}, status=status.HTTP_200_OK)
