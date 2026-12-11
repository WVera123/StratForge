# Worker for paper and live trading (research document 8.2): market data,
# strategies on every candle close, and the live loops (orders, executions,
# reconciliation, risk monitor, jobs, heartbeat). Only this process holds the
# private key that decrypts linked Kraken keys (ATN-05).
# Run instead of run_market_data.py, not next to it: both would process the
# paper sessions.

from modules.live_trading.worker import main

if __name__ == "__main__":
    main()
