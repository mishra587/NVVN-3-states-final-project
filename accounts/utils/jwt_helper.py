import base64
import hmac
import hashlib
import json
import datetime
import os

SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "your-secret-key")

def _b64_encode(data):
    return base64.urlsafe_b64encode(data).decode('utf-8').rstrip('=')

def _b64_decode(data):
    padding = '=' * (4 - (len(data) % 4))
    return base64.urlsafe_b64decode(data + padding)

def _create_token(user_id, exp_delta, session_id=None):
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "user_id": user_id,
        "session_id": session_id,
        "exp": int((datetime.datetime.now(datetime.timezone.utc) + exp_delta).timestamp())
    }
    
    encoded_header = _b64_encode(json.dumps(header).encode('utf-8'))
    encoded_payload = _b64_encode(json.dumps(payload).encode('utf-8'))
    
    message = f"{encoded_header}.{encoded_payload}"
    signature = hmac.new(
        SECRET_KEY.encode('utf-8'),
        message.encode('utf-8'),
        hashlib.sha256
    ).digest()
    
    encoded_signature = _b64_encode(signature)
    return f"{message}.{encoded_signature}"

def create_access_token(user_id, session_id=None):
    return _create_token(user_id, datetime.timedelta(minutes=120), session_id=session_id)

def create_refresh_token(user_id, session_id=None):
    return _create_token(user_id, datetime.timedelta(days=7), session_id=session_id)

def verify_token(token):
    try:
        header_b64, payload_b64, signature_b64 = token.split('.')
        message = f"{header_b64}.{payload_b64}"
        
        expected_signature = hmac.new(
            SECRET_KEY.encode('utf-8'),
            message.encode('utf-8'),
            hashlib.sha256
        ).digest()
        
        if not hmac.compare_digest(_b64_encode(expected_signature), signature_b64):
            return None
            
        payload = json.loads(_b64_decode(payload_b64))
        
        if payload.get('exp', 0) < int(datetime.datetime.now(datetime.timezone.utc).timestamp()):
            return None
            
        return payload
    except Exception:
        return None
