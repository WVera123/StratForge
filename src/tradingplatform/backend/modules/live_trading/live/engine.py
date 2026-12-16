import logging
from datetime import datetime, timedelta, timezone

from modules.trading.services.session_service import TradingSessionService
from modules.strategy.schemas.strategy import StrategyPrinciple
from strategies.strategy_factory import StrategyFactory
from modules.execution.signals import TIMEFRAME_DELTAS
from modules.execution.order_limits import resolve_order_limits

from modules.live_trading import config
from modules.live_trading.live import checklist as live_checklist
from modules.live_trading.live.execution import LiveExecutionService
from modules.live_trading.live.processing import auto_pause
from modules.live_trading.live.repository import LiveTradingRepository
from modules.live_trading.live.risk import InvalidLimits, apply_overrides, default_limits
from modules.live_trading.live.shadow import compare_sessions, slippage_advice

logger = logging.getLogger(__name__)

ACTIVE_STATUSES = ("running", "paused", "stopping", "emergency_stopped")
# Enough for every order of a session in the shadow comparison (6.6.2).
COMPARISON_ORDER_LIMIT = 10_000
# Sessions the emergency stop applies to.
STOPPABLE_STATUSES = ("running", "paused", "stopping")


def uses_margin(principle, parameters: dict | None = None) -> bool:
    # Every principle except rule-based may go short; a short goes through
    # Kraken spot margin (research document 6.2.2, AT-12). A long-only
    # strategy only trades on the spot market, so it needs no margin.
    if StrategyPrinciple(principle) == StrategyPrinciple.RULE_BASED:
        return False
    return str((parameters or {}).get("trade_direction") or "both").lower() != "long"


class LiveSessionRefused(Exception):
    def __init__(self, message: str, code: str = "refused", **details):
        self.message = message
        self.code = code
        self.details = details
        super().__init__(message)


class LiveTradingService(TradingSessionService):
    # The trading session engine with live sessions: the same candle handling,
    # strategy run, candle claim and order sizing (chapter 7), but orders go to
    # Kraken through the order manager instead of being simulated.
    def __init__(self, repository=None, shadow_service=None, **kwargs):
        repository = repository or LiveTradingRepository()
        super().__init__(repository=repository, **kwargs)
        # The paper engine that stops the shadow session and builds its
        # analytics (AT-14). Resolved on first use: the worker never needs it.
        self._shadow_service = shadow_service
        self.execution_service = LiveExecutionService(
            self.repository,
            self.portfolio_service,
            currencies_fn=getattr(self.market_data_repository, "get_currencies", None),
        )

    # ------------------------------------------------------------ starting
    def create_live_session(
        self, user_id: int, strategy_id: int, amount: float, taker_fee_pct: float,
        confirm_real_money: bool, acknowledge_few_paper_trades: bool = False, risk_limits: dict | None = None,
        paper_session_id: int | None = None, confirmed_checklist: list[str] | None = None,
        confirm_margin: bool = False,
    ) -> dict:
        if not confirm_real_money:
            raise LiveSessionRefused("Confirm that this session trades with real money.", "confirmation_required")
        if self.repository.get_emergency(user_id):
            raise LiveSessionRefused("The emergency stop is active. Clear it before starting a session.",
                                     "emergency_stop_active")

        amount = float(amount)
        if amount <= 0:
            raise LiveSessionRefused("The amount must be above 0.", "amount_limit")

        strategy = self.strategy_repository.get_strategy_by_id(strategy_id)
        if strategy is None:
            raise LiveSessionRefused("Strategy was not found.", "not_found")
        data = self._strategy_dict(strategy)
        if int(data["user_id"]) != int(user_id):
            raise LiveSessionRefused("Strategy was not found.", "not_found")

        principle = StrategyPrinciple(data["principle"])
        # Every principle runs live, as in Paper Trading. Longs go through the
        # spot market, shorts through spot margin (6.2.2, AT-12).
        margin = uses_margin(principle, data.get("parameters"))
        if margin and not confirm_margin:
            raise LiveSessionRefused(
                "This strategy can go short. A short uses Kraken spot margin, which is not regulated in the "
                "EEA, and your whole Kraken balance is collateral. Confirm with confirm_margin to start.",
                "margin_confirmation_required",
            )
        if principle == StrategyPrinciple.PAIRS_TRADING and not data.get("crypto2"):
            raise LiveSessionRefused("A pairs trading strategy needs a second pair.", "unsupported")
        if data["timeframe"] not in TIMEFRAME_DELTAS:
            raise LiveSessionRefused("Unsupported timeframe. Use 1m, 5m, 15m, 1h, 4h or 1d.", "unsupported")
        StrategyFactory.validate_parameters(principle, data.get("parameters") or {})

        active = self.repository.list_live_sessions(ACTIVE_STATUSES, user_id=user_id)
        # One live session per pair per account (AT-15, 6.4.5), for both legs
        # of a pairs trading session.
        wanted = {int(data["crypto1"])} | ({int(data["crypto2"])} if data.get("crypto2") else set())
        in_use = set()
        for other in active:
            in_use.add(int(other["instrument_id"]))
            if other.get("instrument2_id") is not None:
                in_use.add(int(other["instrument2_id"]))
        if wanted & in_use:
            raise LiveSessionRefused("There is already a live session on this pair.", "pair_in_use")

        # RISK-15 as a warning: fewer than 30 paper trades says little, but it
        # does not block a strategy on a long timeframe (6.5.1).
        round_trips = self.repository.count_paper_round_trips(user_id, strategy_id)
        if round_trips < config.MIN_PAPER_ROUND_TRIPS and not acknowledge_few_paper_trades:
            raise LiveSessionRefused(
                f"This strategy has {round_trips} completed paper trades; at least "
                f"{config.MIN_PAPER_ROUND_TRIPS} are advised before trading live. "
                "Confirm with acknowledge_few_paper_trades to start anyway.",
                "few_paper_trades",
                paper_round_trips=round_trips,
            )

        settings = self._session_settings(user_id, data)
        settings.update({
            "initialCapital": amount,
            # The user's real fee tier from TradeVolume (RISK-18).
            "takerFee": float(taker_fee_pct),
            "takerFeeSource": "kraken_trade_volume",
            "paperRoundTrips": round_trips,
            "acknowledgedFewPaperTrades": bool(acknowledge_few_paper_trades),
            # Ga live: the paper session the user started from (8.7).
            "paperSessionId": paper_session_id,
            "confirmedChecklist": list(confirmed_checklist or []),
            # Shorts through spot margin, confirmed by the user (6.2.2).
            "margin": margin,
            "marginLeverage": config.MARGIN_LEVERAGE if margin else None,
        })
        self._check_live_minimum_order(principle, data, settings)
        limits = self._limits(user_id, strategy_id, amount, settings, risk_limits)

        session = self.repository.create_session(user_id=user_id, strategy=data, settings=settings)
        self.repository.set_risk_limits(int(session["id"]), limits)
        session["risk_limits"] = limits
        # AT-14: the shadow session in Paper Trading starts with the live
        # session and runs at the same candle closes (6.6.2).
        shadow = self.repository.create_shadow_session(int(session["id"]))
        session["shadow_session_id"] = int(shadow["id"])
        session["max_loss"] = self.max_loss(amount, limits)
        # The mandate for automatic execution (ATN-09), with the limits the
        # user saw (6.5.6).
        self.repository.add_activity(
            int(session["id"]), "started",
            f"Mandate: the user confirmed live trading with real money. Amount {amount:g}, taker fee "
            f"{float(taker_fee_pct):g}%, paper trades {round_trips}"
            + (" (fewer than advised, confirmed)" if round_trips < config.MIN_PAPER_ROUND_TRIPS else "")
            + f". Limits: order {limits['maxOrderAmount']:g}, {limits['ordersPerHour']} orders/hour, "
            f"{limits['ordersPerDay']} orders/day, loss {session['max_loss']['daily']:g} per day and "
            f"{session['max_loss']['session']:g} in total."
            + (f" Shorts go through Kraken spot margin with leverage {config.MARGIN_LEVERAGE} and at most the "
               "session amount (1x); the user confirmed that margin is not regulated in the EEA and that the "
               "whole Kraken balance is collateral." if margin else "")
            + (f" Started from paper session {paper_session_id}." if paper_session_id else "")
            + f" Shadow session #{shadow['id']} in Paper Trading follows this session."
            + (f" Checklist items not met, confirmed: {', '.join(confirmed_checklist)}." if confirmed_checklist else ""),
        )
        return session

    def start_preview(
        self, user_id: int, strategy_id: int, amount: float, taker_fee_pct: float,
        paper: dict | None = None, backtest_drawdown_pct: float | None = None,
        available_quote: float | None = None,
    ) -> dict:
        # Everything the user confirms before going live (6.5.6, RISK-14):
        # the amount, the maximum loss, the costs at the actual fee tier, the
        # paper results and the checklist (6.5.1).
        strategy = self.strategy_repository.get_strategy_by_id(strategy_id)
        if strategy is None or int(self._strategy_dict(strategy)["user_id"]) != int(user_id):
            raise LiveSessionRefused("Strategy was not found.", "not_found")

        data = self._strategy_dict(strategy)
        settings = self._session_settings(user_id, data)
        settings["initialCapital"] = float(amount)
        # The order size check runs here too, so the user sees it before the
        # confirmation and the 2FA step.
        self._check_live_minimum_order(StrategyPrinciple(data["principle"]), data, settings)
        allocation = self.execution_service._allocation(settings)
        limits = default_limits(float(amount), allocation, self.repository.paper_order_rates(user_id, strategy_id))
        round_trips = self.repository.count_paper_round_trips(user_id, strategy_id)
        return {
            "strategy_id": int(strategy_id),
            "amount": float(amount),
            "margin": self._margin_preview(data),
            "costs": live_checklist.round_trip_costs(taker_fee_pct, float(settings.get("slippage") or 0)),
            "limits": limits,
            "max_loss": self.max_loss(float(amount), limits),
            "paper": paper,
            "paper_round_trips": round_trips,
            "backtest_max_drawdown_pct": backtest_drawdown_pct,
            "available_quote": available_quote,
            "checklist": live_checklist.build_checklist(
                round_trips, paper, backtest_drawdown_pct, float(amount), available_quote,
            ),
            "emergency_stop_active": bool(self.repository.get_emergency(user_id)),
        }

    def _check_live_minimum_order(self, principle, data: dict, settings: dict) -> None:
        # An order below the Kraken minimum is a refusal the user can fix, not a server error.
        try:
            self._check_minimum_order(principle, data, settings)
        except ValueError as error:
            raise LiveSessionRefused(str(error), "below_minimum_order") from error

    def _margin_preview(self, data: dict) -> dict:
        # What a short costs and risks, shown before the user confirms (6.2.2).
        if not uses_margin(data["principle"], data.get("parameters")):
            return {"used": False}
        instruments = [int(data["crypto1"])] + ([int(data["crypto2"])] if data.get("crypto2") else [])
        currencies_fn = getattr(self.market_data_repository, "get_currencies", None)
        limits = resolve_order_limits(instruments, currencies_fn)
        symbols = {int(row["id"]): row["symbol"] for row in (currencies_fn() if currencies_fn else []) or []}
        return {
            "used": True,
            "leverage": config.MARGIN_LEVERAGE,
            "fees": [{
                "instrument_id": instrument_id,
                "symbol": symbols.get(instrument_id),
                "opening_fee_pct": round(limits[instrument_id].margin_open_rate * 100, 4),
                "rollover_fee_pct_per_4h": round(limits[instrument_id].margin_rollover_rate * 100, 4),
            } for instrument_id in instruments],
            "margin_call_level_pct": config.MARGIN_CALL_LEVEL_PCT,
            "liquidation_level_pct": config.LIQUIDATION_LEVEL_PCT,
            "margin_call_price_rise_pct": config.price_rise_to_level(config.MARGIN_CALL_LEVEL_PCT),
            "liquidation_price_rise_pct": config.price_rise_to_level(config.LIQUIDATION_LEVEL_PCT),
        }

    def _limits(self, user_id: int, strategy_id: int, amount: float, settings: dict, overrides: dict | None) -> dict:
        allocation = self.execution_service._allocation(settings)
        defaults = default_limits(amount, allocation, self.repository.paper_order_rates(user_id, strategy_id))
        try:
            limits = apply_overrides(defaults, overrides)
        except InvalidLimits as error:
            raise LiveSessionRefused(str(error), "invalid_limits") from error

        # One order of the strategy must fit within the order limit, or every
        # buy would be refused (6.5.2, check 5).
        order_amount = amount * allocation
        if order_amount > float(limits["maxOrderAmount"]) + 1e-9:
            raise LiveSessionRefused(
                f"One order of this session is {order_amount:g} (amount x position allocation), above the "
                f"maximum order amount of {float(limits['maxOrderAmount']):g}. Lower the amount or the allocation.",
                "order_size_limit", order_amount=order_amount, max_order_amount=float(limits["maxOrderAmount"]),
            )
        return limits

    @staticmethod
    def max_loss(amount: float, limits: dict) -> dict:
        # The loss limits in money, shown before the user confirms (6.5.6).
        return {
            "daily": round(amount * float(limits["dailyLossPct"]) / 100, 2),
            "session": round(amount * float(limits["sessionLossPct"]) / 100, 2),
        }

    # -------------------------------------------------------------- control
    def resume_session(self, session_id: int, user_id: int) -> dict:
        session = self.get_session(session_id, user_id)
        if self.repository.get_emergency(user_id):
            raise ValueError("The emergency stop is active. Clear it first.")
        if session["status"] != "paused":
            raise ValueError("Only paused sessions can be resumed.")
        # The API first runs a reconciliation without differences (RISK-08).
        with self.repository.transaction() as tx:
            updated = self.repository.set_live_status(session_id, "running", conn=tx)
            self.repository.add_activity(session_id, "resumed", "Live trading engine resumed.", conn=tx)
        return updated

    def stop_session(self, session_id: int, user_id: int) -> dict:
        # The worker sells the session's own position with a real order; the
        # session is 'stopping' until that order is filled (6.4.5).
        with self.repository.transaction() as tx:
            session = self.repository.get_session(session_id, user_id, conn=tx, for_update=True)
            if session is None:
                raise ValueError("Live session was not found.")
            if session["status"] in ("stopping", "stopped"):
                return session
            if session["status"] == "emergency_stopped":
                raise ValueError("The emergency stop is active. Clear it first.")
            updated = self.repository.set_live_status(session_id, "stopping", conn=tx)
            self.repository.add_activity(
                session_id, "stopping", "Stop requested: the open position is sold, then the session stops.", conn=tx,
            )
        self._stop_shadow(session_id, user_id)
        return updated

    @property
    def shadow_service(self):
        if self._shadow_service is None:
            from modules.trading.services.session_service import paper_trading_service
            self._shadow_service = paper_trading_service
        return self._shadow_service

    def _stop_shadow(self, session_id: int, user_id: int) -> None:
        # The shadow closes its position at the latest candle, as a paper
        # session does. If that fails, it stops with the live session.
        shadow = self.repository.get_shadow_session(session_id)
        if shadow is None or shadow["status"] == "stopped":
            return
        try:
            self.shadow_service.stop_session(int(shadow["id"]), user_id)
        except Exception:
            logger.exception("Shadow session %s of live session %s could not be stopped", shadow["id"], session_id)

    # -------------------------------------------------------- emergency stop
    def emergency_stop(self, user_id: int, level: int) -> dict:
        # One transaction in the API, so it works when the worker is down
        # (6.5.4). The worker cancels the orders and, at level 2, sells.
        if level not in (1, 2):
            raise ValueError("The level must be 1 (stop) or 2 (stop and sell).")
        stopped = []
        with self.repository.transaction() as tx:
            self.repository.set_emergency(user_id, level, conn=tx)
            for session in self.repository.list_live_sessions(STOPPABLE_STATUSES, user_id=user_id):
                session_id = int(session["id"])
                self.repository.set_live_status(session_id, "emergency_stopped", conn=tx)
                self.repository.add_activity(
                    session_id, "emergency_stop",
                    "Emergency stop level 1: no new orders, open orders are canceled, the position stays."
                    if level == 1 else
                    "Emergency stop level 2: no new orders, open orders are canceled and the position is sold.",
                    conn=tx,
                )
                stopped.append(session_id)
            # Also a confirmation, for when someone else uses the account (6.5.6).
            self.repository.add_notification(
                user_id, "emergency_stop", f"Emergency stop level {level} activated",
                f"All live sessions stopped placing orders ({len(stopped)} sessions). Open orders are canceled"
                + ("; the positions are sold." if level == 2 else "; the positions stay."),
                action_required=True, conn=tx,
            )
        return {"active": True, "level": self.repository.get_emergency(user_id)["level"], "sessions": stopped}

    def emergency_status(self, user_id: int) -> dict:
        emergency = self.repository.get_emergency(user_id)
        sessions = [int(s["id"]) for s in self.repository.list_live_sessions(("emergency_stopped",), user_id=user_id)]
        if not emergency:
            return {"active": False, "sessions": sessions}
        return {"active": True, "level": int(emergency["level"]), "since": emergency["emergency_at"],
                "sessions": sessions}

    def clear_emergency(self, user_id: int) -> dict:
        # The sessions become paused: the user checks them and resumes each one.
        with self.repository.transaction() as tx:
            if not self.repository.get_emergency(user_id, conn=tx):
                raise ValueError("No emergency stop is active.")
            self.repository.clear_emergency(user_id, conn=tx)
            sessions = []
            for session in self.repository.list_live_sessions(("emergency_stopped",), user_id=user_id):
                session_id = int(session["id"])
                self.repository.set_live_status(
                    session_id, "paused", reason="emergency stop cleared; check the session and resume it", conn=tx,
                )
                self.repository.add_activity(session_id, "emergency_cleared", "Emergency stop cleared.", conn=tx)
                sessions.append(session_id)
        return {"active": False, "sessions": sessions}

    # ---------------------------------------------------------------- candles
    def _process_completed_candle(self, previous_candle: dict, current_candle: dict):
        # A gap in the candles pauses the live sessions on that market (6.5.3).
        # The paper engine skips such a candle; a live session stops instead,
        # because its position is not followed during the gap.
        try:
            self._pause_on_gap(previous_candle, current_candle)
        except Exception:
            logger.exception("Gap check failed")
        super()._process_completed_candle(previous_candle, current_candle)

    def _pause_on_gap(self, previous_candle: dict, current_candle: dict) -> None:
        timeframe = previous_candle.get("timeframe")
        delta = TIMEFRAME_DELTAS.get(timeframe)
        if delta is None:
            return
        closed_ts = self._utc(previous_candle["timestamp"])
        current_ts = self._utc(current_candle["timestamp"])
        if current_ts <= closed_ts + delta:
            return
        if datetime.now(timezone.utc) >= current_ts + delta + timedelta(seconds=5):
            # A replayed snapshot after a reconnect, not a live gap.
            return
        instrument_id = int(previous_candle["instrument_id"])
        with self.repository.transaction() as tx:
            for session in self.repository.list_live_sessions(("running",)):
                instruments = {int(session["instrument_id"])}
                if session.get("instrument2_id") is not None:
                    instruments.add(int(session["instrument2_id"]))
                if instrument_id in instruments and session["timeframe"] == timeframe:
                    auto_pause(
                        self.repository, int(session["id"]),
                        f"gap in the {timeframe} candles between {closed_ts:%Y-%m-%d %H:%M} and {current_ts:%H:%M}", tx,
                    )

    def recover_sessions(self):
        sessions = self.repository.list_live_sessions(ACTIVE_STATUSES)
        logger.info("Recovered %d live sessions", len(sessions))
        return len(sessions)

    def get_session_details(self, session_id: int, user_id: int) -> dict:
        details = super().get_session_details(session_id, user_id)
        details["fills"] = self.repository.list_fills(session_id)
        details["unfinished_orders"] = self.repository.get_unfinished_orders(session_id)
        for order in details.get("orders") or []:
            order["price_deviation_pct"] = price_deviation_pct(order)
        details["shadow"] = self.shadow_comparison(details)
        return details

    def shadow_comparison(self, details: dict) -> dict | None:
        # AT-14 (6.6.2): per order the price, fee and volume deviation, the
        # implementation shortfall, the slippage and the latency, plus the
        # equity difference over the whole session.
        session = details["session"]
        shadow = self.repository.get_shadow_session(int(session["id"]))
        if shadow is None:
            return None
        shadow_analytics = self.shadow_service.analytics.build(shadow)
        comparison = compare_sessions(
            live_orders=self.repository.list_orders(int(session["id"]), limit=COMPARISON_ORDER_LIMIT),
            shadow_orders=self.shadow_service.repository.list_orders(int(shadow["id"]), limit=COMPARISON_ORDER_LIMIT),
            fills=details.get("fills") or [],
            live_curve=details.get("equity_curve") or [],
            shadow_curve=shadow_analytics["equity_curve"],
            initial_capital=float(session.get("initial_capital") or 0),
        )
        comparison["session"] = {"id": int(shadow["id"]), "status": shadow["status"]}
        comparison["shadow_performance"] = shadow_analytics["performance"]
        comparison["slippage_advice"] = slippage_advice(
            comparison["summary"], float((session.get("settings") or {}).get("slippage") or 0),
        )
        return comparison


def price_deviation_pct(order: dict) -> float | None:
    # The actual price against the expected price of the fill model (AT-10).
    # Positive means worse for the user: paid more on a buy, got less on a sell.
    expected = float(order.get("expected_price") or 0)
    actual = float(order.get("fill_price") or 0)
    if expected <= 0 or actual <= 0:
        return None
    deviation = (actual - expected) / expected * 100
    return round(deviation if order.get("side") == "buy" else -deviation, 4)
