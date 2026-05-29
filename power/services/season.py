from power.models import Season, State
from power.models.season import ClimateType, RainfallIntensity, SeasonName
from core.utils.logger import get_logger

logger = get_logger(__name__)





def bulk_insert_seasons(start_year, end_year, state=None):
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
        
        # Define season definitions
        season_definitions = [
            {
                'season': SeasonName.WINTER,
                'start_month': 12,
                'end_month': 2,
                'min_temp': 10,
                'max_temp': 25,
                'climate_type': ClimateType.SEMI_ARID,
                'rainfall_intensity': RainfallIntensity.LOW,
                'priority': 1,
                'description': 'Winter season',
                'is_peak_tourism': False,
            },
            {
                'season': SeasonName.SUMMER,
                'start_month': 3,
                'end_month': 5,
                'min_temp': 25,
                'max_temp': 40,
                'climate_type': ClimateType.ARID,
                'rainfall_intensity': RainfallIntensity.VERY_LOW,
                'priority': 2,
                'description': 'Summer season',
                'is_peak_tourism': False,
            },
            {
                'season': SeasonName.MONSOON,
                'start_month': 6,
                'end_month': 9,
                'min_temp': 25,
                'max_temp': 35,
                'climate_type': ClimateType.TROPICAL,
                'rainfall_intensity': RainfallIntensity.HIGH,
                'priority': 3,
                'description': 'Monsoon season',
                'is_peak_tourism': False,
            },
            {
                'season': SeasonName.POST_MONSOON,
                'start_month': 10,
                'end_month': 11,
                'min_temp': 20,
                'max_temp': 30,
                'climate_type': ClimateType.HUMID,
                'rainfall_intensity': RainfallIntensity.MODERATE,
                'priority': 4,
                'description': 'Post-monsoon season',
                'is_peak_tourism': True,
            },
        ]
        
        # Customize based on state if provided
        if state:
            if state.region in ['NR', 'WR']:  # North/West India
                season_definitions[0].update({
                    'min_temp': 5,
                    'max_temp': 20,
                    'description': 'Cold winter with fog',
                    'is_peak_tourism': True,
                })
                season_definitions[1].update({
                    'max_temp': 42,
                    'description': 'Hot summer',
                })
            
            elif state.region in ['SR']:  # South India
                season_definitions[0].update({
                    'min_temp': 15,
                    'max_temp': 30,
                    'description': 'Mild winter',
                })
                season_definitions[1].update({
                    'min_temp': 25,
                    'max_temp': 38,
                    'description': 'Hot and humid summer',
                })
                season_definitions[2].update({
                    'rainfall_intensity': RainfallIntensity.VERY_HIGH,
                    'description': 'Heavy monsoon',
                })
            
            elif state.region in ['ER', 'NER']:  # East/North-East
                season_definitions[2].update({
                    'rainfall_intensity': RainfallIntensity.VERY_HIGH,
                    'description': 'Very heavy monsoon',
                })
            
            # Hill states special cases
            if state.code in ['HP', 'UK', 'JK', 'SK']:
                season_definitions[0].update({
                    'min_temp': -5,
                    'max_temp': 10,
                    'description': 'Harsh winter with heavy snowfall',
                    'is_peak_tourism': True,
                })
            
            # Coastal states
            if state.code in ['GA', 'KL', 'TN', 'AP', 'OD', 'WB']:
                season_definitions[1].update({
                    'climate_type': ClimateType.COASTAL,
                    'description': 'Humid coastal summer',
                })
        
        logger.info(f"Bulk inserting seasons from {start_year} to {end_year} for {'GLOBAL' if not state else state.code}")
        
        # Call model's bulk_create_seasons method
        result = Season.bulk_create_seasons(
            start_year=start_year,
            end_year=end_year,
            state=state,
            season_definitions=season_definitions
        )
        
        if result.get('created', 0) > 0:
            logger.info(f"Successfully inserted {result['created']} season records")
        else:
            logger.info("No new season records were inserted")
        
        return result
        
    except ValueError as e:
        logger.error(f"Validation error: {e}")
        return {
            'created': 0,
            'total': 0,
            'start_year': start_year,
            'end_year': end_year,
            'state_code': state.code if state else 'GLOBAL',
            'success': False,
            'error': str(e)
        }
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        return {
            'created': 0,
            'total': 0,
            'start_year': start_year,
            'end_year': end_year,
            'state_code': state.code if state else 'GLOBAL',
            'success': False,
            'error': str(e)
        }
