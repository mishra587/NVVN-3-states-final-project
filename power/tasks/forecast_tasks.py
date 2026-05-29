from celery import shared_task
from django.utils import timezone
from power.services.state import get_states
from power.utils.forecast import build_term_ahead_forecast_response
from power.services.prediction_history import save_prediction_history
from power.models.prediction_history import PredictionHistory
from power.models.training_history import TrainingHistory
from datetime import timedelta
import logging
import os



logger = logging.getLogger(__name__)




@shared_task(name="power.tasks.forecast_tasks.save_daily_forecast_all_states")
def save_daily_forecast_all_states():
    """
    Task to save the current day's forecast for all active states.
    Runs daily at 23:59. Also cleans up old history.
    """
    today = timezone.now().date()
    active_states = get_states(active_only=True)
    
    logger.info("Starting daily forecast save for %d states", active_states.count())
    
    for state in active_states:
        try:
            logger.info("Saving daily forecast for %s (%s)", state.name, state.code)
            
            # Generate the forecast for today
            forecast_data = build_term_ahead_forecast_response(state=state, forecast_date=today)
            
            # Save it to history
            save_prediction_history(
                state=state,
                forecast_date=today,
                prediction_json=forecast_data,
                predicted_by="system_daily_cron"
            )
            
            logger.info("Successfully saved forecast for %s", state.code)
        except Exception as exc:
            logger.error("Failed to save daily forecast for %s: %s", state.code, exc, exc_info=True)

    logger.info("Daily forecast save task completed")

    # Cleanup Prediction History: Remove records older than 1 year
    try:
        one_year_ago = today - timedelta(days=365)
        deleted_count, _ = PredictionHistory.objects.filter(date__lt=one_year_ago).delete()
        if deleted_count > 0:
            logger.info("Cleanup completed: Removed %d old prediction history records", deleted_count)
    except Exception as exc:
        logger.error("Failed to cleanup old prediction history: %s", exc)

    # Cleanup Training History: Remove records older than 3 months (90 days)
    # We keep active models regardless of age
    try:
        three_months_ago = today - timedelta(days=90)
        old_trainings = TrainingHistory.objects.filter(created_at__lt=three_months_ago, is_active=False)
        
        deleted_files = 0
        for training in old_trainings:
            if training.model_file_path and os.path.exists(training.model_file_path):
                try:
                    os.remove(training.model_file_path)
                    deleted_files += 1
                except Exception as e:
                    logger.error("Failed to delete model file %s: %s", training.model_file_path, e)
        
        deleted_history_count, _ = old_trainings.delete()
        if deleted_history_count > 0:
            logger.info("Cleanup completed: Removed %d training history records and %d model files", deleted_history_count, deleted_files)
    except Exception as exc:
        logger.error("Failed to cleanup old training history: %s", exc)
