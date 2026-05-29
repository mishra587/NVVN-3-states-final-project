from django_redis import get_redis_connection


class RedisLock:

    def __init__(self, key: str, timeout: int = 60 * 60 * 6):
        self.redis = get_redis_connection("default")
        self.key = key
        self.timeout = timeout
        self.lock = None

    def acquire(self) -> bool:
        self.lock = self.redis.lock(
            self.key,
            timeout=self.timeout
        )
        return self.lock.acquire(blocking=False)

    def release(self) -> None:
        if self.lock and self.lock.locked():
            self.lock.release()
