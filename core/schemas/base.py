from ninja import ModelSchema, Schema
from typing import List, Optional, Dict, Any, Generic, TypeVar
from datetime import datetime, date
from pydantic import Field

T = TypeVar("T")

class PaginationQuery(Schema):
    page: int = Field(1, ge=1, description="Current page number (starting from 1).", example=1)
    page_size: int = Field(10, ge=1, le=100, description="Number of records per page (max 100).", example=10)

class PaginatedResponse(Schema, Generic[T]):
    count: int = Field(..., description="Total count of items across all pages.", example=100)
    page: int = Field(..., description="Current page number.", example=1)
    page_size: int = Field(..., description="Items per page.", example=10)
    has_next: bool = Field(..., description="True if a next page is available.", example=True)
    has_previous: bool = Field(..., description="True if a previous page is available.", example=False)
    results: List[T] = Field(..., description="The list of items for the current page.")

class HealthServices(Schema):
    database: str = Field(..., description="Status of database connection (connected/disconnected).", example="connected")
    redis: str = Field(..., description="Status of Redis connection (connected/disconnected).", example="connected")

class HealthCheckResponse(Schema):
    status: str = Field(..., description="Overall system health status (healthy/unhealthy).", example="healthy")
    services: HealthServices = Field(..., description="Status breakdown of individual backend services.")
API_ERROR_CODES = 400

class ErrorResponse(Schema):
    code: int = Field(..., description="Error code", example=400)
    message: str = Field(..., description="Human readable error message", example="Bad request")
    details: Optional[Dict[str, Any]] = Field(None, description="Additional error details")
