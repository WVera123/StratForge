# StratForge Automated Trading – Proof of Concept

Backend-only Proof of Concept for Automated Trading (research document `../automated trading onderzoek.md`, chapter 10, phases 3 to 5). It reuses the StratForge backend (database, login, 2FA, and later the strategies and execution core). It does not copy that code. The frontend (phase 6) is built once this PoC has worked.

| Phase | Status | Content |
| ----- | ------ | ------- |
| 3 | Done: tested with a fake exchange and a real key | Kraken Trading Client, linking and encrypting the key, fee tier (`TradeVolume`), orders only validated (`validate=true`) |
| 4 | To do | Order lifecycle, Execution Listener, Risk Manager, reconciliation, heartbeat, notifications |
| 5 | To do | Real small orders on the developer's own account, with a shadow session |

## Structure

```
at_poc/
  __init__.py          puts src/tradingplatform/backend on the import path
  config.py            settings; reads backend/.env
  kraken/
    signing.py         HMAC-SHA512 signature, nonce counter with lock
    errors.py          Kraken error codes grouped by what to do with them (6.5.3)
    client.py          REST client: retries for queries, never for AddOrder, API log without key/signature
    pairs.py           BTC/USD -> XBTUSD, ordermin/costmin, volume rounding
    permissions.py     rights check when a key is linked (6.3.6)
  credentials/
    crypto.py          RSA-OAEP + AES-GCM: API encrypts, only the worker decrypts
    service.py         link / unlink / status
  repositories.py      exchange_credentials, exchange_jobs, exchange_api_log
  operations.py        fee tier and order validation
  worker.py            runs jobs from the API with the decrypted key
  api.py               FastAPI app (/live/... plus the backend's /auth routes)
  cli.py               quick checks with your own key, without API or database
tests/test_phase3.py   fake Kraken exchange, in-memory database
```

The API cannot decrypt keys. When it needs the key (fee tier, validating an order), it writes a job to `exchange_jobs`. The worker runs the job and stores the result, and the API waits for that result (up to 20 seconds).

## Setup

All commands are run from this folder (`src/tradingplatform/eindproduct/automated_trading_poc`) with the project's venv.

1. Run the migration `db/migrations/2026-12-10_at_poc_phase3.sql` as the owner of the tables.
2. Create the key pair that encrypts Kraken keys:
   ```
   python -m at_poc.cli generate-keys --out secrets
   ```
   Add the two printed lines to `src/tradingplatform/backend/.env`. `secrets/` and `*.pem` are in `.gitignore`. On the server, only the worker gets `KRAKEN_KEY_PRIVATE_KEY_FILE`.
3. On Kraken (Settings > API), create a key with these rights: Query Funds, Query Open Orders & Trades, Query Closed Orders & Trades, Create & Modify Orders, Cancel & Close Orders, Access WebSockets API. Do **not** enable Withdraw Funds. Optionally restrict the key to the server's IP address.

## Use

Quick check with your own key (asks for the key, or reads `KRAKEN_API_KEY` / `KRAKEN_API_SECRET`):

```
python -m at_poc.cli check-key
python -m at_poc.cli fees --symbol BTC/USD
python -m at_poc.cli validate-order --symbol BTC/USD --side buy --amount 10
```

Through the API:

```
python -m at_poc.worker
python -m uvicorn at_poc.api:app --port 8002
```

Open http://localhost:8002/docs, log in with `/auth/login` and `/auth/login/2fa`, then click *Authorize* and paste the access token. Endpoints:

| Endpoint | What it does |
| -------- | ------------ |
| `GET /live/account` | Linked or not; last 4 characters and rights |
| `POST /live/account` | Link a key (needs a 2FA check in the last 10 minutes). Refused if the key can withdraw or misses a right |
| `DELETE /live/account` | Unlink: the encrypted key is deleted |
| `GET /live/fees?symbol=BTC/USD` | Actual taker/maker fee and round-trip fee |
| `POST /live/orders/validate` | Build a market order and let Kraken validate it. Nothing is traded |
| `GET /live/jobs/{id}` | Result of a job that took longer than the API waited |

Real orders are refused while `LIVE_TRADING_ENABLED` is not `true` (default: off). Phase 3 never sends a real order.

## Tests

```
python -m unittest discover -s tests -v
```
