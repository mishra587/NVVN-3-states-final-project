from django.contrib import admin
from django.utils.html import format_html
from django.utils import timezone
from django.db.models import Count, Avg
from django.http import HttpResponse
from django.contrib import messages
import csv

from power.models import TrainingHistory
from power.models.training_history import TrainingStatus, ModelType
from core.utils.helper import make_ist_naive



@admin.register(TrainingHistory)
class TrainingHistoryAdmin(admin.ModelAdmin):
    """Admin interface for Training History management"""

    list_display = [
        'id',
        'model_info',
        'scope_display',
        'version_display',
        'forecast_type_display',
        'training_status_badge',
        'active_status',
        'performance_short',
        'trained_at_display'
    ]

    list_filter = [
        'forecast_type',
        'training_status',
        'is_active',
        'model_algorithm',
        'split_type',
        'state',
        ('trained_at', admin.DateFieldListFilter),
    ]

    search_fields = [
        'model_algorithm',
        'state__code',
        'state__name',
        'version',
        'trained_by',
        'notes'
    ]

    date_hierarchy = 'trained_at'
    ordering = ['-trained_at', '-created_at']
    list_per_page = 50

    fieldsets = (
        ('Basic Information', {
            'fields': ('model_algorithm', 'forecast_type', 'state', 'version'),
            'classes': ('wide',)
        }),
        ('Status', {
            'fields': ('training_status', 'is_active', 'split_type'),
            'classes': ('wide',),
        }),
        ('Model Configuration', {
            'fields': ('hyperparameters', 'feature_columns', 'target_column'),
            'classes': ('collapse',),
        }),
        ('Training Configuration', {
            'fields': ('profile_config', 'lags', 'peak_hours'),
            'classes': ('collapse',),
        }),
        ('Sample Weights', {
            'fields': ('use_sample_weights', 'peak_weight_multiplier'),
            'classes': ('collapse',),
        }),
        ('Data Split', {
            'fields': ('train_split', 'validation_split', 'test_split'),
            'classes': ('collapse',),
        }),
        ('Training Data Info', {
            'fields': ('training_start_date', 'training_end_date', 'training_data_points'),
            'classes': ('collapse',),
        }),
        ('Performance', {
            'fields': ('performance_metrics', 'training_duration'),
            'classes': ('collapse',),
        }),
        ('Model File', {
            'fields': ('model_file_path', 'model_file_size'),
            'classes': ('collapse',),
        }),
        ('Error Information', {
            'fields': ('error_message', 'error_traceback'),
            'classes': ('collapse',),
        }),
        ('Metadata', {
            'fields': ('trained_at', 'trained_by', 'notes'),
            'classes': ('collapse',),
        }),
    )

    readonly_fields = [
        'created_at',
        'updated_at',
        'trained_at',
        'training_duration'
    ]

    # ------------------------------------------------
    # Display Helpers
    # ------------------------------------------------

    def model_info(self, obj):
        for value, label in ModelType.choices:
            if value == obj.model_algorithm:
                return label
        return obj.model_algorithm
    model_info.short_description = 'Model'
    model_info.admin_order_field = 'model_algorithm'

    def scope_display(self, obj):
        return obj.state.code if obj.state else 'GLOBAL'
    scope_display.short_description = 'Scope'
    scope_display.admin_order_field = 'state__code'

    def version_display(self, obj):
        return obj.version
    version_display.short_description = 'Version'
    version_display.admin_order_field = 'version'

    def forecast_type_display(self, obj):
        return obj.get_forecast_type_display()
    forecast_type_display.short_description = 'Forecast'
    forecast_type_display.admin_order_field = 'forecast_type'

    def training_status_badge(self, obj):
        status_colors = {
            TrainingStatus.COMPLETED: 'green',
            TrainingStatus.FAILED: 'red',
            TrainingStatus.TRAINING: 'blue',
            TrainingStatus.PENDING: 'orange',
            TrainingStatus.DEPLOYED: 'purple',
            TrainingStatus.CANCELLED: 'gray',
        }

        color = status_colors.get(obj.training_status, 'black')

        return format_html(
            '<b style="color:{};">{}</b>',
            color,
            obj.get_training_status_display()
        )

    training_status_badge.short_description = 'Status'
    training_status_badge.admin_order_field = 'training_status'

    def active_status(self, obj):
        return "Active" if obj.is_active else "Inactive"
    active_status.short_description = 'Active'
    active_status.admin_order_field = 'is_active'

    def performance_short(self, obj):
        if obj.performance_metrics and obj.training_status == TrainingStatus.COMPLETED:
            mape = obj.performance_metrics.get('mape')
            rmse = obj.performance_metrics.get('rmse')

            if mape:
                return f"MAPE: {mape:.2f}%"
            if rmse:
                return f"RMSE: {rmse:.2f}"

        return "-"
    performance_short.short_description = 'Performance'

    def trained_at_display(self, obj):
        if obj.trained_at:
            dt = make_ist_naive(obj.trained_at)
            return dt.strftime('%d %b %Y %H:%M') + ' IST'
        return "-"
    trained_at_display.short_description = 'Trained At'
    trained_at_display.admin_order_field = 'trained_at'

    # ------------------------------------------------
    # Actions
    # ------------------------------------------------

    actions = [
        'activate_selected',
        'deactivate_selected',
        'mark_as_completed',
        'mark_as_failed',
        'export_training_history',
        'show_statistics'
    ]

    def activate_selected(self, request, queryset):
        count = 0
        for obj in queryset:
            if obj.training_status == TrainingStatus.COMPLETED:
                obj.activate()
                count += 1

        self.message_user(request, f'{count} models activated.')
    activate_selected.short_description = "Activate selected completed models"

    def deactivate_selected(self, request, queryset):
        count = queryset.update(is_active=False)
        self.message_user(request, f'{count} models deactivated.')
    deactivate_selected.short_description = "Deactivate selected models"

    def mark_as_completed(self, request, queryset):
        count = queryset.update(
            training_status=TrainingStatus.COMPLETED,
            trained_at=timezone.now()
        )
        self.message_user(request, f'{count} marked as completed.')
    mark_as_completed.short_description = "Mark as completed"

    def mark_as_failed(self, request, queryset):
        count = queryset.update(
            training_status=TrainingStatus.FAILED,
            error_message="Manually marked as failed"
        )
        self.message_user(request, f'{count} marked as failed.')
    mark_as_failed.short_description = "Mark as failed"

    # ------------------------------------------------
    # CSV Export
    # ------------------------------------------------

    def export_training_history(self, request, queryset):

        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="training_history.csv"'

        writer = csv.writer(response)

        writer.writerow([
            'ID', 'Model', 'Scope', 'Version', 'Forecast',
            'Status', 'Active', 'MAPE', 'RMSE',
            'Trained At', 'Trained By', 'Duration (s)'
        ])

        for obj in queryset:

            mape = obj.performance_metrics.get('mape') if obj.performance_metrics else ''
            rmse = obj.performance_metrics.get('rmse') if obj.performance_metrics else ''

            model_display = obj.model_algorithm
            for value, label in ModelType.choices:
                if value == obj.model_algorithm:
                    model_display = label

            dt = make_ist_naive(obj.trained_at) if obj.trained_at else None

            writer.writerow([
                obj.id,
                model_display,
                obj.state.code if obj.state else 'GLOBAL',
                obj.version,
                obj.get_forecast_type_display(),
                obj.get_training_status_display(),
                'Yes' if obj.is_active else 'No',
                f"{mape:.2f}" if mape else '',
                f"{rmse:.2f}" if rmse else '',
                dt.strftime('%Y-%m-%d %H:%M') + ' IST' if dt else '',
                obj.trained_by or '',
                f"{obj.training_duration:.2f}" if obj.training_duration else ''
            ])

        return response

    export_training_history.short_description = "Export selected to CSV"

    # ------------------------------------------------
    # Statistics
    # ------------------------------------------------

    def show_statistics(self, request, queryset):

        total = queryset.count()
        completed = queryset.filter(training_status=TrainingStatus.COMPLETED).count()
        failed = queryset.filter(training_status=TrainingStatus.FAILED).count()
        pending = queryset.filter(training_status=TrainingStatus.PENDING).count()

        avg_duration = queryset.filter(
            training_status=TrainingStatus.COMPLETED,
            training_duration__isnull=False
        ).aggregate(Avg('training_duration'))['training_duration__avg']

        by_model = queryset.values('model_algorithm').annotate(
            count=Count('id')
        ).order_by('-count')

        msg = f"Total: {total}, Completed: {completed}, Failed: {failed}, Pending: {pending}\n"

        if avg_duration:
            msg += f"Avg Duration: {avg_duration:.2f}s\n"

        msg += "By Model:\n"

        for m in by_model[:5]:
            model_display = m['model_algorithm']
            for value, label in ModelType.choices:
                if value == m['model_algorithm']:
                    model_display = label

            msg += f"{model_display}: {m['count']}\n"

        messages.info(request, msg)

    show_statistics.short_description = "Show statistics"

    # ------------------------------------------------
    # Save Hook
    # ------------------------------------------------

    def save_model(self, request, obj, form, change):
        if not change and not obj.trained_by:
            obj.trained_by = request.user.email
        super().save_model(request, obj, form, change)


# ------------------------------------------------
# Inline (Optional for State Admin)
# ------------------------------------------------

class TrainingHistoryInline(admin.TabularInline):

    model = TrainingHistory
    extra = 0
    fields = [
        'model_algorithm',
        'forecast_type',
        'version',
        'training_status',
        'is_active',
        'trained_at'
    ]

    readonly_fields = ['trained_at']
    show_change_link = True
    ordering = ['-trained_at']
    max_num = 10
