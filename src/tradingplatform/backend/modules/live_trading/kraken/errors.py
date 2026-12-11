# Kraken error codes grouped by what StratForge does with them
# (research document 6.4.3 and 6.5.3).

PERMISSION_DENIED = "EGeneral:Permission denied"

KEY_ERRORS = {
    "EAPI:Invalid key",
    "EAPI:Invalid signature",
    PERMISSION_DENIED,
}

TEMPORARY_ERRORS = {
    "EService:Unavailable",
    "EService:Busy",
    "EGeneral:Internal error",
    "EService:Deadline elapsed",
}

RATE_LIMIT_ERRORS = {
    "EAPI:Rate limit exceeded",
    "EOrder:Rate limit exceeded",
}

NONCE_ERRORS = {"EAPI:Invalid nonce"}

KIND_KEY = "key"
KIND_TEMPORARY = "temporary"
KIND_RATE_LIMIT = "rate_limit"
KIND_NONCE = "nonce"
KIND_REJECTED = "rejected"
KIND_UNKNOWN = "unknown"


def classify(code: str) -> str:
    # Kraken sometimes adds detail after the code, e.g. "EGeneral:Invalid arguments:volume".
    base = ":".join(code.split(":")[:2])

    if base in KEY_ERRORS:
        return KIND_KEY
    if base in TEMPORARY_ERRORS:
        return KIND_TEMPORARY
    if base in RATE_LIMIT_ERRORS:
        return KIND_RATE_LIMIT
    if base in NONCE_ERRORS:
        return KIND_NONCE
    if base.startswith("EOrder:") or base.startswith("EGeneral:Invalid arguments") or base.startswith("EFunding:"):
        return KIND_REJECTED
    return KIND_UNKNOWN


class KrakenError(Exception):
    def __init__(self, endpoint: str, codes: list[str]):
        self.endpoint = endpoint
        self.codes = codes
        self.kind = classify(codes[0]) if codes else KIND_UNKNOWN
        super().__init__(f"{endpoint}: {', '.join(codes)}")

    def has(self, code: str) -> bool:
        return any(c == code or c.startswith(code + ":") for c in self.codes)


class KrakenTransportError(Exception):
    # Timeout, broken connection or a response that is not Kraken JSON. For a
    # query this is temporary; for AddOrder the outcome is unknown (6.4.3).
    def __init__(self, endpoint: str, message: str):
        self.endpoint = endpoint
        super().__init__(f"{endpoint}: {message}")


class LiveTradingDisabledError(Exception):
    pass
