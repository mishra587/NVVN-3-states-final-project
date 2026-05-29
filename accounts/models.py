from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone
from datetime import timedelta
from .managers import UserManager

def default_expiry():
    return timezone.now() + timedelta(days=7)

class User(AbstractUser):
    username = None
    user_id = models.CharField(max_length=50, unique=True)
    email = models.EmailField(unique=True)
    first_name = models.CharField(max_length=150, blank=True)
    last_name = models.CharField(max_length=150, blank=True)
    mobile_number = models.CharField(max_length=15, null=True, blank=True)

    USERNAME_FIELD = "user_id"
    REQUIRED_FIELDS = ['email']

    objects = UserManager()
    
    # Each user can belong to MULTIPLE states
    states = models.ManyToManyField(
        'power.State', 
        blank=True, 
        related_name="users"
    )
    
    access_expiry_date = models.DateTimeField(default=default_expiry)
    failed_login_attempts = models.IntegerField(default=0)
    last_failed_login = models.DateTimeField(null=True, blank=True)
    
    updated_at = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name = "User"
        verbose_name_plural = "Users"

    @property
    def is_access_valid(self) -> bool:
        return timezone.now() < self.access_expiry_date

    def extend_expiry(self, days: int = 7):
        self.access_expiry_date = timezone.now() + timedelta(days=days)
        self.save()

class UserActivityLog(models.Model):
    ACTIONS = (
        ('LOGIN', 'Login'),
        ('LOGOUT', 'Logout'),
        ('PAGE_VIEW', 'Page View'),
        ('HEARTBEAT', 'Heartbeat'),
    )

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='activity_logs')
    session_id = models.CharField(max_length=255, db_index=True, null=True)
    action = models.CharField(max_length=20, choices=ACTIONS)
    page_name = models.CharField(max_length=255, null=True, blank=True)
    page_url = models.TextField(null=True, blank=True)
    duration_seconds = models.IntegerField(default=0)
    timestamp = models.DateTimeField(auto_now_add=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(null=True, blank=True)

    class Meta:
        ordering = ['-timestamp']
        verbose_name = "User Activity Log"
        verbose_name_plural = "User Activity Logs"

    def __str__(self):
        return f"{self.user.user_id} - {self.action} at {self.timestamp}"
