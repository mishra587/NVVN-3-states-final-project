import joblib
import io
import os
from django.utils import timezone
from django.conf import settings
from power.models import TrainingHistory, State, ModelType
from power.models.training_history import TrainingStatus
from core.utils.logger import get_logger




logger = get_logger(__name__)






def _get_model_type_value(model_type):
    """Safely get value from TextChoices or string"""
    if hasattr(model_type, "value"):
        return model_type.value
    return str(model_type)






def save_model(
    state: State,
    model_type: ModelType,
    model,
    forecast_type: str = "5min",
    metrics: dict = None,
    feature_columns: list = None,
    hyperparameters: dict = None,
    trained_by: str = None
) -> TrainingHistory:

    try:
        model_type_value = _get_model_type_value(model_type)

        # Generate version
        version = timezone.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{state.code}_{model_type_value}_{version}.pkl"

        # Serialize model
        model_bytes = io.BytesIO()
        joblib.dump(model, model_bytes)
        model_bytes.seek(0)

        # Create DB record
        training = TrainingHistory.objects.create(
            model_algorithm=model_type_value,
            forecast_type=forecast_type,
            state=state,
            version=version,
            training_status=TrainingStatus.COMPLETED,
            trained_at=timezone.now(),
            trained_by=trained_by or "system",
            performance_metrics=metrics or {},
            feature_columns=feature_columns or [],
            hyperparameters=hyperparameters or {},
            is_active=True
        )

        # Save model file
        model_dir = os.path.join(settings.MEDIA_ROOT, "trained_models")
        os.makedirs(model_dir, exist_ok=True)

        file_path = os.path.join(model_dir, filename)

        with open(file_path, "wb") as f:
            f.write(model_bytes.read())

        training.model_file_path = file_path
        training.model_file_size = os.path.getsize(file_path)
        training.save(update_fields=["model_file_path", "model_file_size"])

        # Deactivate old models
        deactivated = TrainingHistory.objects.filter(
            model_algorithm=model_type_value,
            forecast_type=forecast_type,
            state=state,
            is_active=True
        ).exclude(id=training.id).update(is_active=False)

        logger.info(f"Model saved: {state.code}/{model_type_value} v{version}")
        logger.info(f"Deactivated {deactivated} old models")

        return training

    except Exception as e:
        logger.error(f"Error saving model: {str(e)}", exc_info=True)
        raise






from functools import lru_cache

@lru_cache(maxsize=128)
def _load_model_from_disk(file_path: str):
    logger.info(f"Loading model into memory cache from: {file_path}")
    return joblib.load(file_path)

def load_model(
    state: State,
    model_type: ModelType,
    version: str = None,
    forecast_type: str = "5min",
):

    try:
        model_type_value = _get_model_type_value(model_type)

        if version:
            training = TrainingHistory.objects.get(
                model_algorithm=model_type_value,
                forecast_type=forecast_type,
                state=state,
                version=version,
                training_status=TrainingStatus.COMPLETED
            )

            logger.info(f"Loading specific version: {version}")

        else:
            training = TrainingHistory.objects.filter(
                model_algorithm=model_type_value,
                forecast_type=forecast_type,
                state=state,
                is_active=True,
                training_status=TrainingStatus.COMPLETED
            ).first()

            if not training:
                logger.warning(f"No active model found for {state.code}/{model_type_value}")
                return None

            logger.info(f"Loading active model v{training.version}")

        # Load model
        model = None
        if hasattr(training, "model_file") and training.model_file:
            model = _load_model_from_disk(training.model_file.path)

        elif training.model_file_path and os.path.exists(training.model_file_path):
            model = _load_model_from_disk(training.model_file_path)

        else:
            logger.error(f"Model file not found for {state.code}/{model_type_value}")
            return None

        logger.info(f"Model loaded: {state.code}/{model_type_value}")
        logger.info(f"Version: {training.version}")

        return model

    except TrainingHistory.DoesNotExist:
        logger.error(f"Training not found: {state.code}/{model_type_value} v{version}")
        return None

    except Exception as e:
        logger.error(f"Error loading model: {str(e)}", exc_info=True)
        return None








def get_active_model_info(
    state: State,
    model_type: ModelType,
    forecast_type: str = "5min",
) -> dict:

    try:
        model_type_value = _get_model_type_value(model_type)

        training = TrainingHistory.objects.filter(
            model_algorithm=model_type_value,
            forecast_type=forecast_type,
            state=state,
            is_active=True,
            training_status=TrainingStatus.COMPLETED
        ).first()

        if not training:
            return None

        return {
            "version": training.version,
            "trained_at": training.trained_at.isoformat() if training.trained_at else None,
            "metrics": training.performance_metrics,
            "feature_columns": training.feature_columns,
            "hyperparameters": training.hyperparameters,
            "trained_by": training.trained_by,
            "model_type": model_type_value,
            "state": training.state.code
        }

    except Exception as e:
        logger.error(f"Error getting model info: {str(e)}", exc_info=True)
        return None







def list_training_history(state: State = None, model_type: ModelType = None, limit: int = 20) -> list:

    try:
        query = {}

        if state:
            query["state__code"] = state.code

        if model_type:
            query["model_algorithm"] = _get_model_type_value(model_type)

        trainings = TrainingHistory.objects.filter(**query).order_by("-trained_at")[:limit]

        result = []

        for t in trainings:
            result.append({
                "id": t.id,
                "state": t.state.code if t.state else "GLOBAL",
                "model_type": t.model_algorithm,
                "version": t.version,
                "status": t.get_training_status_display(),
                "trained_at": t.trained_at.isoformat() if t.trained_at else None,
                "is_active": t.is_active,
                "metrics": t.performance_metrics,
                "error": t.error_message if t.training_status == TrainingStatus.FAILED else None
            })

        return result

    except Exception as e:
        logger.error(f"Error listing training history: {str(e)}", exc_info=True)
        return []
