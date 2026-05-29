from ninja.security import HttpBearer
from .models import User
from .utils.jwt_helper import verify_token
from ninja.errors import HttpError
from django.utils import timezone

class JWTAuth(HttpBearer):
    def authenticate(self, request, token: str):
        # Strip potential quotes
        token = token.strip().strip('"').strip("'")
        
        payload = verify_token(token)
        if not payload:
            return None
        
        user_id = payload.get("user_id")
        session_id = payload.get("session_id")
        try:
            user = User.objects.prefetch_related('states').get(id=user_id)
            if not user.is_active:
                return None
            
            # Attach user and session to request
            request.user = user
            request.session_id = session_id
            return user
        except User.DoesNotExist:
            return None

def get_auth_user(request):
    user = getattr(request, 'auth', None)
    if not user:
        raise HttpError(401, "Unauthorized")
    return user
