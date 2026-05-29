import os
import sys
import django
import requests

# Setup django environment
sys.path.append(r"C:\Users\Gajendra Mishra\Downloads\forcast\forcast")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from accounts.models import User
from accounts.utils.jwt_helper import generate_tokens

def main():
    # 1. Fetch the superuser (NVVN1234 or admin depending on env, let's find the superuser)
    su = User.objects.filter(is_superuser=True).first()
    if not su:
        print("No superuser found in DB. Creating one...")
        su = User.objects.create_superuser(
            user_id="admin_test",
            email="admin_test@admin.com",
            password="admin_password"
        )
    
    print(f"Found Superuser: {su.user_id} (email: {su.email})")
    
    # 2. Check flags
    print(f"  is_staff: {su.is_staff}")
    print(f"  is_superuser: {su.is_superuser}")
    print(f"  is_active: {su.is_active}")

    # Ensure flags are true
    su.is_staff = True
    su.is_superuser = True
    su.is_active = True
    su.save()

    print("Tokens generation...")
    # Generate token (usually generates access and refresh tokens)
    tokens = generate_tokens(su)
    access_token = tokens.get('access')
    if not access_token:
        print("Failed to generate access token.")
        return

    print(f"Generated Access Token: {access_token[:20]}...")

    # 3. Test CSV Upload API locally using Django test client
    from django.test import Client
    from django.core.files.uploadedfile import SimpleUploadedFile

    client = Client()
    # Create a dummy excel file (or a valid CSV if it accepts CSV despite the docstring saying excel)
    # The view says: UploadHistoricalLoadResponse
    
    # Just sending an empty file might fail validation, but shouldn't give 403 Forbidden
    test_file = SimpleUploadedFile("test_data.xlsx", b"dummy content", content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    
    print("Testing /api/forecasts/upload/loads")
    response = client.post(
        "/api/forecasts/upload/loads",
        {"file": test_file},
        HTTP_AUTHORIZATION=f"Bearer {access_token}"
    )
    
    print(f"Response status: {response.status_code}")
    print(f"Response json: {response.json() if response.status_code != 204 else ''}")

if __name__ == "__main__":
    main()
