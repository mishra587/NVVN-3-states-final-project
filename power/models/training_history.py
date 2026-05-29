from django.db import models
from django.utils import timezone
from .base import BaseModel
from .state import State

# Class-based choices for category
class Category(models.TextChoices):
    TREE_BASED = 'tree', 'Tree Based (XGBoost, LightGBM)'
    STATISTICAL = 'statistical', 'Statistical (Prophet, ARIMA)'
    NEURAL = 'neural', 'Neural Network (LSTM, Transformer)'
    ENSEMBLE = 'ensemble', 'Ensemble (Voting, Stacking)'
    LINEAR = 'linear', 'Linear (Linear Regression, Ridge)'

# 🔥 ModelType is now an Enum, not a Model!
class ModelType(models.TextChoices):
    XGBOOST = 'xgboost', 'XGBoost Regressor'
    PROPHET = 'prophet', 'Facebook Prophet'
    LIGHTGBM = 'lightgbm', 'LightGBM'
    ARIMA = 'arima', 'ARIMA'
    LSTM = 'lstm', 'LSTM Neural Network'
    TRANSFORMER = 'transformer', 'Transformer'
    ENSEMBLE = 'ensemble', 'Ensemble Model'

class ForecastType(models.TextChoices):
    FIVE_MIN = '5min', '5-Minute Forecast'
    FIFTEEN_MIN = '15min', '15-Minute Forecast'
    HOURLY = 'hourly', 'Hourly Forecast'
    DAILY = 'daily', 'Daily Forecast'
    WEEKLY = 'weekly', 'Weekly Forecast'
    MONTHLY = 'monthly', 'Monthly Forecast'

class TrainingStatus(models.TextChoices):
    PENDING = 'pending', 'Pending'
    TRAINING = 'training', 'Training'
    COMPLETED = 'completed', 'Completed'
    FAILED = 'failed', 'Failed'
    CANCELLED = 'cancelled', 'Cancelled'
    DEPLOYED = 'deployed', 'Deployed'

class SplitType(models.TextChoices):
    RANDOM = 'random', 'Random Split'
    TEMPORAL = 'temporal', 'Temporal Split'
    STRATIFIED = 'stratified', 'Stratified Split'
    CUSTOM = 'custom', 'Custom Split'

class TrainingHistory(BaseModel):
    """Store ML model training history"""
    
    # 🔥 FIX: Changed from ForeignKey to CharField with choices
    model_algorithm = models.CharField(
        max_length=50,
        choices=ModelType.choices,  # Using Enum choices
        db_index=True,
        help_text="Algorithm type (XGBoost, Prophet, etc.)"
    )
    
    # Forecast type
    forecast_type = models.CharField(
        max_length=20,
        choices=ForecastType.choices,
        default=ForecastType.FIVE_MIN,
        db_index=True,
        help_text="Type of forecast"
    )
    
    # State (region is in State model!)
    state = models.ForeignKey(
        State,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        db_index=True,
        help_text="State for state-specific models (null = global)"
    )
    
    # Version
    version = models.CharField(
        max_length=20,
        db_index=True,
        help_text="Version number (e.g., 1.0.0, 2.1.0)"
    )
    
    # Is this version active?
    is_active = models.BooleanField(
        default=False,
        db_index=True,
        help_text="Is this model version active?"
    )
    
    # Training status
    training_status = models.CharField(
        max_length=20,
        choices=TrainingStatus.choices,
        default=TrainingStatus.PENDING,
        db_index=True,
        help_text="Current training status"
    )
    
    # Split type
    split_type = models.CharField(
        max_length=20,
        choices=SplitType.choices,
        default=SplitType.TEMPORAL,
        help_text="Type of data split used"
    )
    
    # Hyperparameters (overrides)
    hyperparameters = models.JSONField(
        default=dict,
        help_text="Hyperparameter overrides"
    )
    
    # Feature columns
    feature_columns = models.JSONField(
        default=list,
        help_text="List of feature columns"
    )
    
    target_column = models.CharField(
        max_length=50,
        default='y',
        help_text="Target column name"
    )
    
    # Profile configuration
    profile_config = models.JSONField(
        default=dict,
        help_text="Profile configuration"
    )
    
    # Lag configuration
    lags = models.JSONField(
        default=dict,
        help_text="Lag configuration"
    )
    
    # Peak hours
    peak_hours = models.JSONField(
        default=dict,
        help_text="Peak hours configuration"
    )
    
    # Sample weights
    use_sample_weights = models.BooleanField(
        default=True,
        help_text="Use sample weights?"
    )
    
    peak_weight_multiplier = models.FloatField(
        default=3.0,
        help_text="Weight multiplier for peak hours"
    )
    
    # Train-test split
    train_split = models.FloatField(
        default=0.7,
        help_text="Training data proportion"
    )
    
    validation_split = models.FloatField(
        default=0.15,
        help_text="Validation data proportion"
    )
    
    test_split = models.FloatField(
        default=0.15,
        help_text="Test data proportion"
    )
    
    # Training data info
    training_start_date = models.DateField(
        null=True,
        blank=True,
        help_text="Start date of training data"
    )
    
    training_end_date = models.DateField(
        null=True,
        blank=True,
        help_text="End date of training data"
    )
    
    training_data_points = models.IntegerField(
        null=True,
        blank=True,
        help_text="Number of data points used for training"
    )
    
    # Performance metrics
    performance_metrics = models.JSONField(
        default=dict,
        help_text="Performance metrics (MAPE, RMSE, etc.)"
    )
    
    # Training metadata
    trained_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="When was this model trained?"
    )
    
    trained_by = models.CharField(
        max_length=100,
        blank=True,
        help_text="Who trained this model?"
    )
    
    training_duration = models.FloatField(
        null=True,
        blank=True,
        help_text="Training duration in seconds"
    )
    
    # Model file path
    model_file_path = models.CharField(
        max_length=500,
        blank=True,
        help_text="Path to saved model file"
    )
    
    model_file_size = models.IntegerField(
        null=True,
        blank=True,
        help_text="Model file size in bytes"
    )
    
    # Error info
    error_message = models.TextField(
        blank=True,
        help_text="Error message if training failed"
    )
    
    error_traceback = models.TextField(
        blank=True,
        help_text="Full traceback if training failed"
    )
    
    # Notes
    notes = models.TextField(
        blank=True,
        help_text="Additional notes about this training run"
    )
    
    class Meta:
        db_table = 'training_history'
        unique_together = [
            ('model_algorithm', 'forecast_type', 'state', 'version')
        ]
        indexes = [
            models.Index(fields=['forecast_type', 'is_active']),
            models.Index(fields=['model_algorithm', 'is_active']),
            models.Index(fields=['state', 'is_active']),
            models.Index(fields=['training_status']),
            models.Index(fields=['trained_at']),
            models.Index(fields=['-created_at']),
        ]
        ordering = ['-trained_at', '-created_at']
        verbose_name = 'Training History'
        verbose_name_plural = 'Training History'
    
    def __str__(self):
        scope = self.state.code if self.state else 'GLOBAL'
        # 🔥 FIX: model_algorithm is now a string, not an object
        return f"{self.model_algorithm} - {self.forecast_type} - {scope} v{self.version} [{self.training_status}]"
    
    @property
    def region(self):
        """Get region from state"""
        return self.state.region if self.state else None
    
    @property
    def region_display(self):
        """Get region display name"""
        if self.state:
            return self.state.get_region_display()
        return "Global"
    
    @property
    def is_deployed(self):
        """Check if model is deployed"""
        return self.training_status == TrainingStatus.DEPLOYED
    
    @property
    def is_trained(self):
        """Check if model is trained"""
        return self.training_status == TrainingStatus.COMPLETED
    
    @property
    def is_failed(self):
        """Check if training failed"""
        return self.training_status == TrainingStatus.FAILED
    
    @property
    def training_success(self):
        """Was training successful?"""
        return self.training_status == TrainingStatus.COMPLETED
    
    @property
    def status_display(self):
        """Get human-readable status"""
        return self.get_training_status_display()
    
    # 🔥 REMOVED: get_all_hyperparameters - no default_hyperparameters in Enum
    
    def get_hyperparameter(self, key, default=None):
        """Get specific hyperparameter"""
        return self.hyperparameters.get(key, default)
    
    def get_profile_config(self, key, default=None):
        """Get profile configuration value"""
        return self.profile_config.get(key, default)
    
    def get_lag_config(self, key, default=None):
        """Get lag configuration value"""
        return self.lags.get(key, default)
    
    def get_split_ratios(self):
        """Get train/validation/test split ratios"""
        return {
            'train': self.train_split,
            'validation': self.validation_split,
            'test': self.test_split
        }
    
    def update_status(self, status, error=None, traceback=None):
        """Update training status"""
        self.training_status = status
        if error:
            self.error_message = error
        if traceback:
            self.error_traceback = traceback
        self.save(update_fields=['training_status', 'error_message', 'error_traceback'])
    
    def mark_started(self):
        """Mark training as started"""
        self.training_status = TrainingStatus.TRAINING
        self.save(update_fields=['training_status'])
    
    def mark_completed(self, metrics, duration, model_path=None, file_size=None):
        """Mark model as completed"""
        self.training_status = TrainingStatus.COMPLETED
        self.performance_metrics = metrics
        self.training_duration = duration
        self.trained_at = timezone.now()
        if model_path:
            self.model_file_path = model_path
        if file_size:
            self.model_file_size = file_size
        self.save()
    
    def mark_failed(self, error, traceback=None):
        """Mark model as failed"""
        self.update_status(TrainingStatus.FAILED, error, traceback)
    
    def activate(self):
        """Activate this version, deactivate others"""
        TrainingHistory.objects.filter(
            model_algorithm=self.model_algorithm,
            forecast_type=self.forecast_type,
            state=self.state
        ).update(is_active=False)
        
        self.is_active = True
        self.training_status = TrainingStatus.DEPLOYED
        self.save(update_fields=['is_active', 'training_status'])
    
    def deactivate(self):
        """Deactivate this version"""
        self.is_active = False
        self.save(update_fields=['is_active'])
    
    @classmethod
    def get_active(cls, algorithm_name, forecast_type, state_code=None):
        """Get active model configuration"""
        query = {
            'model_algorithm': algorithm_name,  # 🔥 FIX: no __name
            'forecast_type': forecast_type,
            'is_active': True
        }
        
        if state_code:
            query['state__code'] = state_code
        else:
            query['state__isnull'] = True
        
        return cls.objects.filter(**query).select_related('state').first()
    
    @classmethod
    def get_by_region(cls, region_code, forecast_type=None):
        """Get all models for states in a region"""
        query = {'state__region': region_code}
        if forecast_type:
            query['forecast_type'] = forecast_type
        
        return cls.objects.filter(**query).select_related('state')
    
    @classmethod
    def get_best_for_state(cls, forecast_type, state_code, metric='mape'):
        """Get best performing model for state"""
        return cls.objects.filter(
            forecast_type=forecast_type,
            state__code=state_code,
            training_status=TrainingStatus.COMPLETED
        ).order_by(f'performance_metrics__{metric}').first()
    
    @classmethod
    def get_best_for_region(cls, region_code, forecast_type, metric='mape'):
        """Get best performing model for region"""
        return cls.objects.filter(
            forecast_type=forecast_type,
            state__region=region_code,
            training_status=TrainingStatus.COMPLETED
        ).order_by(f'performance_metrics__{metric}').first()
    
    @classmethod
    def get_recent_training(cls, state_code=None, limit=10):
        """Get most recent training runs"""
        query = {}
        if state_code:
            query['state__code'] = state_code
        
        return cls.objects.filter(**query).order_by('-trained_at')[:limit]
    
    @classmethod
    def get_failed_trainings(cls, state_code=None):
        """Get failed training runs"""
        query = {'training_status': TrainingStatus.FAILED}
        if state_code:
            query['state__code'] = state_code
        
        return cls.objects.filter(**query).order_by('-created_at')
    
    @classmethod
    def get_stats(cls, state_code=None):
        """Get training statistics"""
        from django.db.models import Count, Avg, Q
        
        query = {}
        if state_code:
            query['state__code'] = state_code
        
        return cls.objects.filter(**query).aggregate(
            total=Count('id'),
            completed=Count('id', filter=Q(training_status=TrainingStatus.COMPLETED)),
            failed=Count('id', filter=Q(training_status=TrainingStatus.FAILED)),
            pending=Count('id', filter=Q(training_status=TrainingStatus.PENDING)),
            avg_duration=Avg('training_duration', filter=Q(training_status=TrainingStatus.COMPLETED))
        )
