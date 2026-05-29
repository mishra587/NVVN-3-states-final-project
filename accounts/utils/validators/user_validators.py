import re
from ninja.errors import HttpError
from .base import require_field

def validate_name(name, field_name="Name", is_required=True):
    if is_required or name:
        require_field(field_name, name)
        name = name.strip()
        
        if len(name) < 2:
            raise HttpError(400, f"{field_name} must be at least 2 characters long")
        if len(name) > 150:
            raise HttpError(400, f"{field_name} cannot exceed 150 characters")
        if not re.match(r"^[A-Za-z\s]+$", name):
            raise HttpError(400, f"{field_name} can only contain letters and spaces")
            
    return name
