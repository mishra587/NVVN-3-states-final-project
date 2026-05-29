from django.contrib import admin
from power.models import HistoricalData
from core.utils.helper import make_ist, IST  





@admin.register(HistoricalData)
class HistoricalDataAdmin(admin.ModelAdmin):

    list_display = ['id','state_code','datetime_display','load_display','data_source_display','quality_text','uploaded_by_short']
    list_filter = ['state','is_valid','data_source','uploaded_by',('datetime', admin.DateFieldListFilter),]
    search_fields = ['state__code','state__name','data_source','uploaded_by','notes']

    date_hierarchy = 'datetime'
    ordering = ['-datetime']

    fieldsets = (
        ('State Information', {'fields': ('state', 'datetime'),'classes': ('wide',)}),
        ('Load Data', {'fields': ('load_mw',),'classes': ('wide',)}),
        ('Status', {'fields': ('is_valid',),'classes': ('collapse',),}),
        ('Source Information', {'fields': ('data_source', 'uploaded_by', 'notes'),'classes': ('wide',)}),
    )

    readonly_fields = ['created_at','updated_at']

    # ----------------------------
    # Custom Display Methods
    # ----------------------------

    def save_model(self, request, obj, form, change):
        if obj.datetime:
            obj.datetime = make_ist(obj.datetime)
        super().save_model(request, obj, form, change)

    def state_code(self, obj):
        return obj.state.code
    state_code.short_description = 'State'
    state_code.admin_order_field = 'state__code'

    def datetime_display(self, obj):
        if obj.datetime:
            ist_dt = make_ist(obj.datetime)
            return ist_dt.strftime('%Y-%m-%d %H:%M') + ' IST'
        return "No date"
    datetime_display.short_description = 'Datetime'
    datetime_display.admin_order_field = 'datetime'

    def load_display(self, obj):
        if obj.load_mw is not None:
            return f"{obj.load_mw:.3f} MW"
        return "No data"
    load_display.short_description = 'Load'

    def data_source_display(self, obj):
        return obj.data_source or "Unknown"
    data_source_display.short_description = 'Source'

    def quality_text(self, obj):
        return "Valid" if obj.is_valid else "Invalid"
    quality_text.short_description = 'Quality'

    def uploaded_by_short(self, obj):
        if obj.uploaded_by:
            uploader_str = str(obj.uploaded_by)
            return uploader_str[:25] + '...' if len(uploader_str) > 25 else uploader_str
        return '-'
    uploaded_by_short.short_description = 'Uploaded By'

    # ----------------------------
    # Admin Actions
    # ----------------------------

    actions = ['mark_as_valid', 'mark_as_invalid', 'export_selected']

    def mark_as_valid(self, request, queryset):
        updated = queryset.update(is_valid=True)
        self.message_user(request, f'{updated} records marked as valid.')
    mark_as_valid.short_description = "Mark selected as valid"

    def mark_as_invalid(self, request, queryset):
        updated = queryset.update(is_valid=False)
        self.message_user(request, f'{updated} records marked as invalid.')
    mark_as_invalid.short_description = "Mark selected as invalid"

    def export_selected(self, request, queryset):
        import csv
        from django.http import HttpResponse

        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="historical_data.csv"'

        writer = csv.writer(response)

        writer.writerow(['State','Datetime','Load MW','Source'])

        for obj in queryset.select_related('state'):
            ist_dt = make_ist(obj.datetime) if obj.datetime else None

            writer.writerow([
                obj.state.code,
                ist_dt.strftime('%Y-%m-%d %H:%M') + ' IST' if ist_dt else '',
                obj.load_mw if obj.load_mw is not None else '',
                obj.data_source or ''
            ])

        return response
    export_selected.short_description = "Export selected to CSV"

    # ----------------------------
    # Query Optimization
    # ----------------------------

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('state')

    def get_search_results(self, request, queryset, search_term):
        queryset, use_distinct = super().get_search_results(request, queryset, search_term)
        
        if search_term:
            try:
                from datetime import datetime
                
                # Try to parse as YYYY-MM-DD
                parsed_date = datetime.strptime(search_term.strip(), "%Y-%m-%d").date()
                
                # Create IST aware start and end for the day
                start_dt = make_ist(datetime.combine(parsed_date, datetime.min.time()))
                end_dt = make_ist(datetime.combine(parsed_date, datetime.max.time()))
                
                # Find matching records and combine with normal text search results
                date_qs = self.model.objects.filter(
                    datetime__gte=start_dt,
                    datetime__lte=end_dt
                )
                queryset = queryset | date_qs
                
            except ValueError:
                pass
                
        return queryset, use_distinct
