from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import User

@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ('user_id', 'email', 'get_states', 'access_expiry_date', 'is_staff', 'is_superuser')
    list_filter = ('is_staff', 'is_superuser', 'is_active', 'states')
    search_fields = ('user_id', 'email', 'first_name', 'last_name', 'mobile_number')
    ordering = ('-date_joined',)
    
    fieldsets = (
        (None, {'fields': ('user_id', 'email', 'password')}),
        ('Personal info', {'fields': ('first_name', 'last_name', 'mobile_number')}),
        ('Permissions', {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        ('Important dates', {'fields': ('last_login', 'date_joined')}),
        ('Extra Info', {'fields': ('states', 'access_expiry_date')}),
    )
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('user_id', 'email', 'password', 'first_name', 'last_name', 'mobile_number', 'states', 'access_expiry_date'),
        }),
    )

    def get_states(self, obj):
        """Return comma-separated state codes, handling empty relations safely."""
        codes = obj.states.values_list('code', flat=True)
        return ", ".join(codes) if codes else "-"
    get_states.short_description = 'Assigned States'

    filter_horizontal = ('states',)

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
