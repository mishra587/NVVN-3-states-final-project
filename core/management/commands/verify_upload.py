from django.core.management.base import BaseCommand
from accounts.models import User
from accounts.utils.jwt_helper import create_access_token
from django.test import Client
from django.core.files.uploadedfile import SimpleUploadedFile

class Command(BaseCommand):
    help = 'Verify CSV upload'

    def handle(self, *args, **options):
        self.stdout.write("Starting verification...")
        su = User.objects.filter(is_superuser=True).first()
        if not su:
            self.stdout.write("No superuser found.")
            return
            
        self.stdout.write(f"Found Superuser: {su.user_id}")
        self.stdout.write(f"is_staff: {su.is_staff}, is_superuser: {su.is_superuser}, is_active: {su.is_active}")

        su.is_staff = True
        su.is_superuser = True
        su.is_active = True
        su.save()

        access_token = create_access_token(su.id)
        
        client = Client()
        test_file = SimpleUploadedFile("test_data.xlsx", b"dummy content", content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        
        self.stdout.write("Sending request to /api/forecasts/upload/loads")
        response = client.post(
            "/api/forecasts/upload/loads",
            {"file": test_file},
            HTTP_AUTHORIZATION=f"Bearer {access_token}"
        )
        
        self.stdout.write(f"Response status: {response.status_code}")
        try:
            self.stdout.write(f"Response json: {response.json()}")
        except:
            self.stdout.write(f"Response content: {response.content}")
