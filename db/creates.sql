CREATE TABLE instruments (
    id SERIAL PRIMARY KEY,

    symbol VARCHAR(50) NOT NULL UNIQUE,
    base_asset VARCHAR(20) NOT NULL,
    quote_asset VARCHAR(20) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS principles
(
    id SERIAL PRIMARY KEY,
    key VARCHAR(50) NOT NULL,
    title VARCHAR(100) NOT NULL,
	CONSTRAINT principles_key_key UNIQUE (key)
);

CREATE TABLE candles (
    instrument_id INTEGER NOT NULL REFERENCES instruments(id),

    timeframe VARCHAR(10) NOT NULL,
	timestamp TIMESTAMPTZ NOT NULL,
	
    open NUMERIC(30, 10) NOT NULL,
    high NUMERIC(30, 10) NOT NULL,
    low NUMERIC(30, 10) NOT NULL,
    close NUMERIC(30, 10) NOT NULL,
    volume NUMERIC(30, 10) NOT NULL,

    PRIMARY KEY (
        instrument_id,
        timeframe,
        timestamp
    )
);

CREATE INDEX idx_candles_instrument_timeframe_time 
ON candles (instrument_id, timeframe, timestamp);

CREATE TABLE users (
    id SERIAL PRIMARY KEY,
	name VARCHAR(100) NOT NULL,
    email VARCHAR(254) UNIQUE,
    password_hash TEXT,
    totp_secret_encrypted TEXT,
    totp_pending_secret_encrypted TEXT,
    totp_enabled_at TIMESTAMPTZ,
    totp_last_used_step BIGINT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_login_at TIMESTAMPTZ
);

CREATE TABLE refresh_tokens (
    id BIGSERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    family_id UUID NOT NULL,
    token_hash CHAR(64) NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL,
    replaced_at TIMESTAMPTZ,
    revoked_at TIMESTAMPTZ,
    mfa_verified_at TIMESTAMPTZ
);

CREATE INDEX refresh_tokens_family_idx ON refresh_tokens (family_id);

CREATE TABLE recovery_codes (
    id BIGSERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    code_hash TEXT NOT NULL,
    used_at TIMESTAMPTZ
);

CREATE INDEX recovery_codes_user_idx ON recovery_codes (user_id);

CREATE TABLE auth_events (
    id BIGSERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    email VARCHAR(254),
    event VARCHAR(40) NOT NULL,
    ip_address INET,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX auth_events_failed_email_idx ON auth_events (email, created_at) WHERE event = 'login_failed';
CREATE INDEX auth_events_failed_ip_idx ON auth_events (ip_address, created_at) WHERE event = 'login_failed';

CREATE TABLE strategies (
    id SERIAL PRIMARY KEY,
	user_id INTEGER NOT NULL REFERENCES users(id),
	
    title VARCHAR(100) NOT NULL,
	instrument_id INTEGER NOT NULL REFERENCES instruments(id),
	instrument2_id INTEGER REFERENCES instruments(id),
	timeframe VARCHAR(10) NOT NULL,
    principle VARCHAR(50) NOT NULL,
	start_date TIMESTAMPTZ NOT NULL,
	split FLOAT NOT NULL,
    parameters JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS backtests
(
    id SERIAL PRIMARY KEY,
    strategy_id INTEGER NOT NULL REFERENCES strategies(id),
    instrument_id INTEGER NOT NULL REFERENCES instruments(id),
	result_snapshot JSONB,
    start_time TIMESTAMPTZ NOT NULL,
    end_time TIMESTAMPTZ NOT NULL,
    strategy_snapshot JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL SET DEFAULT NOW(),
    instrument2_id INTEGER REFERENCES instruments(id),
	initial_capital NUMERIC NOT NULL DEFAULT 10000.0,
	final_capital NUMERIC,
	total_pnl NUMERIC,
	win_rate NUMERIC,
	max_drawdown NUMERIC,
	trade_count INTEGER,
	position_sizing VARCHAR(20),
	position_allocation NUMERIC,
	maker_fee NUMERIC,
	taker_fee NUMERIC,
	slippage_rate NUMERIC
);

CREATE TABLE IF NOT EXISTS backtest_trades
(
    id SERIAL PRIMARY KEY,
    backtest_id INTEGER NOT NULL REFERENCES backtests(id) ON DELETE CASCADE,
    timestamp TIMESTAMPTZ NOT NULL,
    action VARCHAR(10) NOT NULL,    
    price NUMERIC NOT NULL,         
    quantity NUMERIC,               
    pnl NUMERIC,                    
    fees NUMERIC DEFAULT 0,         
    equity_after NUMERIC NOT NULL
);
CREATE INDEX idx_backtest_trades_backtest_id ON backtest_trades(backtest_id);
CREATE INDEX idx_backtest_trades_timestamp ON backtest_trades(timestamp);

CREATE TABLE settings (
    user_id INTEGER PRIMARY KEY REFERENCES users(id),
    initial_capital FLOAT NOT NULL DEFAULT 10000.0,
    taker_fee FLOAT NOT NULL DEFAULT 0.8,
    maker_fee FLOAT NOT NULL DEFAULT 0.4,
    slippage FLOAT NOT NULL DEFAULT 0.0,
    position_sizing VARCHAR(50) NOT NULL DEFAULT 'fixed',
	position_allocation FLOAT NOT NULL DEFAULT 100.0,
	spread_mode VARCHAR(16) NOT NULL DEFAULT 'observed' CHECK (spread_mode IN ('observed','fixed')),
    spread FLOAT NOT NULL DEFAULT 0.0
);

CREATE TABLE IF NOT EXISTS paper_sessions (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    strategy_id BIGINT NOT NULL REFERENCES strategies(id) ON DELETE RESTRICT,
    status VARCHAR(16) NOT NULL DEFAULT 'running' CHECK (status IN ('running','paused','stopped')),
    timeframe VARCHAR(8) NOT NULL CHECK (timeframe IN ('1m','1h','1d')),
    instrument_id BIGINT NOT NULL REFERENCES instruments(id),
    instrument2_id BIGINT REFERENCES instruments(id),
    principle VARCHAR(64) NOT NULL,
    parameters JSONB NOT NULL DEFAULT '{}'::jsonb,
    settings JSONB NOT NULL DEFAULT '{}'::jsonb,
    initial_capital NUMERIC(30,10) NOT NULL,
    cash NUMERIC(30,10) NOT NULL,
    realized_pnl NUMERIC(30,10) NOT NULL DEFAULT 0,
    unrealized_pnl NUMERIC(30,10) NOT NULL DEFAULT 0,
    equity NUMERIC(30,10) NOT NULL,
    started_at TIMESTAMPTZ,
    paused_at TIMESTAMPTZ,
    stopped_at TIMESTAMPTZ,
    last_processed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CHECK ((principle = 'pairs_trading' AND instrument2_id IS NOT NULL)
        OR (principle <> 'pairs_trading' AND instrument2_id IS NULL))
);
CREATE INDEX IF NOT EXISTS ix_paper_sessions_user_status ON paper_sessions(user_id, status);
CREATE INDEX IF NOT EXISTS ix_paper_sessions_instruments ON paper_sessions(instrument_id, instrument2_id, timeframe) WHERE status = 'running';

CREATE TABLE IF NOT EXISTS paper_session_activity (
    id BIGSERIAL PRIMARY KEY,
    session_id BIGINT NOT NULL REFERENCES paper_sessions(id) ON DELETE CASCADE,
    event_type VARCHAR(32) NOT NULL CHECK (
        event_type IN (
            'started',
            'paused',
            'resumed',
            'stopped',
			'order_skipped'
        )
    ),
    description VARCHAR NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_paper_session_activity_session
ON paper_session_activity(session_id, created_at DESC);

CREATE TABLE IF NOT EXISTS paper_candle_executions (
    id BIGSERIAL PRIMARY KEY,
    session_id BIGINT NOT NULL REFERENCES paper_sessions(id) ON DELETE CASCADE,
    timeframe VARCHAR(8) NOT NULL,
    candle_timestamp TIMESTAMPTZ NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(session_id, timeframe, candle_timestamp)
);

CREATE TABLE IF NOT EXISTS paper_orders (
    id BIGSERIAL PRIMARY KEY,
    session_id BIGINT NOT NULL REFERENCES paper_sessions(id) ON DELETE CASCADE,
    instrument_id BIGINT NOT NULL REFERENCES instruments(id),
    candle_timestamp TIMESTAMPTZ NOT NULL,
    side VARCHAR(8) NOT NULL CHECK (side IN ('buy','sell')),
    order_type VARCHAR(16) NOT NULL DEFAULT 'market',
    quantity NUMERIC(30,10) NOT NULL,
    signal VARCHAR(64) NOT NULL,
    reference_price NUMERIC(30,10) NOT NULL,
    fill_price NUMERIC(30,10) NOT NULL,
    fee NUMERIC(30,10) NOT NULL DEFAULT 0,
    slippage NUMERIC(30,10) NOT NULL DEFAULT 0,
    status VARCHAR(16) NOT NULL DEFAULT 'filled' CHECK (status IN ('filled','rejected')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
	bid NUMERIC(30,10),
    ask NUMERIC(30,10),
    price_source VARCHAR(16) NOT NULL DEFAULT 'candle'
);
CREATE INDEX IF NOT EXISTS ix_paper_orders_session ON paper_orders(session_id, created_at DESC);

CREATE TABLE IF NOT EXISTS paper_positions (
    id BIGSERIAL PRIMARY KEY,
    session_id BIGINT NOT NULL REFERENCES paper_sessions(id) ON DELETE CASCADE,
    instrument_id BIGINT NOT NULL REFERENCES instruments(id),
    quantity NUMERIC(30,10) NOT NULL DEFAULT 0,
    side VARCHAR(8) NOT NULL DEFAULT 'flat' CHECK (side IN ('long','short','flat')),
    average_entry_price NUMERIC(30,10) NOT NULL DEFAULT 0,
    current_price NUMERIC(30,10) NOT NULL DEFAULT 0,
    realized_pnl NUMERIC(30,10) NOT NULL DEFAULT 0,
    unrealized_pnl NUMERIC(30,10) NOT NULL DEFAULT 0,
    entry_timestamp TIMESTAMPTZ,
    entry_fees NUMERIC(30,10) NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(session_id, instrument_id)
);

CREATE TABLE IF NOT EXISTS paper_trades (
    id BIGSERIAL PRIMARY KEY,
    session_id BIGINT NOT NULL REFERENCES paper_sessions(id) ON DELETE CASCADE,
    instrument_id BIGINT NOT NULL REFERENCES instruments(id),
    side VARCHAR(8) NOT NULL CHECK (side IN ('long','short')),
    quantity NUMERIC(30,10) NOT NULL,
    entry_price NUMERIC(30,10) NOT NULL,
    exit_price NUMERIC(30,10) NOT NULL,
    entry_timestamp TIMESTAMPTZ NOT NULL,
    exit_timestamp TIMESTAMPTZ NOT NULL,
    gross_pnl NUMERIC(30,10) NOT NULL,
    fees NUMERIC(30,10) NOT NULL DEFAULT 0,
    net_pnl NUMERIC(30,10) NOT NULL,
    exit_reason VARCHAR(64),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_paper_trades_session ON paper_trades(session_id, exit_timestamp DESC);

CREATE TABLE market_quotes (
    instrument_id BIGINT PRIMARY KEY REFERENCES instruments(id),
    bid NUMERIC(30,10),
    ask NUMERIC(30,10),
    bid_qty NUMERIC(30,10),
    ask_qty NUMERIC(30,10),
    last NUMERIC(30,10),
    quoted_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS market_spread_stats (
    instrument_id BIGINT NOT NULL REFERENCES instruments(id),
    bucket_start TIMESTAMPTZ NOT NULL,
    avg_spread_bps DOUBLE PRECISION NOT NULL,
    max_spread_bps DOUBLE PRECISION NOT NULL,
    samples INTEGER NOT NULL,
    PRIMARY KEY (instrument_id, bucket_start)
);

CREATE TABLE IF NOT EXISTS exchange_credentials (
    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    exchange VARCHAR(20) NOT NULL DEFAULT 'kraken',
    key_suffix VARCHAR(4) NOT NULL,
    encrypted_credentials TEXT NOT NULL,
    permissions JSONB NOT NULL,
    linked_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS exchange_jobs (
    id BIGSERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    kind VARCHAR(40) NOT NULL,
    params JSONB NOT NULL DEFAULT '{}'::jsonb,
    status VARCHAR(16) NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'running', 'done', 'failed')),
    result JSONB,
    error TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    started_at TIMESTAMPTZ,
    finished_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS ix_exchange_jobs_queued ON exchange_jobs (id) WHERE status = 'queued';

CREATE TABLE IF NOT EXISTS exchange_api_log (
    id BIGSERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    endpoint VARCHAR(64) NOT NULL,
    request_params JSONB,
    http_status INTEGER,
    response JSONB,
    error TEXT,
    started_at TIMESTAMPTZ NOT NULL,
    finished_at TIMESTAMPTZ NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_exchange_api_log_user ON exchange_api_log (user_id, started_at DESC);
