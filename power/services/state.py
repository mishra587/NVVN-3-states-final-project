# from typing import List, Dict, Optional
# from ninja.errors import HttpError
# from power.models import State, Status
# from core.utils.logger import get_logger




# # Logger initialize
# logger = get_logger(__name__)

# def get_states(active_only: bool = True,region: Optional[str] = None,zone: Optional[str] = None ) -> List[Dict]:
#     """
#     Function to get all states with optional filters.
    
#     Args:
#         active_only: Only return active states
#         region: Filter by region code (NR, WR, SR, ER, NER)
#         zone: Filter by zone
    
#     Returns:
#         List of state dictionaries with name, code, region, zone, status
    
#     Raises:
#         HttpError: If database error occurs
#     """
#     try:
#         # Build query
#         query = {}
#         if active_only:
#             query['status'] = Status.ACTIVE
#         if region:
#             query['region'] = region
#         if zone:
#             query['zone'] = zone
        
#         logger.debug(f"Fetching states with query: {query}")
        
#         # Direct query
#         states = State.objects.filter(**query).order_by('code')
#         return states
        
#     except Exception as e:
#         logger.error(f"Error fetching states: {str(e)}", exc_info=True)
#         raise HttpError(status_code=500, message=f"Database error while fetching states: {str(e)}")







# from functools import lru_cache

# @lru_cache(maxsize=128)
# def _get_state_cached(state_code=None, state_name=None, merit_code=None):
#     if state_code:
#         normalized_code = state_code.strip().upper()
#         return State.get_by_code(code=normalized_code)

#     if merit_code:
#         return State.get_by_merit_code(merit_code=merit_code.strip().upper())

#     if state_name:
#         return State.get_by_name(state_name).first()

#     logger.warning("No search criteria provided to get_state")
#     return None

# def get_state(state_code: Optional[str] = None, state_name: Optional[str] = None, merit_code: Optional[str] = None) -> Optional[State]:
#     """
#     Function to get a single state by its code, name, or merit code (EXACT MATCH).
    
#     Args:
#         state_code: State code to fetch (e.g., 'DL', 'MH') - exact match
#         state_name: State name to fetch (e.g., 'Delhi', 'Maharashtra') - exact match
#         merit_code: Merit code to fetch (e.g., 'DLI', 'MAH') - exact match
    
#     Returns:
#         State object or None if not found
    
#     Note:
#         Provide only one parameter at a time. All matches are EXACT (case-sensitive).
#     """
#     try:
#         return _get_state_cached(state_code=state_code, state_name=state_name, merit_code=merit_code)
#     except Exception as e:
#         logger.error(f"Error fetching state: {str(e)}", exc_info=True)
#         return None






from typing import Optional, List, Dict
from functools import lru_cache
 
from ninja.errors import HttpError
from power.models import State, Status
from core.utils.logger import get_logger
 
logger = get_logger(__name__)
 
 
# ---------------------------------------------------
# STATES LIST API
# ---------------------------------------------------
def get_states(
    active_only: bool = True,
    region: Optional[str] = None,
    zone: Optional[str] = None
) -> List[Dict]:
    """
    Get list of states with optional filters.
    Returns list of dicts (NOT QuerySet).
    """
    try:
        query = {}
 
        if active_only:
            query["status"] = Status.ACTIVE
 
        if region:
            query["region"] = region
 
        if zone:
            query["zone"] = zone
 
        logger.debug(f"Fetching states with query: {query}")
 
        states = (
            State.objects
            .filter(**query)
            .order_by("code")
            .values("name", "code", "region", "zone", "status")
        )
 
        return list(states)
 
    except Exception as e:
        logger.error(f"Error fetching states: {str(e)}", exc_info=True)
        raise HttpError(
            status_code=500,
            message=f"Database error while fetching states: {str(e)}"
        )
 
 
# ---------------------------------------------------
# INTERNAL CACHE FUNCTION
# ---------------------------------------------------
@lru_cache(maxsize=128)
def _get_state_cached(
    state_code: Optional[str] = None,
    state_name: Optional[str] = None,
    merit_code: Optional[str] = None
) -> Optional[State]:
 
    if state_code:
        normalized_code = state_code.strip().upper()
        return State.objects.filter(code=normalized_code).first()
 
    if merit_code:
        return State.objects.filter(
            merit_code=merit_code.strip().upper()
        ).first()
 
    if state_name:
        return State.objects.filter(
            name__iexact=state_name.strip()
        ).first()
 
    logger.warning("No search criteria provided to get_state")
    return None
 
 
# ---------------------------------------------------
# PUBLIC FUNCTION
# ---------------------------------------------------
def get_state(
    state_code: Optional[str] = None,
    state_name: Optional[str] = None,
    merit_code: Optional[str] = None
) -> Optional[State]:
    """
    Get single state by code, name, or merit_code.
    Exact match logic with safe caching.
    """
    try:
        return _get_state_cached(
            state_code=state_code,
            state_name=state_name,
            merit_code=merit_code
        )
    except Exception as e:
        logger.error(f"Error fetching state: {str(e)}", exc_info=True)
        return None
