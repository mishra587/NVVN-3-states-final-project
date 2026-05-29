import os
import secrets


import logging
import redis
from django.conf import settings
from django.core.mail import send_mail

logger = logging.getLogger(__name__)

# Constants
OTP_TIMEOUT_SECONDS = 300  # 5 minutes
MAX_OTP_ATTEMPTS = 5
RATE_LIMIT_TIMEOUT = 900   # 15 minutes lockout if max attempts reached

class OTPManager:
    """
    Manages generation, secure storage (Redis), and validation of OTPs.
    """
    
    @staticmethod
    def _redis_client():
        """Returns a Redis client based on REDIS_URL env setting."""
        redis_url = getattr(settings, 'REDIS_URL', None) or os.getenv('REDIS_URL', 'redis://redis:6379/0')
        return redis.from_url(redis_url)
    
    @staticmethod
    def generate_otp() -> str:
        """Generates a secure 6-digit numeric OTP."""
        return str(secrets.randbelow(1000000)).zfill(6)
    
    @staticmethod
    def _get_cache_key(user_id: str, action: str) -> str:
        return f"otp_{action}_{user_id}"
    
    @staticmethod
    def _get_attempts_key(user_id: str, action: str) -> str:
        return f"otp_attempts_{action}_{user_id}"
    
    @classmethod
    def create_and_send_otp(cls, user_id: str, email: str, action: str) -> bool:
        """
        Creates an OTP, stores it in Redis, and sends an email.
        Enforces a rate limit if max attempts are exceeded.
        """
        r = cls._redis_client()
        attempts_key = cls._get_attempts_key(user_id, action)
        attempts = int(r.get(attempts_key) or 0)
        
        if attempts >= MAX_OTP_ATTEMPTS:
            logger.warning(f"OTP rate limit exceeded for {user_id} on {action}.")
            raise ValueError("Too many failed OTP attempts. Please try again after 15 minutes.")
        
        # Generate and store OTP
        otp_code = cls.generate_otp()
        cache_key = cls._get_cache_key(user_id, action)
        r.set(cache_key, otp_code, ex=OTP_TIMEOUT_SECONDS)
        
        # Send email
        subject = f"Your Verification OTP Code"
        if action == "PASSWORD_RESET":
            subject = "Super Admin Password Reset OTP"
        elif action == "PROFILE_UPDATE":
            subject = "Super Admin Profile Update OTP"
        
        message = (
            f"Hello,\n\n"
            f"Your OTP code is: {otp_code}\n\n"
            f"This code will expire in 5 minutes. Do not share this code with anyone.\n\n"
            f"Regards,\nNVVN System Admin"
        )
        
        try:
            send_mail(
                subject=subject,
                message=message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[email],
                fail_silently=False,
            )
            logger.info(f"OTP sent successfully to {email} for {user_id} ({action})")
            return True
        except Exception as e:
            logger.error(f"Failed to send OTP email to {email}: {str(e)}")
            # Cleanup OTP on failure
            r.delete(cache_key)
            raise Exception("Failed to send OTP email. Please verify SMTP configuration.")
    
    @classmethod
    def verify_otp(cls, user_id: str, action: str, provided_otp: str) -> bool:
        """
        Verifies the provided OTP against the cached OTP in Redis.
        Deletes the OTP from cache immediately upon successful verification.
        Tracks failed attempts and locks out if exceeded.
        """
        r = cls._redis_client()
        attempts_key = cls._get_attempts_key(user_id, action)
        attempts = int(r.get(attempts_key) or 0)
        
        if attempts >= MAX_OTP_ATTEMPTS:
            raise ValueError("Too many failed OTP attempts. Please request a new OTP later.")
        
        cache_key = cls._get_cache_key(user_id, action)
        stored_otp = r.get(cache_key)
        
        if not stored_otp:
            raise ValueError("OTP has expired or does not exist. Please request a new one.")
        
        stored_otp = stored_otp.decode()
        if stored_otp == provided_otp:
            # Success! Delete OTP and reset attempts.
            r.delete(cache_key)
            r.delete(attempts_key)
            return True
        else:
            # Increment failed attempts
            r.set(attempts_key, attempts + 1, ex=RATE_LIMIT_TIMEOUT)
            raise ValueError("Invalid OTP provided.")



