import logging
from typing import Any, Sequence

from django.conf import settings
from django.http import Http404
from ninja import NinjaAPI
from ninja.errors import (
    AuthenticationError,
    AuthorizationError,
    HttpError,
    ValidationError,
    ValidationErrorContext,
)
from ninja.responses import Response
from power.api.model_training import router as model_training_router
from power.api.forecasts import router as forecast_router
from power.api.states import router as states_router
from accounts.api import auth_router, admin_router
from accounts.auth import JWTAuth
from power.health import get_system_health
from core.schemas.base import ErrorResponse, HealthCheckResponse

logger = logging.getLogger(__name__)


def _format_error_field(source: Any, raw_location: Sequence[Any]) -> str:
    source_name = str(source)
    parts = [str(part) for part in raw_location]

    if parts and parts[0] == source_name:
        parts = parts[1:]

    if source_name == "body" and parts and parts[0] in {"data", "payload", "body"}:
        parts = parts[1:]

    if source_name == "body":
        return ".".join(parts) if parts else source_name
    else:
        return ".".join([source_name, *parts]) if parts else source_name


def _normalize_validation_error(error: dict[str, Any]) -> dict[str, str]:
    if {"field", "message", "code"}.issubset(error):
        return {
            "field": str(error["field"]),
            "message": str(error["message"]),
            "code": str(error["code"]),
        }

    location = error.get("loc") or ()
    source = location[0] if location else "body"
    ctx = error.get("ctx") or {}
    raw_message = ctx.get("error")
    if isinstance(raw_message, Exception):
        raw_message = str(raw_message)

    return {
        "field": _format_error_field(source, location[1:]),
        "message": str(raw_message or error.get("msg") or "Invalid input"),
        "code": str(error.get("type") or "validation_error"),
    }


class ForecastNinjaAPI(NinjaAPI):
    def validation_error_from_error_contexts(
        self, error_contexts: list[ValidationErrorContext]
    ) -> ValidationError:
        errors: list[dict[str, str]] = []

        for context in error_contexts:
            model = context.model
            source = getattr(model, "__ninja_param_source__", "body")
            flatten_map = getattr(model, "__ninja_flatten_map_reverse__", {})

            for error in context.pydantic_validation_error.errors(include_url=False):
                location = flatten_map.get(error["loc"], error["loc"])
                ctx = error.get("ctx") or {}
                raw_message = ctx.get("error")
                if isinstance(raw_message, Exception):
                    raw_message = str(raw_message)

                errors.append(
                    {
                        "field": _format_error_field(source, location),
                        "message": str(raw_message or error.get("msg") or "Invalid input"),
                        "code": str(error.get("type") or "validation_error"),
                    }
                )

        return ValidationError(errors)


api = ForecastNinjaAPI(
    title="Power Forecasting API",
    version="1.0.0",
)


@api.exception_handler(ValidationError)
def handle_validation_error(request, exc: ValidationError):
    raw_errors = exc.errors() if callable(getattr(exc, "errors", None)) else getattr(exc, "errors", [])
    errors = [_normalize_validation_error(error) for error in raw_errors]
    return api.create_response(
        request,
        {
            "message": "Validation failed",
            "errors": errors,
        },
        status=400,
    )


@api.exception_handler(HttpError)
def handle_http_error(request, exc: HttpError):
    return api.create_response(request, {"message": exc.message}, status=exc.status_code)


@api.exception_handler(AuthenticationError)
def handle_authentication_error(request, exc: AuthenticationError):
    return api.create_response(request, {"message": str(exc) or "Unauthorized"}, status=401)


@api.exception_handler(AuthorizationError)
def handle_authorization_error(request, exc: AuthorizationError):
    return api.create_response(request, {"message": str(exc) or "Forbidden"}, status=403)


@api.exception_handler(Http404)
def handle_not_found_error(request, exc: Http404):
    message = str(exc) or "Resource not found"
    return api.create_response(request, {"message": message}, status=404)


@api.exception_handler(Exception)
def handle_unexpected_error(request, exc: Exception):
    logger.error("Unhandled API exception: %s", exc, exc_info=True)
    message = str(exc) if settings.DEBUG else "Internal server error"
    return api.create_response(request, {"message": message}, status=500)

# Public Auth Routes
api.add_router("/auth", auth_router)

# Protected Admin Routes
api.add_router("/admin", admin_router)

# Protected Power Routes
api.add_router("/training", model_training_router, tags=["Model Training"], auth=JWTAuth())
api.add_router("/forecasts", forecast_router, tags=["Forecasting"], auth=JWTAuth())
api.add_router("/states", states_router, tags=["States Management"], auth=JWTAuth())

@api.get(
    "/health", 
    response={200: HealthCheckResponse, 500: ErrorResponse, 503: HealthCheckResponse},
    tags=["System"],
    summary="Check System Health",
    description="""
    Verifies the status of critical system components.
    - **Database**: Checks if the PostgreSQL connection is active.
    - **Redis**: Verifies connectivity with the Redis broker.
    - **Note**: Returns 503 Service Unavailable if any component is disconnected.
    """
)
def health(request):
    data = get_system_health()
    status_code = 200 if data["status"] == "healthy" else 503
    return Response(data, status=status_code)
