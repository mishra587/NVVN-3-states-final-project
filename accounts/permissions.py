from functools import wraps
from typing import Any, Callable
import inspect
from django.utils import timezone
from ninja.errors import HttpError
from .models import User

class BasePermission:
    def __init__(self, request):
        self.request = request
        self.user = getattr(request, 'auth', None) or getattr(request, 'user', None)

    def check(self) -> bool:
        raise NotImplementedError()

class IsAuthenticated(BasePermission):
    def check(self) -> bool:
        if not self.user or not self.user.is_authenticated:
            raise HttpError(401, "Unauthorized")
        return True

class IsAdminUser(BasePermission):
    def check(self) -> bool:
        if not self.user or not (self.user.is_staff or self.user.is_superuser):
            raise HttpError(403, "Forbidden: Admin access required")
        return True

class IsSuperUser(BasePermission):
    def check(self) -> bool:
        if not self.user or not self.user.is_superuser:
            raise HttpError(403, "Forbidden: Superuser access required")
        return True

class IsAccessValid(BasePermission):
    def check(self) -> bool:
        if not self.user:
            raise HttpError(401, "Unauthorized")
        
        # Staff/Superuser always have access
        if self.user.is_staff or self.user.is_superuser:
            return True
            
        if not self.user.is_access_valid:
            raise HttpError(403, "Access expired. Please contact admin.")
        return True

class IsStateUser(BasePermission):
    def __init__(self, request, state_code: str = None):
        super().__init__(request)
        self.state_code = state_code

    def check(self) -> bool:
        if not self.user:
            raise HttpError(401, "Unauthorized")
            
        # Admin/Superuser can access all states
        if self.user.is_staff or self.user.is_superuser:
            return True
            
        if not self.user.states.exists():
            raise HttpError(403, "User has no assigned states")
            
        if self.state_code:
            assigned_codes = [s.code.upper() for s in self.user.states.all()]
            if self.state_code.strip().upper() not in assigned_codes:
                raise HttpError(403, f"Access denied for state: {self.state_code}")
            
        return True

# Decorators
def admin_required(func: Callable):
    @wraps(func)
    def wrapper(request, *args, **kwargs):
        IsAdminUser(request).check()
        return func(request, *args, **kwargs)
    wrapper.__signature__ = inspect.signature(func)
    return wrapper

def superuser_required(func: Callable):
    @wraps(func)
    def wrapper(request, *args, **kwargs):
        IsSuperUser(request).check()
        return func(request, *args, **kwargs)
    wrapper.__signature__ = inspect.signature(func)
    return wrapper

def access_valid_required(func: Callable):
    @wraps(func)
    def wrapper(request, *args, **kwargs):
        IsAccessValid(request).check()
        return func(request, *args, **kwargs)
    wrapper.__signature__ = inspect.signature(func)
    return wrapper

def state_access_required(state_code: str = None):
    def decorator(func: Callable):
        @wraps(func)
        def wrapper(request, *args, **kwargs):
            code = state_code or kwargs.get('state_code')
            IsStateUser(request, code).check()
            return func(request, *args, **kwargs)
        wrapper.__signature__ = inspect.signature(func)
        return wrapper
    return decorator

# Decorator support
def permission_required(permission_class: type, **kwargs):
    def decorator(func: Callable):
        @wraps(func)
        def wrapper(request, *args, **inner_kwargs):
            permission = permission_class(request, **kwargs)
            permission.check()
            return func(request, *args, **inner_kwargs)
        wrapper.__signature__ = inspect.signature(func)
        return wrapper
    return decorator
