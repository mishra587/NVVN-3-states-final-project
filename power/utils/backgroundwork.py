from ninja.errors import HttpError
from power.models import State
from core.utils.logger import get_logger

logger = get_logger(__name__)


# ------------------------------------------------------------------
# ENQUEUE BOTH MODELS (NO CACHE LOCK HERE)
# ------------------------------------------------------------------

def _enqueue_both_models(state, results: dict):
    from power.tasks.train_xgb_model_task import train_xgb_model_task
    from power.tasks.train_state_prophet_model_task import train_state_prophet_task

    state_code = state.code

    try:
        # train_xgb_model_task.delay(state_code=state_code)
        # train_state_prophet_task.delay(state_code=state_code)
        train_xgb_model_task.apply_async(
            kwargs={"state_code": state_code},
            queue="training"
        )
        train_state_prophet_task.apply_async(
            kwargs={"state_code": state_code},
            queue="training",
            countdown=60
        )

        results["enqueued"] += 1
        logger.info("Both models enqueued for state=%s", state_code)

    except Exception as exc:
        results["failed"] += 1
        logger.error("Failed to enqueue models for state=%s: %s", state_code, exc)


# ------------------------------------------------------------------
# TRAIN ALL STATES
# ------------------------------------------------------------------

def train_all_models():
    active_states = State.get_active_states()

    if not active_states.exists():
        raise HttpError(status_code=404, message="No active states found")

    results = {
        "total_states": active_states.count(),
        "enqueued": 0,
        "failed": 0,
    }

    for state in active_states:
        _enqueue_both_models(state, results)

    logger.info(
        "train_all_models: total=%d enqueued=%d failed=%d",
        results["total_states"],
        results["enqueued"],
        results["failed"],
    )

    return results


# ------------------------------------------------------------------
# TRAIN SINGLE STATE
# ------------------------------------------------------------------

def train_state_models(state_code: str):
    state = State.get_by_code(state_code.upper())

    if not state:
        raise HttpError(status_code=404, message="State not found")

    results = {
        "state_code": state_code,
        "results": {
            "enqueued": False,
            "error": None,
        },
    }

    try:
        from power.tasks.train_xgb_model_task import train_xgb_model_task
        from power.tasks.train_state_prophet_model_task import train_state_prophet_task

        train_xgb_model_task.apply_async(
            kwargs={"state_code": state_code},
            queue="training"
        )

        train_state_prophet_task.apply_async(
            kwargs={"state_code": state_code},
            queue="training",
            countdown=60
        )

        results["results"]["enqueued"] = True
        logger.info("Both models enqueued for state=%s", state_code)

    except Exception as exc:
        results["results"]["error"] = str(exc)
        logger.error("Error for state=%s: %s", state_code, exc)

    return results


# ------------------------------------------------------------------
# TRAIN REGION
# ------------------------------------------------------------------

def train_region_models(region_code: str):
    states = State.objects.filter(region=region_code, status="active")

    if not states.exists():
        raise HttpError(
            status_code=404,
            message=f"No active states in region {region_code}",
        )

    results = {
        "region": region_code,
        "total_states": states.count(),
        "enqueued": 0,
        "failed": 0,
    }

    for state in states:
        _enqueue_both_models(state, results)

    return results


# ------------------------------------------------------------------
# SUMMARY
# ------------------------------------------------------------------

def get_training_summary():
    active_states = State.objects.filter(status="active")

    return {
        "total_states": active_states.count(),
        "states": [
            {
                "code": state.code,
                "name": state.name,
                "region": state.region,
            }
            for state in active_states
        ],
    }


# ------------------------------------------------------------------
# STATUS
# ------------------------------------------------------------------

from django.core.cache import cache

def get_state_training_status(state_code: str):
    try:
        state = State.objects.get(code=state_code)
    except State.DoesNotExist:
        raise HttpError(status_code=404, message=f"State '{state_code}' not found")

    return {
        "state_code": state.code,
        "state_name": state.name,
        "model_status": {
            "xgboost": cache.get(f"model_load_{state_code}_status", "unknown"),
            "prophet": cache.get(f"model_prophet_{state_code}_status", "unknown"),
        },
        "last_trained": {
            "xgboost": cache.get(f"last_trained_xgb_{state_code}"),
            "prophet": cache.get(f"last_trained_prophet_{state_code}"),
        },
    }


# ------------------------------------------------------------------
# LEGACY WRAPPER
# ------------------------------------------------------------------

def train_single_state_load_model(state_code: str):
    return train_state_models(state_code)
