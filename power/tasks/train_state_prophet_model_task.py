from celery import shared_task
from power.ml.trainy.train_prophet_model import train_state_prophet_model
from power.models.state import State
from core.utils.logger import get_logger
from power.utils.redis import RedisLock


@shared_task( bind=True, autoretry_for=(Exception,), retry_backoff=60, max_retries=3, soft_time_limit=3600, time_limit=7200 )
def train_state_prophet_task(self, state_code: str):

    state = State.get_by_code(state_code)
    logger = get_logger(f"PROPHET-TASK-{state.code}")

    lock = RedisLock(key=f"prophet_train_lock_{state.code}")

    if not lock.acquire():
        logger.warning(f"Prophet training already running for state={state.code}")
        return f"Prophet training already running for {state.code}"

    try:
        logger.info(f"Starting Prophet training for state={state.code}")

        train_state_prophet_model(state)

        logger.info(f"Prophet training finished for state={state.code}")

        return f"Prophet training completed for {state.code}"

    except ValueError as exc:
        # Expected: not enough data or data quality issue
        logger.warning("Prophet training skipped for state=%s: %s", state.code, exc)
        return f"Prophet training skipped for {state.code}: {exc}"

    except Exception as e:
        logger.exception(f"Prophet training failed for state={state.code}")
        raise e

    finally:
        lock.release()
