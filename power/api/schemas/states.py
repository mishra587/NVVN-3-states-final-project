from ninja import Schema, Field
from typing import Optional, List
from pydantic import field_validator
from power.models.state import State
from power.utils.validators import validate_block_minutes, validate_state_status

class StateIn(Schema):
    block_minutes: Optional[int] = Field(None, description="Forecasting resolution in minutes. Supported: 5, 15.")
    status: Optional[str] = Field(None, description="System status of the state (e.g., active, inactive, maintenance).")

    @field_validator("block_minutes")
    @classmethod
    def check_block_minutes(cls, value):
        if value is not None:
            return validate_block_minutes(value)
        return value

    @field_validator("status")
    @classmethod
    def check_status(cls, value):
        if value is not None:
            return validate_state_status(value)
        return value


class StateOut(Schema):
    id: int = Field(..., description="Unique database ID of the state.")
    code: str = Field(..., description="Unique ISO state code (e.g., DL).")
    name: str = Field(..., description="Full name of the state (e.g., Delhi).")
    region: str = Field(..., description="Region identifier (e.g., NR, WR).")
    zone: str = Field(..., description="Geographic zone.")
    block_minutes: int = Field(..., description="Current forecasting resolution configured for this state.")
    is_active: bool = Field(..., description="Master activation flag.")
    status: str = Field(..., description="Current operational status.")

class StateOptionsOut(Schema):
    block_minutes: List[int] = Field(..., description="List of valid time block durations (minutes).")
    statuses: List[str] = Field(..., description="List of valid operational statuses.")
