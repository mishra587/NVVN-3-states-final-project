# -*- coding: utf-8 -*-
"""Nightly dispatcher for automatic model training and prediction.

- For every ACTIVE state that has at least one valid ``HistoricalData`` record,
  both XGBoost and Prophet training tasks are triggered.
- After **both** training tasks complete successfully, a forecast is generated
  using the existing ``build_term_ahead_forecast_response`` utility and persisted
  via ``save_prediction_history``.
- Failures for a particular state do **not** prevent other states from being
  processed.
- This file adds **no** schema changes and re‑uses all existing services, models
  and task definitions.
"""

import logging
from celery import shared_task, chord
from django.utils import timezone
from power.models.state import State
from power.tasks.train_xgb_model_task import train_xgb_model_task
from power.tasks.train_state_prophet_model_task import train_state_prophet_task
from power.services.prediction_history import save_prediction_history
from power.utils.forecast import build_term_ahead_forecast_response

logger = logging.getLogger(__name__)


@shared_task(name="power.tasks.nightly_dispatcher.prediction_callback_task")
def prediction_callback_task(training_results, state_code: str):
    """Create and persist a forecast for *state_code*.

    This runs after both XGBoost and Prophet training tasks complete successfully.
    """
    logger.info("Nightly training callback started for state %s. Header results: %s", state_code, training_results)

    state = State.get_by_code(state_code)
    if not state:
        logger.error("State not found for prediction: %s", state_code)
        return None

    # Resolve date: timezone.now().date() represents "today"
    today = timezone.now().date()
    logger.info("Generating nightly forecast for state=%s, date=%s", state.code, today)

    try:
        # Generate the forecast for today using the newly trained model
        forecast = build_term_ahead_forecast_response(state=state, forecast_date=today)
        logger.info("Successfully generated nightly forecast for state=%s, date=%s", state.code, today)

        # Persist using the existing helper (idempotent upsert)
        prediction_obj = save_prediction_history(
            state=state,
            forecast_date=today,
            prediction_json=forecast,
            predicted_by="nightly_dispatcher",
        )
        logger.info("Successfully saved nightly prediction for state=%s, date=%s, ID=%s", 
                    state.code, today, getattr(prediction_obj, 'id', None))
        return f"Nightly forecast saved for {state.code}"
    except Exception as exc:
        logger.exception("Failed to generate or save nightly forecast for state=%s: %s", state.code, exc)
        raise exc


@shared_task(name="power.tasks.nightly_dispatcher.dispatch_nightly")
def dispatch_nightly():
    """Central dispatcher run daily via ``CELERY_BEAT_SCHEDULE``.

    * Finds all active states that have at least one valid ``HistoricalData`` row.
    * For each state launches a **Chord**: two training tasks (XGBoost & Prophet)
      execute in parallel, and when both succeed the prediction task runs.
    * Errors inside a single state's chain are logged; they do not affect other
      states because each chain is independent.
    """
    logger.info("Nightly dispatcher started")

    # Gather eligible states (active + having load data)
    eligible_qs = State.get_active_states().filter(is_active=True)
    eligible_codes = [s.code for s in eligible_qs if s.has_valid_load_data()]

    if not eligible_codes:
        logger.info("No eligible states with valid load data – nothing to process")
        return "no-eligible-states"

    logger.info("Dispatching nightly jobs for %d states: %s", len(eligible_codes), eligible_codes)

    # Build and trigger a Chord per state
    dispatched_ids = []
    for code in eligible_codes:
        logger.info("Queueing XGBoost & Prophet training + prediction chord for state %s", code)
        # Both training tasks run in parallel; on success, trigger prediction_callback_task.
        training_tasks = [train_xgb_model_task.s(code), train_state_prophet_task.s(code)]
        job = chord(training_tasks, prediction_callback_task.s(code))
        res = job.apply_async()
        dispatched_ids.append(res.id)
        logger.info("Dispatched nightly training & prediction chord for state %s, Task ID: %s", code, res.id)

    logger.info("Submitted %d nightly chords to Celery", len(dispatched_ids))
    return dispatched_ids
