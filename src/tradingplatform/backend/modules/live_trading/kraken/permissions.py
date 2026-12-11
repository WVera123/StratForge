import uuid
from dataclasses import dataclass, field

from modules.live_trading.kraken.errors import KIND_KEY, PERMISSION_DENIED, KrakenError

# Permissions StratForge needs, with the label Kraken shows when a key is
# created (research document 6.3.6).
REQUIRED_PERMISSIONS = {
    "query_funds": "Query Funds",
    "query_open_orders": "Query Open Orders & Trades",
    "query_closed_orders": "Query Closed Orders & Trades",
    "create_orders": "Create & Modify Orders",
    "cancel_orders": "Cancel & Close Orders",
    "websocket": "Access WebSockets API",
}

WITHDRAW_LABEL = "Withdraw Funds"

# Probe values for WithdrawInfo: a withdrawal key that does not exist, so the
# call can never lead to a withdrawal.
WITHDRAW_PROBE = {"asset": "XBT", "key": "stratforge-permission-check", "amount": "0.0001"}


@dataclass
class KeyCheckResult:
    valid: bool
    can_withdraw: bool = False
    permissions: dict[str, bool] = field(default_factory=dict)
    error: str | None = None

    @property
    def missing(self) -> list[str]:
        return [REQUIRED_PERMISSIONS[name] for name, granted in self.permissions.items() if not granted]

    @property
    def acceptable(self) -> bool:
        return self.valid and not self.can_withdraw and not self.missing


def _granted(call) -> bool:
    # Permission denied means the key lacks the right. Any other Kraken error
    # (unknown order, insufficient funds, invalid arguments) is only raised
    # after the permission check, so the right is there.
    try:
        call()
    except KrakenError as error:
        if error.has(PERMISSION_DENIED):
            return False
        if error.kind == KIND_KEY:
            raise
    return True


def check_key(client, probe_pair) -> KeyCheckResult:
    # Runs when a key is linked (6.3.6). Transport errors are not caught: if
    # Kraken can not be reached, the key is not linked.
    try:
        query_funds = _granted(client.balance)
    except KrakenError as error:
        return KeyCheckResult(valid=False, error=", ".join(error.codes))

    can_withdraw = _granted(lambda: client.withdraw_info(**WITHDRAW_PROBE))

    permissions = {
        "query_funds": query_funds,
        "query_open_orders": _granted(client.open_orders),
        "query_closed_orders": _granted(client.closed_orders),
        # validate=true: Kraken checks the order but never trades it.
        "create_orders": _granted(lambda: client.add_order(
            probe_pair.altname, "buy", str(probe_pair.ordermin), uuid.uuid4().hex[:18], validate=True,
        )),
        # A random cl_ord_id: there is nothing to cancel, only the right is tested.
        "cancel_orders": _granted(lambda: client.cancel_order(uuid.uuid4().hex[:18])),
        "websocket": _granted(client.websocket_token),
    }

    return KeyCheckResult(valid=True, can_withdraw=can_withdraw, permissions=permissions)
