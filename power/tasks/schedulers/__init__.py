
"""
Scheduler modules for power app periodic tasks
"""

# Import scheduler functions
from power.tasks.schedulers.meritindia_scheduler import setup_merit_load_sync_task
from power.tasks.schedulers.model_training_scheduler import setup_state_load_model_training_task


# Define what gets exported
__all__ = [
    'setup_merit_load_sync_task',
    'setup_state_load_model_training_task'
]

# Optional: Log that schedulers are loaded
import logging
logger = logging.getLogger(__name__)
logger.debug("Power schedulers loaded: %s", __all__)
