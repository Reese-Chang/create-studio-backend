import time
from django.core.cache import cache
from rest_framework.exceptions import Throttled

LOCKOUT_THRESHOLD = 5
LOCKOUT_DURATION = 15 * 60  # 15 minutes in seconds


def get_client_ip(request) -> str:
    """
    Extracts client IP from X-Forwarded-For header (trusted because InternalTokenMiddleware passed).
    """
    x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if x_forwarded_for:
        return x_forwarded_for.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "127.0.0.1")


def get_cache_key(username: str, ip: str) -> str:
    clean_username = username.strip().lower()
    return f"login_throttle:{clean_username}:{ip}"


def check_login_lockout(username: str, ip: str):
    """
    Checks if this username + IP pair is currently locked out.
    Raises Throttled if locked.
    """
    key = get_cache_key(username, ip)
    data = cache.get(key)
    if data:
        failures = data.get("failures", 0)
        lock_until = data.get("lock_until", 0)
        now = time.time()

        if lock_until > now:
            remaining = int(lock_until - now)
            raise Throttled(wait=remaining, detail=f"嘗試次數過多，請於 {remaining} 秒後再試")
        elif failures >= LOCKOUT_THRESHOLD and lock_until == 0:
            # First time reaching lockout
            lock_until = now + LOCKOUT_DURATION
            cache.set(key, {"failures": failures, "lock_until": lock_until}, LOCKOUT_DURATION)
            raise Throttled(wait=LOCKOUT_DURATION, detail=f"嘗試次數過多，請於 {LOCKOUT_DURATION} 秒後再試")


def record_login_failure(username: str, ip: str):
    """
    Increments failure count and locks out for 15 minutes if reaching 5 attempts.
    """
    key = get_cache_key(username, ip)
    now = time.time()
    data = cache.get(key) or {"failures": 0, "lock_until": 0}

    data["failures"] += 1
    if data["failures"] >= LOCKOUT_THRESHOLD:
        data["lock_until"] = now + LOCKOUT_DURATION
        cache.set(key, data, LOCKOUT_DURATION)
    else:
        # Keep window for tracking attempts
        cache.set(key, data, LOCKOUT_DURATION)


def clear_login_failures(username: str, ip: str):
    """
    Clears failure count upon successful authentication.
    """
    key = get_cache_key(username, ip)
    cache.delete(key)
