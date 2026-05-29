from ninja.security import HttpBearer
from .auth import JWTAuth
from .permissions import IsAdminUser, IsAccessValid, IsStateUser

from functools import wraps
from typing import Callable
import inspect

# Auth dependency
api_auth = JWTAuth()

def get_current_user(request):
    return request.auth

def is_admin(func: Callable):
    @wraps(func)
    def wrapper(request, *args, **kwargs):
        IsAdminUser(request).check()
        return func(request, *args, **kwargs)
    # Fix for Django Ninja path parameter warning
    wrapper.__signature__ = inspect.signature(func)
    return wrapper

def has_valid_access(func: Callable):
    @wraps(func)
    def wrapper(request, *args, **kwargs):
        IsAccessValid(request).check()
        return func(request, *args, **kwargs)
    wrapper.__signature__ = inspect.signature(func)
    return wrapper

def has_state_access(state_code: str = None):
    def decorator(func: Callable):
        @wraps(func)
        def wrapper(request, *args, **kwargs):
            code = state_code or kwargs.get('state_code')
            IsStateUser(request, code).check()
            return func(request, *args, **kwargs)
        wrapper.__signature__ = inspect.signature(func)
        return wrapper
    return decorator
