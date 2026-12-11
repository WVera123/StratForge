# Shared trading core used by the backtest and by paper and live trading.
#
# - signals.py    : runs a strategy and turns its signals into a target position
# - models.py     : Quote, CostModel and Fill value objects
# - fill_model.py : execution price (ask for buys, bid for sells) + costs
# - venue.py      : execution venue; SimulatedVenue fills orders via fill_model
# - portfolio.py  : cash/position accounting (apply_fill, rebalance, mark)
# - backtester.py : event-driven backtest loop built on the pieces above
#
# Trading sessions (paper and live) persist the Portfolio state in the database; the backtest
# keeps it in memory. The decision and accounting code is the same.
