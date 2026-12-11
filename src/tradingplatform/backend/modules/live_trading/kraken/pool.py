import threading

from modules.live_trading.credentials.crypto import decrypt_credentials
from modules.live_trading.kraken.client import KrakenRestClient
from modules.live_trading.kraken.signing import NonceCounter


class NoLinkedAccount(Exception):
    pass


class ClientPool:
    # Hands out Kraken clients with the decrypted key of a user. Every part of
    # the worker (jobs, order sender, executions listener) shares one nonce
    # counter per user, because the nonce must keep rising per key (6.4.3).
    def __init__(self, credentials, api_log, private_key: bytes, client_factory=KrakenRestClient):
        self._credentials = credentials
        self._api_log = api_log
        self._private_key = private_key
        self._client_factory = client_factory
        self._nonces: dict[int, NonceCounter] = {}
        self._lock = threading.Lock()

    def _nonce(self, user_id: int) -> NonceCounter:
        with self._lock:
            return self._nonces.setdefault(int(user_id), NonceCounter())

    def client(self, user_id: int):
        encrypted = self._credentials.get_encrypted(user_id)
        if encrypted is None:
            raise NoLinkedAccount("No Kraken account linked.")

        api_key, api_secret = decrypt_credentials(self._private_key, encrypted)
        return self._client_factory(
            api_key=api_key,
            api_secret=api_secret,
            nonce=self._nonce(user_id),
            api_log=lambda entry: self._api_log.insert(user_id, entry),
        )

    def public_client(self):
        return self._client_factory()
