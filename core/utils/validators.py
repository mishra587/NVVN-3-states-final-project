from typing import Optional, Any
from datetime import date, datetime
import re




def validate_email_format(email: str) -> str:
    """Strict email format validation."""
    email_regex = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    if not re.match(email_regex, email):
        raise ValueError("Invalid email format")
    return email.lower()





def validate_password_strength(password: str) -> str:
    """
    Validate password complexity.
    Requirements:
    - Min 10 characters
    - At least 1 uppercase letter
    - At least 1 lowercase letter
    - At least 1 numeric digit
    - At least 1 special character
    """
    if len(password) < 10:
        raise ValueError("Password must be at least 10 characters long")
    if not any(char.isdigit() for char in password):
        raise ValueError("Password must contain at least one numeric digit")
    if not any(char.isupper() for char in password):
        raise ValueError("Password must contain at least one uppercase letter")
    if not any(char.islower() for char in password):
        raise ValueError("Password must contain at least one lowercase letter")
    if not any(not char.isalnum() for char in password):
        raise ValueError("Password must contain at least one special character")
    return password


def validate_user_id(user_id: str) -> str:
    """
    General/Admin User ID validation.
    Allows flexible alphanumeric IDs (5-50 characters).
    Used for Admins and Login to ensure maximum compatibility.
    """
    if not user_id:
        raise ValueError("User ID cannot be empty")
        
    if len(user_id) < 5 or len(user_id) > 50:
        raise ValueError("User ID must be between 5 and 50 characters long")
    
    if not re.match(r'^[a-zA-Z0-9_]+$', user_id):
        raise ValueError("User ID must contain only alphanumeric characters and underscores")
        
    return user_id

def validate_admin_user_id(user_id: str) -> str:
    """
    Strict Admin User ID validation.
    - Min 6, Max 12 characters
    - Alphanumeric only (no special characters or underscores)
    """
    if not user_id:
        raise ValueError("Admin User ID cannot be empty")
        
    if len(user_id) < 6 or len(user_id) > 12:
        raise ValueError("Admin User ID must be between 6 and 12 characters long")
    
    if not user_id.isalnum():
        raise ValueError("Admin User ID must contain only alphanumeric characters (no special characters or underscores allowed)")
        
    return user_id

def validate_admin_password(password: str) -> str:
    """
    Admin Password validation.
    - Min 6, Max 12 characters
    - At least 1 uppercase, 1 lowercase, 1 digit, 1 special char
    """
    if len(password) < 6 or len(password) > 12:
        raise ValueError("Admin password must be between 6 and 12 characters long")
    if not any(char.isdigit() for char in password):
        raise ValueError("Admin password must contain at least one numeric digit")
    if not any(char.isupper() for char in password):
        raise ValueError("Admin password must contain at least one uppercase letter")
    if not any(char.islower() for char in password):
        raise ValueError("Admin password must contain at least one lowercase letter")
    if not any(not char.isalnum() for char in password):
        raise ValueError("Admin password must contain at least one special character")
    return password

def validate_state_user_id(user_id: str) -> str:
    """
    Strict validation for State Users (creation/updates).
    Requirements:
    - Minimum length: 6 characters
    - Maximum length: 12 characters
    - Numbers are NOT allowed
    - Lowercase and uppercase alphabets allowed
    - Underscore (_) is optional
    - Special characters other than underscore must be rejected
    """
    if not user_id:
        raise ValueError("User ID must be 6-12 characters long and contain only alphabets and optional underscore. Numbers and special characters are not allowed.")
        
    if len(user_id) < 6 or len(user_id) > 12 or not re.match(r'^[a-zA-Z_]+$', user_id):
        raise ValueError("User ID must be 6-12 characters long and contain only alphabets and optional underscore. Numbers and special characters are not allowed.")
        
    return user_id


def validate_state_password(password: str) -> str:
    """
    Strict password validation for State Users.
    Requirements:
    - Minimum length: 6 characters
    - Maximum length: 12 characters
    - At least 1 lowercase letter required
    - At least 1 uppercase letter required
    - At least 1 numeric digit required
    - At least 1 special character required
    """
    if not password:
        raise ValueError("Password must be 6-12 characters long and include at least one uppercase letter, one lowercase letter, one number, and one special character.")
        
    pattern = r'^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[^a-zA-Z0-9]).{6,12}$'
    if not re.match(pattern, password):
        raise ValueError("Password must be 6-12 characters long and include at least one uppercase letter, one lowercase letter, one number, and one special character.")
        
    return password

def validate_date_range(from_date: Optional[date], to_date: Optional[date]) -> bool:
    """Ensure from_date is not after to_date."""
    if from_date and to_date and from_date > to_date:
        raise ValueError("Start date cannot be after end date")
    return True





def validate_future_date(v: datetime) -> datetime:
    """Ensure date is in the future."""
    from django.utils import timezone
    if v < timezone.now():
        raise ValueError("Date must be in the future")
    return v




def validate_page_number(v: int) -> int:
    if v < 1:
        raise ValueError("Page number must be at least 1")
    return v




def validate_page_size(v: int, max_size: int = 100) -> int:
    if v < 1 or v > max_size:
        raise ValueError(f"Page size must be between 1 and {max_size}")
    return v
