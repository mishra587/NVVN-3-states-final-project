"""
Task modules for the power app.

Available Celery tasks:
  - train_xgb_model_task          → XGBoost (state load) model training
  - train_state_prophet_task      → Prophet model training
  - fetch_merit_state_current_task
  - fetch_all_states_current_task
  - save_daily_forecast_all_states
"""

from power.tasks.train_xgb_model_task import train_xgb_model_task
from power.tasks.train_state_prophet_model_task import train_state_prophet_task
from power.tasks.meritindia_tasks import (
    fetch_all_states_current_task,
    fetch_merit_state_current_task,
)
from power.tasks.forecast_tasks import save_daily_forecast_all_states
from power.tasks.nightly_dispatcher import dispatch_nightly, prediction_callback_task

__all__ = [
    "train_xgb_model_task",
    "train_state_prophet_task",
    "fetch_all_states_current_task",
    "fetch_merit_state_current_task",
    "save_daily_forecast_all_states",
    "dispatch_nightly",
    "prediction_callback_task",
]

import logging
logger = logging.getLogger(__name__)
logger.debug("Power tasks loaded: %s", __all__)
