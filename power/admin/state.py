from django.contrib import admin
from django.utils.html import format_html
from django.db import models
from power.models import State, Status
from power.admin.inlines import (
    HolidayInline, 
    SeasonInline, 
    PredictionInline,
    TrainingHistoryInline,
    WeatherInline,
    HistoricalDataInline
)

@admin.register(State)
class StateAdmin(admin.ModelAdmin):
    """Admin interface for State master data"""
    
    # List display fields
    list_display = [
        'code_display',
        'name_display',
        'region_info',
        'zone_display',
        'location_info',
        'demographics_short',
        'codes_info',
        'block_minutes',
        'status_badge'
    ]
    
    # Filters
    list_filter = [
        'region',
        'zone',
        'status',
        'is_active',
        'block_minutes',
    ]
    
    # Search fields
    search_fields = [
        'code',
        'name',
        'merit_code',
        'capital',
        'gst_code',
        'vehicle_code'
    ]
    
    # Default ordering
    ordering = ['code']
    
    # List per page
    list_per_page = 50
    
    # Fieldsets for add/change form
    fieldsets = (
        ('Basic Information', {
            'fields': ('code', 'merit_code', 'name', 'region', 'zone'),
            'classes': ('wide',)
        }),
        ('Location', {
            'fields': ('latitude', 'longitude', 'timezone'),
            'classes': ('wide',)
        }),
        ('Demographics', {
            'fields': ('capital', 'area_sq_km', 'population', 
                      'official_language', 'additional_languages'),
            'classes': ('collapse',),
        }),
        ('Dates', {
            'fields': ('statehood_day',),
            'classes': ('collapse',),
        }),
        ('Status', {
            'fields': ('status', 'is_active', 'block_minutes'),
            'classes': ('wide',),
        }),
        ('Codes', {
            'fields': ('gst_code', 'vehicle_code'),
            'classes': ('collapse',),
        }),
        ('Additional Information', {
            'fields': ('additional_info',),
            'classes': ('collapse',),
        }),
    )
    
    # Readonly fields
    readonly_fields = ['created_at', 'updated_at']
    
    # Inlines (relationships) - Now properly imported
    inlines = [
        HolidayInline,
        SeasonInline,
        PredictionInline,
        TrainingHistoryInline,
        WeatherInline,
        HistoricalDataInline
    ]
    
    # List display custom methods
    def code_display(self, obj):
        """Show state code with merit code tooltip"""
        if obj.merit_code and obj.merit_code != obj.code:
            return f"{obj.code} ({obj.merit_code})"
        return obj.code
    code_display.short_description = 'Code'
    code_display.admin_order_field = 'code'
    
    def name_display(self, obj):
        """Show state name"""
        return obj.name
    name_display.short_description = 'Name'
    name_display.admin_order_field = 'name'
    
    def region_info(self, obj):
        """Show region with display name"""
        return obj.get_region_display()
    region_info.short_description = 'Region'
    region_info.admin_order_field = 'region'
    
    def zone_display(self, obj):
        """Show zone"""
        return obj.get_zone_display()
    zone_display.short_description = 'Zone'
    zone_display.admin_order_field = 'zone'
    
    def location_info(self, obj):
        """Show coordinates"""
        return f"{obj.latitude:.2f}, {obj.longitude:.2f}"
    location_info.short_description = 'Coordinates'
    
    def demographics_short(self, obj):
        """Show brief demographics"""
        info = []
        if obj.capital:
            info.append(f"Cap: {obj.capital}")
        if obj.population:
            info.append(f"Pop: {obj.population/10000000:.1f}Cr")
        if obj.area_sq_km:
            info.append(f"Area: {obj.area_sq_km:,.0f} km²")
        return ", ".join(info) if info else "-"
    demographics_short.short_description = 'Demographics'
    
    def codes_info(self, obj):
        """Show GST and vehicle codes"""
        codes = []
        if obj.gst_code:
            codes.append(f"GST: {obj.gst_code}")
        if obj.vehicle_code:
            codes.append(f"Veh: {obj.vehicle_code}")
        return ", ".join(codes) if codes else "-"
    codes_info.short_description = 'Codes'
    
    def status_badge(self, obj):
        """Show status with visual indicator"""
        status_colors = {
            Status.ACTIVE: 'green',
            Status.INACTIVE: 'gray',
            Status.SUSPENDED: 'orange',
            Status.UPCOMING: 'blue',
        }
        color = status_colors.get(obj.status, 'black')
        return format_html(
            '<span style="color: {};">{}</span>',
            color,
            obj.get_status_display()
        )
    status_badge.short_description = 'Status'
    status_badge.admin_order_field = 'status'
    
    # Actions
    actions = [
        'activate_selected',
        'deactivate_selected',
        'export_states',
        'show_statistics'
    ]
    
    def activate_selected(self, request, queryset):
        """Activate selected states"""
        updated = queryset.update(status=Status.ACTIVE, is_active=True)
        self.message_user(request, f'{updated} states activated.')
    activate_selected.short_description = "Activate selected states"
    
    def deactivate_selected(self, request, queryset):
        """Deactivate selected states"""
        updated = queryset.update(status=Status.INACTIVE, is_active=False)
        self.message_user(request, f'{updated} states deactivated.')
    deactivate_selected.short_description = "Deactivate selected states"
    
    def export_states(self, request, queryset):
        """Export selected states to CSV"""
        import csv
        from django.http import HttpResponse
        
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="states.csv"'
        
        writer = csv.writer(response)
        writer.writerow([
            'Code', 'Merit Code', 'Name', 'Region', 'Zone', 'Capital',
            'Latitude', 'Longitude', 'Population', 'Area (km²)',
            'GST Code', 'Vehicle Code', 'Status'
        ])
        
        for obj in queryset:
            writer.writerow([
                obj.code,
                obj.merit_code or '',
                obj.name,
                obj.get_region_display(),
                obj.get_zone_display(),
                obj.capital or '',
                obj.latitude,
                obj.longitude,
                obj.population or '',
                obj.area_sq_km or '',
                obj.gst_code or '',
                obj.vehicle_code or '',
                obj.get_status_display()
            ])
        
        return response
    export_states.short_description = "Export selected to CSV"
    
    def show_statistics(self, request, queryset):
        """Show statistics for selected states"""
        from django.contrib import messages
        
        total = queryset.count()
        active = queryset.filter(status=Status.ACTIVE).count()
        inactive = queryset.filter(status=Status.INACTIVE).count()
        
        by_region = queryset.values('region').annotate(
            count=models.Count('id')
        ).order_by('region')
        
        msg = f"Total: {total}, Active: {active}, Inactive: {inactive}\n"
        msg += "By Region:\n"
        for r in by_region:
            msg += f"  {r['region']}: {r['count']}\n"
        
        messages.info(request, msg)
    show_statistics.short_description = "Show statistics"
    
    # Custom save logic
    def save_model(self, request, obj, form, change):
        """Save with sync is_active and status"""
        # Sync is_active with status
        if obj.status == Status.ACTIVE:
            obj.is_active = True
        else:
            obj.is_active = False
        super().save_model(request, obj, form, change)


# ============================================
# Statistics View (Optional)
# ============================================

class StateStatisticsView(admin.ModelAdmin):
    """Custom statistics view"""
    
    def changelist_view(self, request, extra_context=None):
        from django.db.models import Count
        
        extra_context = extra_context or {}
        
        # Get statistics
        total_states = State.objects.count()
        active_states = State.objects.filter(status=Status.ACTIVE).count()
        
        by_region = State.objects.values('region').annotate(
            count=Count('id')
        ).order_by('region')
        
        by_zone = State.objects.values('zone').annotate(
            count=Count('id')
        ).order_by('zone')
        
        extra_context['stats'] = {
            'total': total_states,
            'active': active_states,
            'by_region': by_region,
            'by_zone': by_zone,
        }
        
        return super().changelist_view(request, extra_context)
