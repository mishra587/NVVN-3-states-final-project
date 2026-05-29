from django.contrib import admin
from power.models import PredictionHistory
from core.utils.helper import make_ist_naive


@admin.register(PredictionHistory)
class PredictionHistoryAdmin(admin.ModelAdmin):

    list_display = [
        "id",
        "state_code",
        "date_display",
        "average_load",
        "peak_load",
        "model_info",
        "predicted_at_display",
    ]

    list_filter = [
        "state",
        "model_config",
        "model_version",
        "predicted_by",
        ("date", admin.DateFieldListFilter),
    ]

    search_fields = [
        "state__code",
        "state__name",
        "model_version",
        "predicted_by",
    ]

    ordering = ["-date", "-predicted_at"]

    fieldsets = (
        ("Basic", {
            "fields": ("state", "date", "prediction_data")
        }),
        ("Summary", {
            "fields": ("average_load_mw", "peak_load_mw")
        }),
        ("Model Info", {
            "fields": ("model_config", "model_version", "predicted_by")
        }),
        ("Timestamps", {
            "fields": ("predicted_at", "created_at", "updated_at")
        }),
    )

    readonly_fields = [
        "predicted_at",
        "created_at",
        "updated_at",
    ]

    def state_code(self, obj):
        return obj.state.code

    def date_display(self, obj):
        return obj.date.strftime("%d %b %Y")

    def average_load(self, obj):
        return f"{obj.average_load_mw:.2f} MW" if obj.average_load_mw is not None else "-"

    def peak_load(self, obj):
        return f"{obj.peak_load_mw:.2f} MW" if obj.peak_load_mw is not None else "-"

    def model_info(self, obj):
        if obj.model_config:
            return f"{obj.model_config} v{obj.model_version}"
        return obj.model_version or "-"

    def predicted_at_display(self, obj):
        dt = make_ist_naive(obj.predicted_at)
        return dt.strftime("%d %b %Y %H:%M") + " IST" if dt else "-"
