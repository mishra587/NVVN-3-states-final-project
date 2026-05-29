from django.contrib import admin
from power.models import Holiday
from core.utils.helper import make_ist_naive




@admin.register(Holiday)
class HolidayAdmin(admin.ModelAdmin):

    list_display = [
        "date_display",
        "name",
        "state_code",
        "holiday_type_display",
        "recurring_info",
        "optional_badge",
        "created_info",
    ]

    list_filter = [
        "holiday_type",
        "is_recurring_yearly",
        "is_optional",
        "state",
        ("date", admin.DateFieldListFilter),
    ]

    search_fields = [
        "name",
        "description",
        "state__code",
        "state__name",
    ]

    date_hierarchy = "date"

    ordering = ["-date", "state"]

    list_per_page = 50

    fieldsets = (
        (
            "Basic Information",
            {
                "fields": ("date", "name", "state", "holiday_type"),
                "classes": ("wide",),
            },
        ),
        (
            "Recurring Settings",
            {
                "fields": ("is_recurring_yearly", "recurring_month", "recurring_day"),
                "classes": ("wide",),
                "description": "For holidays that repeat every year",
            },
        ),
        (
            "Additional Details",
            {
                "fields": ("description", "is_optional"),
                "classes": ("collapse",),
            },
        ),
    )

    readonly_fields = ["created_at", "updated_at"]

    def date_display(self, obj):
        dt = make_ist_naive(obj.date)
        return dt.strftime("%d %b %Y") if dt else "-"
    date_display.short_description = "Date"
    date_display.admin_order_field = "date"

    def state_code(self, obj):
        if obj.state:
            return obj.state.code
        return "NATIONAL"
    state_code.short_description = "State"
    state_code.admin_order_field = "state__code"

    def holiday_type_display(self, obj):
        return obj.get_holiday_type_display()
    holiday_type_display.short_description = "Type"
    holiday_type_display.admin_order_field = "holiday_type"

    def recurring_info(self, obj):
        if obj.is_recurring_yearly:
            if obj.recurring_month and obj.recurring_day:
                return f"Yearly on {obj.recurring_day}/{obj.recurring_month}"
            return "Yearly"
        return "One-time"
    recurring_info.short_description = "Recurrence"

    def optional_badge(self, obj):
        if obj.is_optional:
            return "Optional"
        return "Mandatory"
    optional_badge.short_description = "Type"

    def created_info(self, obj):
        dt = make_ist_naive(obj.created_at)
        return dt.strftime("%d/%m/%Y") if dt else "-"
    created_info.short_description = "Created"
    created_info.admin_order_field = "created_at"

    actions = [
        "make_national",
        "make_state_specific",
        "make_recurring",
        "make_non_recurring",
        "export_holidays",
    ]

    def make_national(self, request, queryset):
        updated = queryset.update(state=None)
        self.message_user(request, f"{updated} holidays made national.")
    make_national.short_description = "Make selected as national holidays"

    def make_state_specific(self, request, queryset):
        self.message_user(
            request,
            "Please edit each holiday individually to set state.",
            level="WARNING",
        )
    make_state_specific.short_description = "Make selected as state holidays"

    def make_recurring(self, request, queryset):
        updated = queryset.update(is_recurring_yearly=True)
        self.message_user(request, f"{updated} holidays marked as recurring.")
    make_recurring.short_description = "Mark as recurring yearly"

    def make_non_recurring(self, request, queryset):
        updated = queryset.update(is_recurring_yearly=False)
        self.message_user(request, f"{updated} holidays marked as one-time.")
    make_non_recurring.short_description = "Mark as one-time"

    def export_holidays(self, request, queryset):
        import csv
        from django.http import HttpResponse

        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="holidays.csv"'

        writer = csv.writer(response)
        writer.writerow(
            ["Date", "Name", "State", "Type", "Recurring", "Optional", "Description"]
        )

        for obj in queryset:
            dt = make_ist_naive(obj.date)

            writer.writerow(
                [
                    dt.strftime("%Y-%m-%d") if dt else "",
                    obj.name,
                    obj.state.code if obj.state else "NATIONAL",
                    obj.get_holiday_type_display(),
                    "Yes" if obj.is_recurring_yearly else "No",
                    "Yes" if obj.is_optional else "No",
                    obj.description,
                ]
            )

        return response
    export_holidays.short_description = "Export selected to CSV"

    def view_on_site(self, obj):
        return None

    def save_model(self, request, obj, form, change):
        if obj.is_recurring_yearly:
            if not obj.recurring_month:
                obj.recurring_month = obj.date.month
            if not obj.recurring_day:
                obj.recurring_day = obj.date.day

        super().save_model(request, obj, form, change)
