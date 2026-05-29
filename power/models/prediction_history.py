from django.db import models, transaction
from power.models.base import BaseModel
from power.models.state import State
from power.models.training_history import TrainingHistory





class PredictionHistory(BaseModel):

    state = models.ForeignKey(State, on_delete=models.CASCADE)
    date = models.DateField()

    prediction_data = models.JSONField(
        help_text="Full prediction response including points, summary, etc."
    )

    average_load_mw = models.FloatField(null=True, blank=True)
    peak_load_mw = models.FloatField(null=True, blank=True)

    model_config = models.ForeignKey(
        TrainingHistory,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    model_version = models.CharField(max_length=20, blank=True)
    predicted_by = models.CharField(max_length=100, blank=True)

    predicted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "prediction_history"
        ordering = ["-date", "state"]

        constraints = [
            models.UniqueConstraint(
                fields=["state", "date"],
                name="unique_state_prediction_per_day"
            )
        ]

        indexes = [
            models.Index(fields=["state", "date"]),
            models.Index(fields=["date"]),
        ]

    def __str__(self):
        avg = self.average_load_mw or 0
        return f"{self.state.code} | {self.date} | {avg:.2f} MW"

    @classmethod
    def upsert_prediction(
        cls,
        state,
        forecast_date,
        prediction_json,
        predicted_by="system",
        model_version="v1",
        model_config=None
    ):
        if not state:
            raise ValueError("State is required")

        if not forecast_date:
            raise ValueError("Forecast date is required")

        if not prediction_json or not isinstance(prediction_json, dict):
            raise ValueError("prediction_json must be a valid dictionary")

        # Add logging for upsert operation
        import logging
        logger = logging.getLogger('prediction_history')
        logger.info('Attempting upsert for state=%s date=%s', getattr(state, 'code', None), forecast_date)
        try:
            with transaction.atomic():
                obj, _ = cls.objects.update_or_create(
                    state=state,
                    date=forecast_date,
                    defaults={
                        "prediction_data": prediction_json,
                        "average_load_mw": float(prediction_json.get("average_load_mw", 0) or 0),
                        "peak_load_mw": float(prediction_json.get("peak_load_mw", 0) or 0),
                        "predicted_by": predicted_by,
                        "model_version": model_version,
                        "model_config": model_config
                    }
                )
            logger.info('Upsert successful, id=%s', getattr(obj, 'id', None))
            return obj
        except Exception as e:
            logger.error('Upsert failed: %s', str(e))
            raise ValueError(f"Failed to save prediction: {str(e)}")

    @classmethod
    def get_prediction_response(cls, state, date):
        obj = (
            cls.objects
            .filter(state=state, date=date)
            .only("prediction_data")
            .first()
        )
        return obj.prediction_data if obj and obj.prediction_data else None
