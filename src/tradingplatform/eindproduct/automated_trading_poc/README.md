# StratForge Automated Trading – Proof of Concept

Backend-only Proof of Concept for Automated Trading (research document `../automated trading onderzoek.md`, chapter 10, phases 3 and 4). It reuses the StratForge backend (database, login, 2FA, the strategies and the execution core). It does not copy that code. The PoC never places real orders. Phase 5 integrates this backend into StratForge with its own page; real orders are placed in phase 6, the practical test, through that integrated feature.

| Phase | Status | Content |
| ----- | ------ | ------- |
| 3 | Done: tested with a fake exchange and a real key | Kraken Trading Client, linking and encrypting the key, fee tier (`TradeVolume`), orders only validated (`validate=true`) |
| 4a, 4b | Built, tested with a fake exchange | Live sessions on the paper engine, order lifecycle (store, send once, look up), executions feed and fills |
| 4c | Built, tested with a fake exchange | Risk Manager (11 checks before every order), pause rules, loss limits, emergency stop with two levels |
| 4d | Built, tested with a fake exchange | Reconciliation with Kraken, worker heartbeat, notifications in the app |
| 4 (closing) | Done; contract tests passed with a real key (17 of 17) | Test per scenario 1–19 (6.6.3), contract tests with `validate` (testing level 2), review against RTS 6, FIA and Knight Capital (6.5.10) |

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
    pool.py            clients with the decrypted key; one nonce counter per user
  live/
    status.py          order lifecycle and Kraken status mapping (6.4.2)
    repository.py      live sessions in the trading tables (mode = 'live'), orders, fills
    execution.py       signal -> pending order (RecordingVenue instead of a simulated fill); tops up a partial fill
    orders.py          OrderManager: risk check, send once, look up unclear orders, stop, emergency stop
    risk.py            Risk Manager (11 checks), session limits, RiskMonitor (loss limits, missing data)
    reconciliation.py  ReconciliationService: the 4 checks against Kraken, triggers, pauses
    processing.py      book Kraken fills on order, position, cash and trades
    listener.py        authenticated WebSocket `executions` feed per user
    engine.py          LiveTradingService: the paper engine with live sessions
  repositories.py      exchange_credentials, exchange_jobs, exchange_api_log
  operations.py        fee tier and order validation
  notifications.py     NotificationService (in the API): worker heartbeat check, outage notification
  worker.py            jobs, own market data + live engine, order manager, listener
  api.py               FastAPI app (/live/... plus the backend's /auth routes)
  contract.py          contract tests against the real Kraken API, validate=true only (testing level 2)
  cli.py               quick checks with your own key, without API or database
tests/test_phase3.py   fake Kraken exchange, in-memory database
tests/test_phase4.py   signal -> order -> send -> fill, lookups, stop, session start rules
tests/test_phase4c.py  the 11 checks, pause rules, emergency stop, monitor, limits at the start
tests/test_phase4d.py  reconciliation checks and triggers, heartbeat, notifications
tests/test_contract.py the contract runner against the fake: only validates, reports Kraken's codes
```

### How a live order flows (phase 4a, 4b)

1. A candle closes. The worker's own market data service passes it to the `LiveTradingService`, which only sees sessions with `mode = 'live'`.
2. The strategy and the order sizing are the same as Paper Trading. The order is stored as `pending` with a UUID as `cl_ord_id`, in the same transaction as the candle claim. No order is created when an earlier one is unfinished, or when there is no fresh bid/ask.
3. The `OrderManager` marks the order as sent (committed), then calls `AddOrder` with `cl_ord_id`, `deadline` (30 s) and `oflags=fciq`.
4. The outcome:
   - an answer → `open`;
   - a clear refusal → `rejected`;
   - a timeout or service error → `unknown`. An unknown order is **never** sent again.
5. Kraken reports fills on the `executions` feed. Each fill is booked once (unique `exec_id`) on the order, the position, the cash and the trades.
6. After the deadline, an `unknown` order is looked up on `cl_ord_id`: if found, its trades are booked, otherwise it becomes `not_placed`. Open orders without news for 60 s are checked over REST too.
7. Stop: the session becomes `stopping`, the worker sells the session's own position, and the session is `stopped` once it is flat.

### Risk Manager (phase 4c)

The system maximums below (order amount, session amount, amount per user, loss limits) exist only in the PoC. The integrated feature has no system maximums: the user's own limits apply, and only Kraken's minimums (`ordermin`, `costmin`).

Before `AddOrder`, the order passes 11 checks in a fixed order (research document 6.5.2). The first check that fails stops the order: it becomes `not_placed` with the reason `Risk check N: ...`, logged as `order_rejected_risk`.

| # | Check | On failure |
| - | ----- | ---------- |
| 1 | No emergency stop (level 2 may still sell) | not placed |
| 2 | Kraken's engine is `online` (`SystemStatus`) | not placed, no pause |
| 3 | Fresh bid/ask | not placed |
| 4 | No other unfinished order of the session | not placed |
| 5 | Order value ≤ maximum order amount | pause |
| 6 | Position ≤ session amount (or equity after a profit), all live positions ≤ 500 | pause |
| 7 | Orders per hour / 24 hours below the limit | pause |
| 8 | Daily and session loss limit not reached | pause |
| 9 | Mid price within 2% of the signal candle's close | not placed |
| 10 | Spread ≤ 0.5% | not placed |
| 11 | Above Kraken's minimum; enough balance (`BalanceEx`, minus `hold_trade`), including the fee | not placed; pause when the balance is short |

- Checks 5 to 8 only apply to buys. A sell is never blocked by a limit.
- Checks 5 and 6 use the price of the decision. A price move between the decision and sending is check 9.

**Limits per session** are stored in `risk_limits` when the session starts. The user may lower them with `risk_limits` in `POST /live/sessions`, but never raise them above the system maximum.

| Limit | Default | System maximum |
| ----- | ------- | -------------- |
| `maxOrderAmount` | amount × position allocation | 100 |
| `ordersPerHour`, `ordersPerDay` | 3 × the busiest hour/day of the strategy in Paper Trading | 30 / 200 |
| `dailyLossPct`, `sessionLossPct` | 5% / 15% of the amount | 10% / 25% |
| `maxPriceDeviationPct`, `maxSpreadPct` | 2% / 0.5% | 2% / 0.5% |

A session whose single order would be above `maxOrderAmount` is refused at the start (`order_size_limit`).

**Automatic pauses** (6.5.3). A pause never closes a position, and only the user resumes.
- **Kraken errors:**
  - a key or permission error pauses **all** live sessions of the user;
  - `Insufficient funds`, a rate limit or an unknown error code pauses the session;
  - so do 3 orders in a row that Kraken refused or that were not placed. Orders refused by the Risk Manager do not count.
- **Risk monitor**, every 10 s: pauses the session when a loss limit is reached or market data has been missing for 5 minutes, even when no order is placed.
- **Candles:** a gap in the live candles pauses the sessions on that market.

**Emergency stop** (6.5.4). `POST /live/emergency-stop` sets a flag for the user and puts all live sessions on `emergency_stopped`, in one transaction, so it also works while the worker is down. The worker then:
1. drops orders that were not sent yet;
2. cancels open orders with `CancelOrder` on their own `cl_ord_id` (never `CancelAll`);
3. at level 2, sells each session's own position.

Clearing it needs 2FA. The sessions are then `paused`, and the user resumes each one.

### Reconciliation, heartbeat and notifications (phase 4d)

**Reconciliation** (6.4.4) compares the database with Kraken for one user. Kraken is leading: its state is always taken over.

| # | Check | Difference |
| - | ----- | ---------- |
| 1 | Every own unfinished order (after its deadline) has Kraken's status | Status and fills taken over; explained |
| 2 | Kraken's `vol_exec` of every closed own order equals the booked fills (`ClosedOrders` since the last run, 50 per page) | Missing trades booked. Explained if the order was still open; not explained if StratForge had it as not placed or rejected |
| 3 | Kraken's balance per coin (`BalanceEx`) covers the positions of all live sessions | Shortfall: position lowered to the balance, session paused (not explained) |
| 4 | Closed orders without an own `cl_ord_id` | No id or a free-text id: external activity, no pause on its own. A UUID that StratForge never stored (an order the worker sent without storing it, 6.5.10): **every** live session of the user is paused |

It runs:
- at worker startup, before any order. **Every** session with a difference is paused (RISK-12);
- after a WebSocket reconnect;
- after a finished order;
- every 5 minutes;
- before a resume. `POST /sessions/{id}/resume` runs it through a job and refuses with `reconciliation_differences` when the session differed; the next resume then finds Kraken's state already taken over.

In normal operation, only an unexplained difference pauses the session. Every run is stored in `reconciliation_runs`.

**Heartbeat** (6.5.5): the worker writes `worker_heartbeat` every 10 s. The API checks it every 10 s. When the heartbeat is older than 60 s, every user with an active live session gets a `worker_down` notification, once per outage. `GET /live/worker` shows the status.

**Notifications** (6.5.6) are stored in `notifications` and shown in the app (`GET /live/notifications`). Some are marked `action_required`, the ones 6.5.6 would also send by email:
- an automatic pause;
- a loss limit;
- the emergency stop;
- the worker being down;
- a reconciliation difference that pauses.

An executed order, and an order refused by the Risk Manager without a pause, are information only. The PoC does not send email yet.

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
python -m at_poc.cli contract --symbol BTC/USD --amount 10
```

`contract` is testing level 2 (6.6.1): 17 checks against the real API, with the order built exactly as the worker builds it (UUID `cl_ord_id`, `deadline`, `oflags=fciq`, volume rounded on `lot_decimals`). Nothing is traded: `AddOrder` is only sent with `validate=true`, and `CancelOrder` only for a new random id. It also records how Kraken answers a volume below `ordermin`, an expired deadline, an invalid `cl_ord_id` and too many decimals. `EOrder:Insufficient funds` on a validated order still counts as a pass: the format was accepted.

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
| `POST /live/sessions` | Start a live session (2FA in the last 10 minutes): `strategy_id`, `amount` (max 250), `confirm_real_money: true`; `acknowledge_few_paper_trades: true` when the strategy has fewer than 30 paper trades; optional `risk_limits` to lower limits. The answer contains the limits and the maximum loss in money |
| `GET /live/sessions`, `GET /live/sessions/{id}` | Sessions; details with orders, fills, trades and performance |
| `POST /live/sessions/{id}/pause`, `/resume`, `/stop` | Pause (positions stay), resume (2FA and a reconciliation without differences), stop (sells the own position, then stops) |
| `GET /live/limits` | System maximums and defaults of the risk limits |
| `POST /live/emergency-stop` | `{"level": 1 or 2, "confirm": true}`. No 2FA: an emergency stop is never held back |
| `GET /live/emergency-stop` | Active or not, level, sessions |
| `DELETE /live/emergency-stop` | Clear it (2FA in the last 10 minutes); sessions become paused |
| `GET /live/notifications?unread=true` | Notifications of the user |
| `POST /live/notifications/{id}/read`, `POST /live/notifications/read` | Mark one or all as read |
| `GET /live/worker` | Worker heartbeat: alive, seconds since the last beat |
| `GET /live/reconciliations`, `POST /live/reconciliations` | Recent runs; run one now (through the worker) |
| `GET /live/jobs/{id}` | Result of a job that took longer than the API waited |

Real orders are refused while `LIVE_TRADING_ENABLED` is not `true` (default: off). With the switch off, an order of a live session is `rejected` and the session pauses. It stays off in the PoC; real orders come with the integrated feature (phase 6).

Phase 4 needs the migration `db/migrations/2026-12-10_at_poc_phase4.sql`. **The backend needs it as well**: it now filters sessions on the new `mode` column. Phase 4c needs `db/migrations/2026-12-10_at_poc_phase4c.sql` after it, and phase 4d `db/migrations/2026-12-10_at_poc_phase4d.sql`.

## Tests

```
python -m unittest discover -s tests -v
```

Test scenarios from the research document (6.6.3), all with the fake exchange (testing level 1):

| # | Scenario | Tests |
| - | -------- | ----- |
| 1 | Normal buy and sell | `test_partial_and_final_fill_are_booked`, `test_selling_closes_the_position_with_a_trade`, `test_fee_in_base_currency_is_converted` |
| 2 | Partial fill | `test_scenario_2_partial_fill_is_topped_up_at_the_next_candle`, `test_partial_fill_is_topped_up_only_once`, `test_partial_fill_is_not_topped_up_after_a_sell_signal` |
| 3 | Insufficient funds | `test_insufficient_funds_pauses_the_session`, `test_11_not_enough_balance_at_kraken_pauses` |
| 4 | Timeout, order placed | `test_timeout_makes_the_order_unknown_and_it_is_never_sent_again`, `test_unknown_order_found_at_kraken_is_booked` |
| 5 | Timeout, order not placed | `test_unknown_order_not_at_kraken_is_not_placed`, `test_service_unavailable_is_unknown_not_rejected` |
| 6 | Worker stopped between storing and sending | `test_scenario_6_stopped_between_storing_and_sending`, `test_old_stored_order_is_not_sent` |
| 7 | Worker stopped right after sending | `test_scenario_7_stopped_right_after_sending` |
| 8 | WebSocket lost during a fill | `test_1_fill_missed_by_the_feed_is_taken_over_without_pause`, `test_reconnect_request_is_run_by_the_loop`, `test_refused_subscription_raises_so_the_connection_is_rebuilt` |
| 9 | User sells on Kraken | `test_3_coins_sold_by_the_user_lower_the_position_and_pause` |
| 10 | User buys on Kraken | `test_4_orders_of_the_user_on_kraken_are_counted_as_external`, `test_3_more_coins_than_the_sessions_hold_is_fine`, `test_order_placed_by_the_user_on_kraken_is_ignored` |
| 11 | Engine in maintenance / cancel_only | `test_2_kraken_engine_not_online_skips_without_pause` |
| 12 | New candle while an order is unfinished | `test_no_new_order_while_one_is_unfinished` |
| 13 | Same `cl_ord_id` twice | Only with real orders (phase 6, practical test) |
| 14 | Order above a limit | `test_5_order_above_the_maximum_order_amount_pauses`, `test_6_all_live_positions_of_the_user_are_limited`, `test_7_too_many_orders_in_an_hour_pauses`, `test_9_price_moved_away_from_the_signal_candle`, `test_10_spread_too_wide` |
| 15 | Loss limit reached | `test_8_session_loss_limit_pauses`, `test_8_daily_loss_limit_pauses`, `test_loss_limit_pauses_without_an_order` |
| 16 | Emergency stop with a running worker | `test_unsent_order_is_dropped_and_open_order_canceled_by_its_own_id`, `test_level_1_keeps_the_position`, `test_level_2_sells_the_position_and_that_order_passes_the_checks` |
| 17 | Emergency stop while the worker is down | `test_api_side_sets_the_flag_and_stops_all_sessions_at_once`, `test_1_emergency_stop_blocks_every_order` |
| 18 | Worker down | `test_worker_down_is_reported_once_per_outage`, `test_worker_that_never_started_is_reported` |
| 19 | Three rejections, or a key error | `test_three_kraken_rejections_in_a_row_pause`, `test_key_error_before_sending_pauses_all_sessions_of_the_user` |

From the review against RTS 6, FIA and Knight Capital (6.5.10): `test_order_with_a_stratforge_id_that_was_never_stored_pauses`, `test_order_with_a_free_text_id_of_another_tool_is_external`. The exposure of unfinished buy orders (risk check 6) is a SQL change in `user_exposure`; the in-memory fake returns a fixed number, so it is only checked on the real database.
