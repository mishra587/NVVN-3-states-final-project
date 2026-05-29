from django.contrib import admin
from django.utils.html import format_html
from power.models import LeapYear 




@admin.register(LeapYear)
class LeapYearAdmin(admin.ModelAdmin):
    """Admin interface for Leap Year management"""
    
    # List display fields
    list_display = [
        'year_display',
        'calendar_display',
        'leap_status',
        'feb_days_display',
        'total_days_display',
        'has_reason',
        'created_info'
    ]
    
    # Filters
    list_filter = [
        'is_leap',
        'calendar_system',
        ('year', admin.DateFieldListFilter),
    ]
    
    # Search fields
    search_fields = [
        'year',
        'reason',
        'calendar_system'
    ]
    
    # Default ordering
    ordering = ['-year', 'calendar_system']
    
    # List per page
    list_per_page = 50
    
    # Fieldsets for add/change form
    fieldsets = (
        ('Year Information', {
            'fields': ('year', 'calendar_system', 'is_leap'),
            'classes': ('wide',)
        }),
        ('Calendar Details', {
            'fields': ('feb_days', 'total_days'),
            'classes': ('wide',),
            'description': 'These fields are auto-calculated based on leap status'
        }),
        ('Special Cases', {
            'fields': ('reason',),
            'classes': ('collapse',),
            'description': 'Historical exceptions or special cases'
        }),
    )
    
    # Readonly fields
    readonly_fields = ['feb_days', 'total_days', 'created_at', 'updated_at']
    
    # List display custom methods
    def year_display(self, obj):
        """Format year"""
        return str(obj.year)
    year_display.short_description = 'Year'
    year_display.admin_order_field = 'year'
    
    def calendar_display(self, obj):
        """Get calendar system display name"""
        return obj.get_calendar_system_display()
    calendar_display.short_description = 'Calendar'
    calendar_display.admin_order_field = 'calendar_system'
    
    def leap_status(self, obj):
        """Show leap year status"""
        if obj.is_leap:
            return "Leap Year"
        return "Non-Leap Year"
    leap_status.short_description = 'Status'
    leap_status.admin_order_field = 'is_leap'
    
    def feb_days_display(self, obj):
        """Show February days"""
        return f"{obj.feb_days} days"
    feb_days_display.short_description = 'February'
    
    def total_days_display(self, obj):
        """Show total days"""
        return f"{obj.total_days} days"
    total_days_display.short_description = 'Total Days'
    
    def has_reason(self, obj):
        """Check if has special reason"""
        if obj.reason:
            return "Yes"
        return "No"
    has_reason.short_description = 'Special Case'
    
    def created_info(self, obj):
        """Show creation time"""
        return obj.created_at.strftime('%d/%m/%Y')
    created_info.short_description = 'Created'
    created_info.admin_order_field = 'created_at'
    
    # Actions
    actions = [
        'mark_as_leap',
        'mark_as_non_leap',
        'bulk_create_decade',
        'export_leap_years'
    ]
    
    def mark_as_leap(self, request, queryset):
        """Mark selected years as leap"""
        updated = 0
        for obj in queryset:
            obj.is_leap = True
            obj.save()  # Will auto-update feb_days and total_days
            updated += 1
        self.message_user(request, f'{updated} years marked as leap.')
    mark_as_leap.short_description = "Mark selected as leap years"
    
    def mark_as_non_leap(self, request, queryset):
        """Mark selected years as non-leap"""
        updated = 0
        for obj in queryset:
            obj.is_leap = False
            obj.save()  # Will auto-update feb_days and total_days
            updated += 1
        self.message_user(request, f'{updated} years marked as non-leap.')
    mark_as_non_leap.short_description = "Mark selected as non-leap years"
    
    def bulk_create_decade(self, request, queryset):
        """Create leap year entries for a decade"""
        from django.contrib import messages
        
        # This would need an intermediate form in a real implementation
        # For now, just show info
        messages.warning(
            request,
            'Use the bulk_create_years() method in code for bulk creation.'
        )
    bulk_create_decade.short_description = "Bulk create decade (use code)"
    
    def export_leap_years(self, request, queryset):
        """Export selected leap years to CSV"""
        import csv
        from django.http import HttpResponse
        
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="leap_years.csv"'
        
        writer = csv.writer(response)
        writer.writerow(['Year', 'Calendar System', 'Is Leap', 'February Days', 'Total Days', 'Reason'])
        
        for obj in queryset:
            writer.writerow([
                obj.year,
                obj.get_calendar_system_display(),
                'Yes' if obj.is_leap else 'No',
                obj.feb_days,
                obj.total_days,
                obj.reason
            ])
        
        return response
    export_leap_years.short_description = "Export selected to CSV"
    
    # Custom save logic
    def save_model(self, request, obj, form, change):
        """Save with user info"""
        if not change:  # New object
            pass  # Add created_by if you add that field
        super().save_model(request, obj, form, change)
    
    # Help text
    def get_help_text(self, request):
        return """
        <h3>Leap Year Information</h3>
        <p>This model stores leap year information for different calendar systems:</p>
        <ul>
            <li><b>Gregorian:</b> Standard calendar (2024 is leap)</li>
            <li><b>Hijri:</b> Islamic calendar (30-year cycle)</li>
            <li><b>Vikrami:</b> North Indian calendar</li>
            <li><b>Saka:</b> Indian national calendar</li>
            <li><b>Bengali:</b> Bengali calendar</li>
            <li><b>Tamil:</b> Tamil calendar</li>
        </ul>
        <p>February days and total days are auto-calculated based on leap status.</p>
        """
