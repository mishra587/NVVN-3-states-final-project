from ninja.errors import HttpError

def require_field(field_name, value):
    if value is None or (isinstance(value, str) and not value.strip()):
        raise HttpError(400, f"{field_name} is required")
    return value
