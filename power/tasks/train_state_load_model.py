"""
Backward-compatible Celery task wrapper.

`train_state_load_model_task` is kept as an alias so that any existing
Celery beat schedules, API calls, or admin triggers that reference this
task name continue to work without modification.

Actual training logic lives in train_xgb_model_task.
"""

from celery import shared_task

from power.ml.trainy.train_state_load_model import train_state_load_model
from power.models.state import State
from core.utils.logger import get_logger
from power.utils.redis import RedisLock


@shared_task(
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=60,
    max_retries=3,
    soft_time_limit=3600,
    time_limit=7200,
)
def train_state_load_model_task(self, state_code: str):
    """
    [Backward-compat] Celery task to train the XGBoost model for a state.
    Prefer using `train_xgb_model_task` in new code.
    """
    state = State.get_by_code(state_code)
    logger = get_logger(f"TRAIN-TASK-{state.code}")

    lock = RedisLock(key=f"xgb_train_lock_{state.code}")

    if not lock.acquire():
        logger.warning("XGBoost training already running for state=%s", state.code)
        return f"XGBoost training already running for {state.code}"

    try:
        logger.info("Starting XGBoost training for state=%s", state.code)
        train_state_load_model(state)
        logger.info("XGBoost training finished for state=%s", state.code)
        return f"XGBoost training completed for {state.code}"

    except Exception as exc:
        logger.exception("XGBoost training failed for state=%s", state.code)
        raise exc

    finally:
        lock.release()
