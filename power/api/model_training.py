from ninja import Router, Query
from core.schemas.base import API_ERROR_CODES, ErrorResponse
from power.api.schemas.training_schemas import (
    QueueInfo,
    QueueStatusResponse,
    StateInfo,
    TrainAllData,
    TrainAllResponse,
    TrainSingleModelData,
    TrainSingleModelResponse,
    TrainStateData,
    TrainStateResponse,
    TrainingStatusData,
    TrainingStatusResponse,
    TrainingSummaryData,
    TrainingSummaryResponse,
)
from power.models import State
from power.utils.backgroundwork import (
    get_state_training_status,
    get_training_summary,
    train_all_models as dispatch_all_model_training,
    train_single_state_load_model,
    train_state_models,
)
from core.utils.logger import get_logger
from accounts.permissions import admin_required, access_valid_required, state_access_required

router = Router(tags=["Model Training"])
logger = get_logger(__name__)
ERROR_RESPONSES = {API_ERROR_CODES: ErrorResponse, 500: ErrorResponse}


@router.post(
    "/run-all", 
    response={200: TrainAllResponse, **ERROR_RESPONSES},
    summary="Trigger Global Model Training",
    description="""
    Dispatches asynchronous training tasks for all active states in the system.
    - **Queue**: Tasks are sent to the Celery 'training' queue.
    - **Note**: This may take significant time depending on the number of states.
    """
)
@admin_required
def train_all_models(request):
    try:
        result = dispatch_all_model_training()
        return TrainAllResponse(
            success=True,
            message="Model training initiated for all states",
            data=TrainAllData(
                total_states=result["total_states"],
                results=result.get("results"),
            ),
        )
    except Exception as exc:
        logger.error("Failed to train all models: %s", exc)
        return TrainAllResponse(
            success=False,
            message=f"Training failed: {exc}",
            data=TrainAllData(total_states=0),
        )


@router.post(
    "/run/{state_code}", 
    response={200: TrainStateResponse, **ERROR_RESPONSES},
    summary="Train All Models for a State",
    description="""
    Starts the training process for both XGBoost (Short-Term) and Prophet (Long-Term) models for a specific state.
    - **Input**: Requires a valid ISO state code.
    - **Logic**: Overwrites any existing pending training tasks for this state.
    """
)
@admin_required
def train_models_for_state(request, state_code: str):
    try:
        result = train_state_models(state_code)
        return TrainStateResponse(
            success=True,
            message=f"Model training initiated for state {state_code}",
            data=TrainStateData(
                state_code=result["state_code"],
                results=result["results"],
            ),
        )
    except ValueError as exc:
        logger.error("State not found: %s", state_code)
        return TrainStateResponse(
            success=False,
            message=str(exc),
            data=TrainStateData(
                state_code=state_code,
                results={},
            ),
        )
    except Exception as exc:
        logger.error("Error training models for %s: %s", state_code, exc)
        return TrainStateResponse(
            success=False,
            message=f"Failed to train models: {exc}",
            data=TrainStateData(
                state_code=state_code,
                results={},
            ),
        )


@router.get(
    "/summary", 
    response={200: TrainingSummaryResponse, **ERROR_RESPONSES},
    summary="Get System Training Statistics",
    description="""
    Returns a high-level overview of the model training status across all states.
    - **Details**: Shows total counts and current health of the training pipeline.
    """
)
def training_summary(request):
    try:
        summary = get_training_summary()
        return TrainingSummaryResponse(
            success=True,
            data=TrainingSummaryData(
                total_states=summary["total_states"],
            ),
        )
    except Exception as exc:
        logger.error("Failed to get training summary: %s", exc)
        return TrainingSummaryResponse(
            success=False,
            message=f"Failed to get summary: {exc}",
            data=TrainingSummaryData(total_states=0),
        )


@router.post(
    "/run-load/{state_code}", 
    response={200: TrainSingleModelResponse, **ERROR_RESPONSES},
    summary="Train XGBoost Load Model Only",
    description="""
    Triggers training only for the short-term load model (XGBoost) for the given state.
    - **Queue**: Dispatched to the default/training queue.
    """
)
@admin_required
def train_state_load_model(request, state_code: str):
    try:
        state = State.objects.filter(code=state_code, status="active").first()
        if not state:
            return TrainSingleModelResponse(
                success=False,
                message=f"State {state_code} not found or inactive",
                data=TrainSingleModelData(
                    state_code=state_code,
                    models=[],
                ),
            )

        result = train_single_state_load_model(state.code)
        return TrainSingleModelResponse(
            success=True,
            message=f"Models training initiated for {state_code}",
            data=TrainSingleModelData(
                state_code=state.code,
                models=result.get("models", []),
            ),
        )
    except Exception as exc:
        logger.error("Failed to train models for %s: %s", state_code, exc)
        return TrainSingleModelResponse(
            success=False,
            message=f"Training failed: {exc}",
            data=TrainSingleModelData(
                state_code=state_code,
                models=[],
            ),
        )


@router.get(
    "/status/{state_code}", 
    response={200: TrainingStatusResponse, **ERROR_RESPONSES},
    summary="Check State Training Status",
    description="""
    Provides real-time status of all models assigned to a specific state.
    - **Indicators**: Shows if models are 'completed', 'training', or 'failed'.
    - **History**: Includes the last successful training timestamp for each model type.
    """
)
@state_access_required()
def training_status(request, state_code: str):
    try:
        status = get_state_training_status(state_code)
        return TrainingStatusResponse(
            success=True,
            data=TrainingStatusData(
                state_code=status["state_code"],
                last_trained_load_model=status["last_trained"].get("xgboost"),
                last_trained_daily=status["last_trained"].get("prophet"),
                models=status["model_status"],
            ),
        )
    except Exception as exc:
        logger.error("Failed to get training status: %s", exc)
        return TrainingStatusResponse(
            success=False,
            message=f"Failed to get status: {exc}",
            data=TrainingStatusData(
                state_code=state_code,
                models={},
              ),
        )


@router.get(
    "/queue", 
    response={200: QueueStatusResponse, **ERROR_RESPONSES},
    summary="Monitor Celery Queue Health",
    description="""
    Fetches worker statistics directly from the Celery broker.
    - **Active**: Tasks currently being processed.
    - **Scheduled**: Tasks waiting for their execution time.
    - **Reserved**: Tasks fetched by workers but not yet started.
    """
)
def queue_status(request):
    try:
        from power.utils.celery_info import get_celery_queue_status
        data = get_celery_queue_status()
        return QueueStatusResponse(
            success=True,
            data=QueueInfo(**data),
        )
    except Exception as exc:
        logger.error("Failed to get queue status: %s", exc)
        return QueueStatusResponse(
            success=False,
            message=f"Failed to get queue status: {exc}",
            data=QueueInfo(active_tasks=0, scheduled_tasks=0, reserved_tasks=0),
        )
