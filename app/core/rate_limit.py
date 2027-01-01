import math
import time

from threading import Lock
from fastapi import HTTPException


class LoginRateLimiter:

    WINDOW_SECONDS = 60
    ACCOUNT_LIMIT = 5
    IP_LIMIT = 60
    MAX_ENTRIES = 10000

    def __init__(self):

        self._entries = {}
        self._lock = Lock()

    def check(self, email: str, ip_address: str):

        now = time.monotonic()

        limits = [
            (("account", email.lower()), self.ACCOUNT_LIMIT),
            (("ip", ip_address), self.IP_LIMIT)
        ]

        with self._lock:

            if len(self._entries) + 2 > self.MAX_ENTRIES:

                self._entries = {
                    key: value
                    for key, value in self._entries.items()
                    if value[1] > now
                }

                if len(self._entries) + 2 > self.MAX_ENTRIES:
                    self._reject(60)

            for key, limit in limits:

                count, expires_at = self._entries.get(
                    key, (0, now + self.WINDOW_SECONDS)
                )

                if expires_at <= now:
                    count = 0
                    expires_at = now + self.WINDOW_SECONDS

                if count >= limit:
                    self._reject(
                        max(1, math.ceil(expires_at - now))
                    )

            for key, _ in limits:

                count, expires_at = self._entries.get(
                    key, (0, now + self.WINDOW_SECONDS)
                )

                if expires_at <= now:
                    count = 0
                    expires_at = now + self.WINDOW_SECONDS

                self._entries[key] = (
                    count + 1,
                    expires_at
                )

    @staticmethod
    def _reject(retry_after):

        raise HTTPException(
            status_code=429,
            detail="Too many login attempts. Try again later.",
            headers={
                "Retry-After": str(retry_after)
            }
        )


login_rate_limiter = LoginRateLimiter()


def get_login_rate_limiter():
    return login_rate_limiter
