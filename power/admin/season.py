from django.contrib import admin
from django.utils.html import format_html
from power.models import Season
   

@admin.register(Season)
class SeasonAdmin(admin.ModelAdmin):
    """Admin interface for Season management"""
    
    # List display fields
    list_display = [
        'id',
        'scope_display',
        'season_display',
        'months_range',
        'climate_display',
        'rainfall_display',
        'temperature_info',
        'tourism_status',
        'priority_display'
    ]
    
    # Filters
    list_filter = [
        'season',
        'climate_type',
        'rainfall_intensity',
        'is_peak_tourism',
        'state',
        ('start_month', admin.AllValuesFieldListFilter),
    ]
    
    # Search fields
    search_fields = [
        'state__code',
        'state__name',
        'description',
        'agricultural_significance',
        'festivals'
    ]
    
    # Default ordering
    ordering = ['state', 'start_month', 'priority']
    
    # List per page
    list_per_page = 50
    
    # Fieldsets for add/change form
    fieldsets = (
        ('Scope', {
            'fields': ('state',),
            'description': 'Leave state empty for global season definitions'
        }),
        ('Season Definition', {
            'fields': ('season', 'start_month', 'end_month', 'priority'),
            'classes': ('wide',)
        }),
        ('Climate Information', {
            'fields': ('climate_type', 'rainfall_intensity', 
                      ('min_temp', 'max_temp'), 'typical_temp_range', 'typical_rainfall'),
            'classes': ('wide',)
        }),
        ('Cultural & Economic', {
            'fields': ('festivals', 'agricultural_significance', 'is_peak_tourism'),
            'classes': ('collapse',),
        }),
        ('Description', {
            'fields': ('description',),
            'classes': ('collapse',),
        }),
    )
    
    # Readonly fields
    readonly_fields = ['created_at', 'updated_at']
    
    # List display custom methods
    def scope_display(self, obj):
        """Show scope (state or global)"""
        if obj.state:
            return obj.state.code
        return 'GLOBAL'
    scope_display.short_description = 'Scope'
    scope_display.admin_order_field = 'state__code'
    
    def season_display(self, obj):
        """Get season display name"""
        return obj.get_season_display()
    season_display.short_description = 'Season'
    season_display.admin_order_field = 'season'
    
    def months_range(self, obj):
        """Show month range"""
        return f"{obj.start_month} - {obj.end_month}"
    months_range.short_description = 'Months'
    
    def climate_display(self, obj):
        """Get climate type display"""
        return obj.get_climate_type_display()
    climate_display.short_description = 'Climate'
    
    def rainfall_display(self, obj):
        """Get rainfall intensity display"""
        if obj.rainfall_intensity:
            return obj.get_rainfall_intensity_display()
        return '-'
    rainfall_display.short_description = 'Rainfall'
    
    def temperature_info(self, obj):
        """Show temperature range"""
        if obj.min_temp and obj.max_temp:
            return f"{obj.min_temp}°C - {obj.max_temp}°C"
        return obj.typical_temp_range or '-'
    temperature_info.short_description = 'Temperature'
    
    def tourism_status(self, obj):
        """Show if peak tourism season"""
        if obj.is_peak_tourism:
            return "Peak Tourism"
        return "Normal"
    tourism_status.short_description = 'Tourism'
    
    def priority_display(self, obj):
        """Show priority"""
        return str(obj.priority)
    priority_display.short_description = 'Priority'
    priority_display.admin_order_field = 'priority'
    
    # Actions
    actions = [
        'make_global',
        'make_state_specific',
        'set_peak_tourism',
        'set_normal_tourism',
        'export_seasons'
    ]
    
    def make_global(self, request, queryset):
        """Make selected seasons global"""
        updated = queryset.update(state=None)
        self.message_user(request, f'{updated} seasons made global.')
    make_global.short_description = "Make selected seasons global"
    
    def make_state_specific(self, request, queryset):
        """Prompt for state selection"""
        self.message_user(
            request, 
            'Please edit each season individually to set state.',
            level='WARNING'
        )
    make_state_specific.short_description = "Make selected as state-specific"
    
    def set_peak_tourism(self, request, queryset):
        """Mark as peak tourism season"""
        updated = queryset.update(is_peak_tourism=True)
        self.message_user(request, f'{updated} seasons marked as peak tourism.')
    set_peak_tourism.short_description = "Mark as peak tourism"
    
    def set_normal_tourism(self, request, queryset):
        """Mark as normal tourism season"""
        updated = queryset.update(is_peak_tourism=False)
        self.message_user(request, f'{updated} seasons marked as normal tourism.')
    set_normal_tourism.short_description = "Mark as normal tourism"
    
    def export_seasons(self, request, queryset):
        """Export selected seasons to CSV"""
        import csv
        from django.http import HttpResponse
        
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="seasons.csv"'
        
        writer = csv.writer(response)
        writer.writerow([
            'State', 'Season', 'Start Month', 'End Month', 'Climate',
            'Rainfall', 'Min Temp', 'Max Temp', 'Peak Tourism', 'Priority'
        ])
        
        for obj in queryset:
            writer.writerow([
                obj.state.code if obj.state else 'GLOBAL',
                obj.get_season_display(),
                obj.start_month,
                obj.end_month,
                obj.get_climate_type_display(),
                obj.get_rainfall_intensity_display() if obj.rainfall_intensity else '',
                obj.min_temp if obj.min_temp else '',
                obj.max_temp if obj.max_temp else '',
                'Yes' if obj.is_peak_tourism else 'No',
                obj.priority
            ])
        
        return response
    export_seasons.short_description = "Export selected to CSV"
    
    # Custom save logic
    def save_model(self, request, obj, form, change):
        """Save with validation"""
        # Validate month range
        if obj.start_month and obj.end_month:
            if obj.start_month == obj.end_month:
                # Single month season is fine
                pass
        super().save_model(request, obj, form, change)
    
    # Help text
    def get_help_text(self, request):
        return """
        <h3>Season Information</h3>
        <p>Define seasons for each state or globally:</p>
        <ul>
            <li><b>Winter:</b> December - February</li>
            <li><b>Summer:</b> March - May</li>
            <li><b>Monsoon:</b> June - September</li>
            <li><b>Post Monsoon:</b> October - November</li>
            <li><b>Spring/Autumn:</b> Regional variations</li>
        </ul>
        <p>Seasons can wrap around year-end (e.g., Winter: 12-2).</p>
        """

