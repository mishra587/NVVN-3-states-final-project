from typing import List
from django.shortcuts import get_object_or_404
from ninja import Router, Query
from power.models.state import State, Status
from power.api.schemas.states import StateIn, StateOut, StateOptionsOut
from core.schemas.base import API_ERROR_CODES, ErrorResponse, PaginationQuery, PaginatedResponse
from accounts.permissions import admin_required

router = Router(tags=["States Management"])
ERROR_RESPONSES = {API_ERROR_CODES: ErrorResponse, 500: ErrorResponse}

@router.get(
    "/",
    response={200: PaginatedResponse[StateOut], **ERROR_RESPONSES},
    summary="List Accessible States",
    description="""Retrieves a paginated list of states that the authenticated user is authorized to manage."""
)
def list_states(request, query: PaginationQuery = Query(...)):
    # Superusers and staff admins can see all active states
    if getattr(request.auth, "is_superuser", False) or getattr(request.auth, "is_staff", False):
        qs = State.objects.filter(is_active=True).order_by("code")
    # State users see only their assigned states (M2M relationship)
    elif getattr(request.auth, "states", None):
        qs = State.objects.filter(
            code__in=[state.code for state in request.auth.states.all()],
            is_active=True,
        ).order_by("code")
    else:
        qs = State.objects.none()

    total = qs.count()
    start = (query.page - 1) * query.page_size
    end = start + query.page_size
    results = list(qs[start:end])

    return {
        "count": total,
        "page": query.page,
        "page_size": query.page_size,
        "has_next": end < total,
        "has_previous": start > 0,
        "results": results,
    }

@router.get(
    "/options",
    response={200: StateOptionsOut, **ERROR_RESPONSES},
    summary="Get Configuration Constants",
    description="""Returns the valid configuration values available for state management.
    - **Block Minutes**: Valid time resolutions (e.g., 5-min or 15-min).
    - **Statuses**: Valid operational states (Active, Maintenance, etc.)."""
)
@admin_required
def get_state_options(request):
    return {
        "block_minutes": [5, 15],
        "statuses": [choice[0] for choice in Status.choices],
    }

@router.patch(
    "/{code}",
    response={200: StateOut, **ERROR_RESPONSES},
    summary="Update State Settings",
    description="""Allows administrators to modify the configuration of a specific state.
    - **Resolution**: Change between 5-min and 15-min forecast blocks.
    - **Status**: Toggle operational status (e.g., set to maintenance)."""
)
@admin_required
def update_state_config(request, code: str, payload: StateIn = None):
    state = get_object_or_404(State, code=code.upper())

    if payload.block_minutes is not None:
        state.block_minutes = payload.block_minutes
    if payload.status is not None:
        state.status = payload.status

    state.save()
    return state
