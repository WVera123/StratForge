import base64
import hashlib
import hmac
import threading
import time


def sign_request(url_path: str, nonce: str, post_data: str, secret_b64: str) -> str:
    # Kraken REST authentication: HMAC-SHA512 of the URI path plus
    # SHA256(nonce + POST data), keyed with the base64-decoded API secret.
    sha256 = hashlib.sha256((nonce + post_data).encode()).digest()
    mac = hmac.new(base64.b64decode(secret_b64), url_path.encode() + sha256, hashlib.sha512)
    return base64.b64encode(mac.digest()).decode()


class NonceCounter:
    # Every private request needs a nonce that is higher than the previous one
    # for the same key. Kraken advises a counter with a lock instead of the bare
    # clock when threads share a key (research document 6.4.3).
    def __init__(self, clock=time.time):
        self._clock = clock
        self._last = 0
        self._lock = threading.Lock()

    def next(self) -> str:
        with self._lock:
            self._last = max(int(self._clock() * 1000), self._last + 1)
            return str(self._last)
