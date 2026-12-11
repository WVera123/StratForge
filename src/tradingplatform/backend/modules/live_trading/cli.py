import argparse
import getpass
import json
import os
import sys
from decimal import Decimal
from pathlib import Path

from modules.live_trading import config  # noqa: F401  (loads backend/.env)
from modules.live_trading import operations
from modules.live_trading.contract import ContractRun
from modules.live_trading.credentials.crypto import generate_keypair
from modules.live_trading.kraken.client import KrakenRestClient
from modules.live_trading.kraken.pairs import PairCatalog
from modules.live_trading.kraken.permissions import WITHDRAW_LABEL, check_key

# Quick checks with the developer's own Kraken key, without the API, the
# worker or the database. The key is read from KRAKEN_API_KEY and
# KRAKEN_API_SECRET, or asked for without echo. It is never written anywhere.


def _client() -> KrakenRestClient:
    api_key = os.environ.get("KRAKEN_API_KEY") or getpass.getpass("Kraken API key: ")
    api_secret = os.environ.get("KRAKEN_API_SECRET") or getpass.getpass("Kraken private key: ")
    return KrakenRestClient(api_key=api_key.strip(), api_secret=api_secret.strip())


def _print(value) -> None:
    print(json.dumps(value, indent=2, default=str))


def generate_keys(args) -> int:
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    private_path, public_path = out / "kraken_key_private.pem", out / "kraken_key_public.pem"

    if private_path.exists() and not args.force:
        print(f"{private_path} already exists. Keys encrypted with it would become unreadable; use --force to replace.")
        return 1

    private_pem, public_pem = generate_keypair()
    private_path.write_bytes(private_pem)
    public_path.write_bytes(public_pem)
    try:
        os.chmod(private_path, 0o600)
    except OSError:
        pass

    print("Add to src/tradingplatform/backend/.env (keep the private key out of git):")
    print(f"KRAKEN_KEY_PUBLIC_KEY_FILE={public_path}")
    print(f"KRAKEN_KEY_PRIVATE_KEY_FILE={private_path}")
    return 0


def check_key_command(args) -> int:
    client = _client()
    try:
        result = check_key(client, PairCatalog(client).get(args.symbol))
    finally:
        client.close()

    _print({
        "valid": result.valid,
        "error": result.error,
        "can_withdraw": result.can_withdraw,
        "permissions": result.permissions,
        "missing": result.missing,
        "acceptable_for_stratforge": result.acceptable,
    })
    if result.can_withdraw:
        print(f"\nThis key has '{WITHDRAW_LABEL}'. StratForge will refuse it.")
    return 0 if result.acceptable else 1


def fees_command(args) -> int:
    client = _client()
    try:
        _print(operations.fetch_fees(client, PairCatalog(client), args.symbol))
    finally:
        client.close()
    return 0


def validate_order_command(args) -> int:
    client = _client()
    try:
        result = operations.validate_order(client, PairCatalog(client), args.symbol, args.side, Decimal(args.amount))
    finally:
        client.close()
    _print(result)
    return 0 if result["valid"] else 1


def contract_command(args) -> int:
    client = _client()
    try:
        run = ContractRun(client, args.symbol, Decimal(args.amount))
        checks = run.run()
    finally:
        client.close()

    width = max(len(check.name) for check in checks)
    for check in checks:
        codes = f"  [{', '.join(check.codes)}]" if check.codes else ""
        print(f"{'PASS' if check.passed else 'FAIL'}  {check.name.ljust(width)}  {check.detail}{codes}")
    print()
    print(f"{sum(c.passed for c in checks)} of {len(checks)} checks passed. Nothing was traded.")
    return 0 if run.passed else 1


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m modules.live_trading.cli", description="StratForge Automated Trading")
    commands = parser.add_subparsers(dest="command", required=True)

    keys = commands.add_parser("generate-keys", help="Create the key pair that encrypts Kraken keys.")
    keys.add_argument("--out", default="secrets")
    keys.add_argument("--force", action="store_true")
    keys.set_defaults(func=generate_keys)

    check = commands.add_parser("check-key", help="Check the rights of a Kraken key.")
    check.add_argument("--symbol", default="BTC/USD")
    check.set_defaults(func=check_key_command)

    fees = commands.add_parser("fees", help="Show the actual fee tier (TradeVolume).")
    fees.add_argument("--symbol", default="BTC/USD")
    fees.set_defaults(func=fees_command)

    validate = commands.add_parser("validate-order", help="Let Kraken validate a market order. Nothing is traded.")
    validate.add_argument("--symbol", default="BTC/USD")
    validate.add_argument("--side", choices=sorted(operations.SIDES), default="buy")
    validate.add_argument("--amount", default="10", help="Order value in the quote currency.")
    validate.set_defaults(func=validate_order_command)

    contract = commands.add_parser(
        "contract", help="Contract tests against the real Kraken API (validate=true only). Nothing is traded.")
    contract.add_argument("--symbol", default="BTC/USD")
    contract.add_argument("--amount", default="10", help="Order value in the quote currency.")
    contract.set_defaults(func=contract_command)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
