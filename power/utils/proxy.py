import os

def get_proxies():
    """
    Read proxy configuration from .env
    """
    use_proxy = os.getenv("UseProxy", "false").lower() == "true"

    if not use_proxy:
        return None

    proxies = {
        "http": os.getenv("http_proxy"),
        "https": os.getenv("https_proxy"),
    }

    return proxies
