from core.utils.validators import validate_date_range, validate_page_number, validate_page_size

def validate_state_code(v: str) -> str:
    if not v.strip():
        raise ValueError("State code cannot be empty")
    return v.upper()

def validate_block_minutes(v: int) -> int:
    if v not in [5, 15]:
        raise ValueError("Block minutes must be either 5 or 15")
    return v

def validate_state_status(v: str) -> str:
    from power.models.state import Status
    valid_statuses = [s[0] for s in Status.choices]
    if v not in valid_statuses:
        raise ValueError(f"Invalid status. Must be one of {valid_statuses}")
    return v
