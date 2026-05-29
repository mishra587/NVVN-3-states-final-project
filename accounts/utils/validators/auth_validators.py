import re
from ninja.errors import HttpError
from .base import require_field

def validate_email(email, field_name="Email", is_required=True):
    if is_required or email:
        require_field(field_name, email)
        email = email.strip()
        
        if not re.match(r"^[\w\.-]+@[\w\.-]+\.\w+$", email):
            raise HttpError(400, f"Invalid {field_name.lower()} format")
        
    return email

def validate_password(password, field_name="Password", is_required=True):
    if is_required or password:
        require_field(field_name, password)
        
        if len(password) < 8:
            raise HttpError(400, f"{field_name} must be at least 8 characters long")
        if not re.search(r"[A-Z]", password):
            raise HttpError(400, f"{field_name} must contain at least one uppercase letter")
        if not re.search(r"[a-z]", password):
            raise HttpError(400, f"{field_name} must contain at least one lowercase letter")
        if not re.search(r"\d", password):
            raise HttpError(400, f"{field_name} must contain at least one digit")
            
    return password
