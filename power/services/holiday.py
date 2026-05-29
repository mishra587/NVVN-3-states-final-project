import holidays
from power.models import Holiday
from core.utils.logger import get_logger



logger = get_logger(__name__)




def bulk_inseart_holidays(start_year, end_year, state=None):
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
        
        logger.info(f"Bulk importing holidays from {start_year} to {end_year} for {'NATIONAL' if not state else state.code}")
        
        # Create holidays object
        years_list = list(range(start_year, end_year + 1))
        
        if state:
            holidays_obj = holidays.India(subdiv=state.code, years=years_list)
            logger.info(f" Using state: {state.code} - {state.name}")
        else:
            holidays_obj = holidays.India(years=years_list)
            logger.info(f"Using national holidays")
        
        # Call model's bulk_create method
        result = Holiday.bulk_create_holidays(
            holidays=holidays_obj,
            state=state,
            chunk_size=500
        )
        
        if result.get('total_created', 0) > 0:
            logger.info(f"Successfully imported {result['total_created']} holiday records")
        else:
            logger.info("No new holiday records were imported")
        
        if result.get('total_skipped', 0) > 0:
            logger.info(f"Skipped {result['total_skipped']} existing holiday records")
        
        return {
            'created': result.get('total_created', 0),
            'skipped': result.get('total_skipped', 0),
            'total': result.get('total_possible', 0),
            'start_year': start_year,
            'end_year': end_year,
            'state_code': state.code if state else 'NATIONAL',
            'years_processed': len(years_list),
            'success': True
        }
        
    except ValueError as e:
        logger.error(f"Validation error: {e}")
        return {
            'created': 0,
            'skipped': 0,
            'total': 0,
            'start_year': start_year,
            'end_year': end_year,
            'state_code': state.code if state else 'NATIONAL',
            'success': False,
            'error': str(e)
        }
        
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        return {
            'created': 0,
            'skipped': 0,
            'total': 0,
            'start_year': start_year,
            'end_year': end_year,
            'state_code': state.code if state else 'NATIONAL',
            'success': False,
            'error': str(e)
        }
