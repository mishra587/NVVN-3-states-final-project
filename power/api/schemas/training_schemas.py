from core.schemas.base import *
from pydantic import field_validator, Field
from power.utils.validators import validate_state_code

class BaseResponse(Schema):
    success: bool = Field(..., description="True if the operation was successful.")
    message: Optional[str] = Field(None, description="Detailed status or error message.")

class StateInfo(Schema):
    code: str = Field(..., description="ISO code of the state.")
    name: str = Field(..., description="Full name of the state.")
    region: str = Field(..., description="Region code (e.g., NR, WR).")
    zone: str = Field(..., description="Geographic zone.")

    @field_validator("code")
    @classmethod
    def validate_code(cls, v: str) -> str:
        return validate_state_code(v)

class TrainAllData(Schema):
    total_states: int = Field(..., description="Total number of states for which training was initiated.")
    results: Optional[Dict[str, Any]] = Field(None, description="Detailed breakdown of training dispatch status per state.")

class TrainAllResponse(BaseResponse):
    data: TrainAllData = Field(..., description="Payload containing summary of the training dispatch.")

class TrainStateData(Schema):
    state_code: str = Field(..., description="The state code for which models are being trained.")
    results: Dict[str, Any] = Field(..., description="Dispatch results for each specific model type (XGBoost/Prophet).")

    @field_validator("state_code")
    @classmethod
    def validate_state(cls, v: str) -> str:
        return validate_state_code(v)

class TrainStateResponse(BaseResponse):
    data: TrainStateData = Field(..., description="Payload containing state-specific training dispatch info.")

class TrainingSummaryData(Schema):
    total_states: int = Field(..., description="Total count of active states in the system.")

class TrainingSummaryResponse(BaseResponse):
    data: TrainingSummaryData = Field(..., description="System-wide training summary.")

class TrainSingleModelData(Schema):
    state_code: str = Field(..., description="The state code.")
    models: List[str] = Field(..., description="List of model identifiers that were dispatched.")

    @field_validator("state_code")
    @classmethod
    def validate_state(cls, v: str) -> str:
        return validate_state_code(v)

class TrainSingleModelResponse(BaseResponse):
    data: TrainSingleModelData = Field(..., description="Payload for single model training request.")

class TrainingStatusData(Schema):
    state_code: str = Field(..., description="State code.")
    last_trained_load_model: Optional[datetime] = Field(None, description="Last successful training time for XGBoost model.")
    last_trained_daily: Optional[datetime] = Field(None, description="Last successful training time for Prophet model.")
    models: Dict[str, str] = Field(..., description="Current status of each model (e.g., completed, training, failed).")

    @field_validator("state_code")
    @classmethod
    def validate_state(cls, v: str) -> str:
        return validate_state_code(v)

class TrainingStatusResponse(BaseResponse):
    data: TrainingStatusData = Field(..., description="Detailed status of all models for a specific state.")

class QueueInfo(Schema):
    active_tasks: int = Field(..., description="Number of tasks currently running in the worker.")
    scheduled_tasks: int = Field(..., description="Number of tasks scheduled to run in the future.")
    reserved_tasks: int = Field(..., description="Number of tasks picked up by workers but not yet started.")

class QueueStatusResponse(BaseResponse):
    data: QueueInfo = Field(..., description="Real-time Celery queue status metrics.")
