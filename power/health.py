from django.http import JsonResponse
from django.db import connection
from django_redis import get_redis_connection

def get_system_health():
    """
    Core logic to check system health.
    Returns a dictionary with status and service details.
    """
    health_status = {
        "status": "healthy",
        "services": {
            "database": "disconnected",
            "redis": "disconnected"
        }
    }
    
    # Check database
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        health_status["services"]["database"] = "connected"
    except Exception:
        health_status["status"] = "unhealthy"
    
    # Check redis
    try:
        redis_conn = get_redis_connection("default")
        redis_conn.ping()
        health_status["services"]["redis"] = "connected"
    except Exception:
        health_status["status"] = "unhealthy"
        
    return health_status

def health_check(request):
    """
    Django view for health check (used by Docker/Load Balancers).
    """
    data = get_system_health()
    status_code = 200 if data["status"] == "healthy" else 503
    return JsonResponse(data, status=status_code)
