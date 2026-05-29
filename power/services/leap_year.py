from power.models import LeapYear
from core.utils.logger import get_logger



logger = get_logger(__name__)




def bulk_create_leap_years(start_year, end_year):
    try:
        # Input validation
        if not isinstance(start_year, int) or not isinstance(end_year, int):
            error_msg = f"Years must be integers, got {type(start_year)} and {type(end_year)}"
            logger.error(f"{error_msg}")
            raise ValueError(error_msg)
        
        if start_year > end_year:
            error_msg = f"Start year ({start_year}) cannot be greater than end year ({end_year})"
            logger.error(f"{error_msg}")
            raise ValueError(error_msg)
        
        if start_year < 1900 or end_year > 2100:
            error_msg = f"Years must be between 1900 and 2100, got {start_year}-{end_year}"
            logger.error(f"{error_msg}")
            raise ValueError(error_msg)
        
        logger.info(f"Bulk creating leap years from {start_year} to {end_year}")
        
        # Use model's bulk_create_years method
        try:
            created_objects = LeapYear.bulk_create_years(start_year, end_year)
        except Exception as e:
            logger.error(f"Database error in bulk_create_years: {e}")
            raise ValueError(f"Database error while creating leap years: {e}")
        
        result = {
            'created': len(created_objects),
            'total': end_year - start_year + 1,
            'start_year': start_year,
            'end_year': end_year,
            'success': True
        }
        
        logger.info(f"Created {result['created']} leap year records out of {result['total']} years")
        return result
        
    except ValueError as e:
        # Re-raise ValueError with the same message
        logger.error(f"Validation error: {e}")
        raise ValueError(str(e))
        
    except Exception as e:
        # Catch any other unexpected errors
        logger.error(f"Unexpected error: {e}")
        raise ValueError(f"Unexpected error while creating leap years: {e}")
