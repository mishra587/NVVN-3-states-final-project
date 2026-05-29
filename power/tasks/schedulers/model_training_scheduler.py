import os

from django.db.models.signals import post_migrate
from django.dispatch import receiver

from core.utils.logger import get_logger


logger = get_logger("TRAIN-SIGNAL")


@receiver(post_migrate)
def setup_state_load_model_training_task(sender, **kwargs):
    if sender.name != "power":
        return

    if os.getenv("ENABLE_AUTO_MODEL_TRAINING", "False") != "True":
        logger.info("Automatic model-training scheduler disabled")
        return

    logger.warning(
        "Automatic model-training scheduler is enabled via environment variable, "
        "but no default periodic task is created. Trigger training explicitly from API or deploy your own scheduler."
    )
