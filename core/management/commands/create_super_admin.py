import os
from django.core.management.base import BaseCommand
from accounts.models import User
from core.utils.validators import validate_user_id, validate_password_strength

class Command(BaseCommand):
    help = 'Creates a default super admin if none exists, using credentials from the environment.'

    def handle(self, *args, **options):
        user_id = os.environ.get("SUPER_ADMIN_USER_ID")
        password = os.environ.get("SUPER_ADMIN_PASSWORD")
        firstname = os.environ.get("SUPER_ADMIN_FIRST_NAME", "Super")
        lastname = os.environ.get("SUPER_ADMIN_LAST_NAME", "Admin")

        email = f"{user_id}@admin.com" if user_id else None

        if not user_id or not password:
            self.stdout.write(
                self.style.ERROR("SUPER_ADMIN_USER_ID and SUPER_ADMIN_PASSWORD environment variables are required.")
            )
            return

        # Apply new validation rules
        try:
            validate_user_id(user_id)
            validate_password_strength(password)
        except ValueError as e:
            self.stdout.write(self.style.ERROR(f"Validation Error: {str(e)}"))
            return

        if User.objects.filter(user_id=user_id).exists():
            self.stdout.write(self.style.WARNING(f"Super admin with user_id {user_id} already exists."))
            return
            
        if User.objects.filter(email=email).exists():
            self.stdout.write(self.style.WARNING(f"Super admin with email {email} already exists."))
            return

        try:
            User.objects.create_superuser(
                user_id=user_id,
                email=email,
                password=password,
                first_name=firstname,
                last_name=lastname
            )
            self.stdout.write(self.style.SUCCESS(f"Successfully created super admin: {user_id} ({email})"))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Failed to create super admin: {e}"))
