from datetime import datetime, timezone

from modules.live_trading import config
from modules.live_trading.credentials.crypto import encrypt_credentials
from modules.live_trading.kraken.client import KrakenRestClient
from modules.live_trading.kraken.errors import KrakenTransportError
from modules.live_trading.kraken.pairs import PairCatalog
from modules.live_trading.kraken.permissions import WITHDRAW_LABEL, check_key

# Pair used to test the "Create & Modify Orders" right with validate=true.
PROBE_SYMBOL = "BTC/USD"


class CredentialRejected(Exception):
    def __init__(self, message: str, missing: list[str] | None = None):
        self.message = message
        self.missing = missing or []
        super().__init__(message)


class KrakenUnreachable(Exception):
    pass


class CredentialService:
    # Linking and unlinking a Kraken key (research document 6.3.6, AT-02).
    # Runs in the API, which can encrypt but never decrypt.
    def __init__(self, repository, api_log_repository, client_factory=KrakenRestClient, public_key=None):
        self._repository = repository
        self._api_log = api_log_repository
        self._client_factory = client_factory
        self._public_key = public_key

    def status(self, user_id: int) -> dict:
        row = self._repository.get_status(user_id)
        if row is None:
            return {"linked": False}
        return {
            "linked": True,
            "exchange": row["exchange"],
            "key_suffix": row["key_suffix"],
            "permissions": row["permissions"],
            "linked_at": row["linked_at"],
        }

    def link(self, user_id: int, api_key: str, api_secret: str) -> dict:
        api_key, api_secret = api_key.strip(), api_secret.strip()
        if not api_key or not api_secret:
            raise CredentialRejected("API key and private key are both required.")

        # The plaintext key is only used for this check, before the worker
        # ever sees it, so its nonces can not clash with the worker's.
        client = self._client_factory(
            api_key=api_key,
            api_secret=api_secret,
            api_log=lambda entry: self._api_log.insert(user_id, entry),
        )
        try:
            probe_pair = PairCatalog(client).get(PROBE_SYMBOL)
            result = check_key(client, probe_pair)
        except KrakenTransportError as error:
            raise KrakenUnreachable(str(error)) from error
        finally:
            client.close()

        if not result.valid:
            raise CredentialRejected(f"Kraken does not accept this key ({result.error}).")
        if result.can_withdraw:
            raise CredentialRejected(
                f"This key has the right '{WITHDRAW_LABEL}'. Create a new key without it: "
                "StratForge only links keys that can not withdraw money."
            )
        if result.missing:
            raise CredentialRejected("This key is missing required rights.", result.missing)

        public_key = self._public_key or config.credential_public_key()
        encrypted = encrypt_credentials(public_key, api_key, api_secret)
        self._repository.save(user_id, api_key[-4:], encrypted, result.permissions, datetime.now(timezone.utc))

        return self.status(user_id)

    def unlink(self, user_id: int) -> bool:
        # The encrypted key is deleted at once. The user should also revoke
        # the key on Kraken (6.3.6).
        return self._repository.delete(user_id)
