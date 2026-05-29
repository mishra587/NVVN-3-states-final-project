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
def train_xgb_model_task(self, state_code: str):
    """
    Celery task to train the XGBoost (state load) model for a given state.
    Uses a Redis lock to prevent concurrent training for the same state.
    """
    from core.utils.logger import get_logger
    logger = get_logger(f"XGB-TASK-{state_code}")
    
    state = State.get_by_code(state_code)

    logger = get_logger(f"XGB-TASK-{state.code}")

    lock = RedisLock(key=f"xgb_train_lock_{state.code}")

    if not lock.acquire():
        logger.warning("XGBoost training already running for state=%s", state.code)
        return f"XGBoost training already running for {state.code}"

    try:
        logger.info("Starting XGBoost training for state=%s", state.code)
        train_state_load_model(state)
        logger.info("XGBoost training finished for state=%s", state.code)
        return f"XGBoost training completed for {state.code}"

    except ValueError as exc:
        # Expected: not enough data or data quality issue
        logger.warning("XGBoost training skipped for state=%s: %s", state.code, exc)
        return f"XGBoost training skipped for {state.code}: {exc}"

    except Exception as exc:
        logger.exception("XGBoost training failed for state=%s", state.code)
        raise exc

    finally:
        lock.release()
