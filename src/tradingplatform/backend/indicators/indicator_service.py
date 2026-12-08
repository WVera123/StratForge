import numpy as np
import pandas as pd


class IndicatorService:
    
    @staticmethod
    def calculate_bollinger_bands(
        df: pd.DataFrame,
        period: int,
        std_multiplier: float
    ) -> pd.DataFrame:

        rolling_mean = (
            df["close"]
            .rolling(period)
            .mean()
        )

        rolling_std = (
            df["close"]
            .rolling(period)
            .std()
        )

        df["bb_middle"] = rolling_mean

        df["bb_upper"] = (
            rolling_mean
            + std_multiplier * rolling_std
        )

        df["bb_lower"] = (
            rolling_mean
            - std_multiplier * rolling_std
        )

        return df

    @staticmethod
    def calculate_rsi(
        df: pd.DataFrame,
        period: int
    ) -> pd.DataFrame:

        delta = df["close"].diff()

        gain = delta.clip(lower=0)
        loss = -delta.clip(upper=0)

        avg_gain = gain.ewm(
            alpha=1 / period,
            adjust=False
        ).mean()

        avg_loss = loss.ewm(
            alpha=1 / period,
            adjust=False
        ).mean()

        rs = (
            avg_gain
            / avg_loss.replace(0, np.nan)
        )

        df["rsi"] = (
            100
            - (100 / (1 + rs))
        )

        return df

    @staticmethod
    def calculate_zscore(
        series: pd.Series,
        period: int
    ) -> pd.Series:

        mean = series.rolling(period).mean()

        std = series.rolling(period).std()

        return (
            (series - mean)
            / std.replace(0, np.nan)
        )

    @staticmethod
    def calculate_vwap(
        df: pd.DataFrame
    ) -> pd.DataFrame:

        typical_price = (
            df["high"]
            + df["low"]
            + df["close"]
        ) / 3

        tp_v = typical_price * df["volume"]

        if "timestamp" in df.columns:
            is_daily_or_higher = False
            if len(df) > 1:
                median_delta = df["timestamp"].diff().median()
                if pd.notna(median_delta) and median_delta >= pd.Timedelta(days=1):
                    is_daily_or_higher = True

            if is_daily_or_higher:
                reset_groups = df["timestamp"].dt.year
            else:
                reset_groups = df["timestamp"].dt.date

            cumulative_volume = df.groupby(reset_groups)["volume"].cumsum()
            cumulative_tp_v = tp_v.groupby(reset_groups).cumsum()

        else:
            cumulative_volume = df["volume"].cumsum()
            cumulative_tp_v = tp_v.cumsum()

        df["vwap"] = (
            cumulative_tp_v
            / cumulative_volume.replace(
                0,
                np.nan
            )
        )

        return df

    @staticmethod
    def calculate_mean_reversion_features(
        df: pd.DataFrame,
        parameters
    ) -> pd.DataFrame:

        df = df.copy()

        if getattr(parameters, "use_bollinger", False):
            df = IndicatorService.calculate_bollinger_bands(
                df,
                parameters.bollinger_period,
                parameters.bollinger_multiplier
            )

        if getattr(parameters, "use_rsi", False):
            df = IndicatorService.calculate_rsi(
                df,
                parameters.rsi_period
            )

        if getattr(parameters, "use_zscore", False):
            df["z_score"] = (
                IndicatorService.calculate_zscore(
                    df["close"],
                    parameters.zscore_period
                )
            )

        if getattr(parameters, "use_vwap", False):
            df = IndicatorService.calculate_vwap(df)

        return df

    @staticmethod
    def calculate_moving_averages(
        df: pd.DataFrame,
        short_period: int,
        long_period: int
    ) -> pd.DataFrame:

        df["short_ma"] = df["close"].rolling(short_period).mean()
        df["long_ma"] = df["close"].rolling(long_period).mean()
        return df

    @staticmethod
    def calculate_triple_ma(
        df: pd.DataFrame,
        fast_period: int,
        medium_period: int,
        slow_period: int
    ) -> pd.DataFrame:
        
        df["triple_ma_fast"] = df["close"].rolling(fast_period).mean()
        df["triple_ma_medium"] = df["close"].rolling(medium_period).mean()
        df["triple_ma_slow"] = df["close"].rolling(slow_period).mean()
        return df

    @staticmethod
    def calculate_trend_sma(
        df: pd.DataFrame,
        period: int
    ) -> pd.DataFrame:
        
        df["trend_sma"] = df["close"].rolling(period).mean()
        return df

    @staticmethod
    def calculate_atr_channels(
        df: pd.DataFrame,
        atr_period: int,
        ma_period: int,
        multiplier_upper: float,
        multiplier_lower: float
    ) -> pd.DataFrame:

        high = df["high"]
        low = df["low"]
        close = df["close"]
        prev_close = close.shift(1)

        tr1 = high - low
        tr2 = (high - prev_close).abs()
        tr3 = (low - prev_close).abs()

        true_range = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        
        atr = true_range.rolling(atr_period).mean()
        sma = close.rolling(ma_period).mean()

        df["atr_upper"] = sma + (multiplier_upper * atr)
        df["atr_lower"] = sma - (multiplier_lower * atr)

        return df

    @staticmethod
    def calculate_macd(
        df: pd.DataFrame,
        fast: int,
        slow: int,
        signal: int
    ) -> pd.DataFrame:

        fast_ema = df["close"].ewm(span=fast, adjust=False).mean()
        slow_ema = df["close"].ewm(span=slow, adjust=False).mean()

        df["macd"] = fast_ema - slow_ema
        df["macd_signal"] = df["macd"].ewm(span=signal, adjust=False).mean()
        df["macd_histogram"] = df["macd"] - df["macd_signal"]

        return df

    @staticmethod
    def calculate_adx(
        df: pd.DataFrame,
        period: int
    ) -> pd.DataFrame:

        high = df["high"]
        low = df["low"]
        close = df["close"]

        previous_close = close.shift(1)

        tr1 = high - low
        tr2 = (high - previous_close).abs()
        tr3 = (low - previous_close).abs()

        true_range = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)

        up_move = high.diff()
        down_move = -low.diff()

        plus_dm = pd.Series(
            np.where((up_move > down_move) & (up_move > 0), up_move, 0),
            index=df.index
        )

        minus_dm = pd.Series(
            np.where((down_move > up_move) & (down_move > 0), down_move, 0),
            index=df.index
        )

        atr = true_range.ewm(alpha=1 / period, adjust=False).mean()

        plus_di = (100 * plus_dm.ewm(alpha=1 / period, adjust=False).mean() / atr.replace(0, np.nan))
        minus_di = (100 * minus_dm.ewm(alpha=1 / period, adjust=False).mean() / atr.replace(0, np.nan))

        denominator = (plus_di + minus_di).replace(0, np.nan)

        dx = (100 * (plus_di - minus_di).abs() / denominator)

        df["adx"] = dx.ewm(alpha=1 / period, adjust=False).mean()
        df["plus_di"] = plus_di
        df["minus_di"] = minus_di

        return df

    @staticmethod
    def calculate_donchian(
        df: pd.DataFrame,
        period: int
    ) -> pd.DataFrame:

        df["donchian_upper"] = df["high"].rolling(period).max().shift(1)
        df["donchian_lower"] = df["low"].rolling(period).min().shift(1)
        df["donchian_middle"] = (df["donchian_upper"] + df["donchian_lower"]) / 2

        return df

    @staticmethod
    def calculate_trend_features(
        df: pd.DataFrame,
        parameters
    ) -> pd.DataFrame:

        df = df.copy()

        if getattr(parameters, "use_moving_averages", False):
            df = IndicatorService.calculate_moving_averages(
                df, parameters.short_ma_period, parameters.long_ma_period
            )

        if getattr(parameters, "use_triple_ma", False):
            df = IndicatorService.calculate_triple_ma(
                df, parameters.triple_ma_fast, parameters.triple_ma_medium, parameters.triple_ma_slow
            )

        if getattr(parameters, "use_donchian", False):
            df = IndicatorService.calculate_donchian(
                df, parameters.donchian_period
            )

        if getattr(parameters, "use_bollinger_breakout", False):
            df = IndicatorService.calculate_bollinger_bands(
                df, parameters.bollinger_period, parameters.bollinger_multiplier
            )

        if getattr(parameters, "use_atr_breakout", False):
            df = IndicatorService.calculate_atr_channels(
                df, 
                parameters.atr_period, 
                parameters.atr_ma_period,
                parameters.atr_multiplier_upper,
                parameters.atr_multiplier_lower
            )

        if getattr(parameters, "use_macd", False):
            df = IndicatorService.calculate_macd(
                df, parameters.macd_fast, parameters.macd_slow, parameters.macd_signal
            )

        if getattr(parameters, "use_adx", False):
            df = IndicatorService.calculate_adx(
                df, parameters.adx_period
            )

        if getattr(parameters, "use_trend_filter", False):
            df = IndicatorService.calculate_trend_sma(
                df, parameters.trend_filter_period
            )

        if getattr(parameters, "use_ma_exit", False):
            df["ma_exit_line"] = df["close"].rolling(parameters.ma_exit_period).mean()

        return df

    @staticmethod
    def pairs_hedge_window(parameters) -> int:
        # Trailing window (in candles) used to estimate the hedge ratio.
        zscore_period = int(getattr(parameters, "zscore_period", 50) or 50)
        return max(100, 4 * zscore_period)

    @staticmethod
    def calculate_pairs_features(
        df: pd.DataFrame,
        parameters
    ) -> tuple[pd.DataFrame, float, float]:

        df = df.copy()

        price_a = df["close_a"].astype(float)
        price_b = df["close_b"].astype(float)

        log_a = np.log(price_a.replace(0, np.nan)).ffill()
        log_b = np.log(price_b.replace(0, np.nan)).ffill()

        # Rolling OLS of log_a on log_b over a trailing window, shifted by one
        # candle: the hedge ratio used at candle t is estimated only from
        # candles before t. A single fit over the whole dataset would use
        # future prices (lookahead bias) in the backtest.
        window = IndicatorService.pairs_hedge_window(parameters)
        min_periods = min(window, 30)

        mean_a = log_a.rolling(window, min_periods=min_periods).mean()
        mean_b = log_b.rolling(window, min_periods=min_periods).mean()
        cov_ab = log_a.rolling(window, min_periods=min_periods).cov(log_b)
        var_b = log_b.rolling(window, min_periods=min_periods).var()

        beta_series = (cov_ab / var_b.replace(0, np.nan)).shift(1)
        intercept_series = (mean_a - (cov_ab / var_b.replace(0, np.nan)) * mean_b).shift(1)

        df["hedge_ratio"] = beta_series
        df["intercept"] = intercept_series

        df["spread"] = log_a - (intercept_series + beta_series * log_b)

        zscore_period = getattr(parameters, "zscore_period", 50)
        spread_mean = df["spread"].rolling(zscore_period).mean()
        spread_std = df["spread"].rolling(zscore_period).std()
        df["spread_mean"] = spread_mean
        df["spread_std"] = spread_std
        df["z_score"] = (df["spread"] - spread_mean) / spread_std.replace(0, np.nan)

        corr_period = getattr(parameters, "correlation_period", 50)
        df["rolling_correlation"] = price_a.rolling(corr_period).corr(price_b)

        # Output the exact log prices to accurately visually represent the statistical gap the algorithm sees
        df["normalized_a"] = log_a
        df["normalized_b"] = intercept_series + beta_series * log_b

        # Latest estimate: the ratio that would be used for a new position now.
        valid_beta = beta_series.dropna()
        if valid_beta.empty:
            beta, intercept = 1.0, 0.0
        else:
            beta = float(valid_beta.iloc[-1])
            intercept = float(intercept_series.loc[valid_beta.index[-1]])

        return df, float(beta), float(intercept)

    @staticmethod
    def calculate_rolling_cointegration_pvalues(
        df: pd.DataFrame,
        window: int,
    ) -> np.ndarray | None:
        # Engle-Granger cointegration p-value per candle, on a rolling window.
        #
        # For every window: OLS of log_a on log_b (with constant), then a
        # Dickey-Fuller test (no lags) on the residuals and MacKinnon's
        # p-value for 2 variables. This equals
        # statsmodels.tsa.stattools.coint(a, b, maxlag=0, autolag=None).
        #
        # The window sums are computed with rolling sums, so the cost is O(n)
        # and the p-value is updated every candle instead of once per block.
        # The value at candle t uses only candles before t (shift by one),
        # like the hedge ratio.
        try:
            from statsmodels.tsa.adfvalues import mackinnonp
        except Exception:
            return None

        window = int(window)
        n_rows = len(df)
        if window < 20 or n_rows <= window:
            return np.full(n_rows, np.nan)

        log_a = np.log(df["close_a"].astype(float).replace(0, np.nan)).ffill()
        log_b = np.log(df["close_b"].astype(float).replace(0, np.nan)).ffill()

        # Shift both series to start near zero: the test is translation
        # invariant, and small values keep the rolling sums precise.
        first_valid = log_a.first_valid_index()
        if first_valid is None or log_b.first_valid_index() is None:
            return np.full(n_rows, np.nan)
        a = log_a - log_a.loc[first_valid]
        b = log_b - log_b.loc[log_b.first_valid_index()]

        n = window
        m = n - 1

        def roll(series, length):
            return series.rolling(length, min_periods=length).sum()

        # Cointegrating regression over the n points of the window.
        s_a, s_b = roll(a, n), roll(b, n)
        s_ab, s_bb = roll(a * b, n), roll(b * b, n)
        var_b = s_bb - s_b * s_b / n
        beta = (s_ab - s_a * s_b / n) / var_b.replace(0, np.nan)
        alpha = (s_a - beta * s_b) / n

        # Dickey-Fuller regression d(e_i) = rho * e_(i-1) over the last
        # n - 1 differences of the window.
        lag_a, lag_b = a.shift(1), b.shift(1)
        d_a, d_b = a - lag_a, b - lag_b

        l_a, l_b = roll(lag_a, m), roll(lag_b, m)
        l_aa, l_bb, l_ab = roll(lag_a * lag_a, m), roll(lag_b * lag_b, m), roll(lag_a * lag_b, m)
        sum_da, sum_db = roll(d_a, m), roll(d_b, m)
        la_da, la_db = roll(lag_a * d_a, m), roll(lag_a * d_b, m)
        lb_da, lb_db = roll(lag_b * d_a, m), roll(lag_b * d_b, m)
        da_da, da_db, db_db = roll(d_a * d_a, m), roll(d_a * d_b, m), roll(d_b * d_b, m)

        sxx = (
            l_aa - 2 * alpha * l_a - 2 * beta * l_ab
            + m * alpha * alpha + 2 * alpha * beta * l_b + beta * beta * l_bb
        )
        sxy = (
            la_da - beta * la_db - alpha * sum_da + alpha * beta * sum_db
            - beta * lb_da + beta * beta * lb_db
        )
        syy = da_da - 2 * beta * da_db + beta * beta * db_db

        sxx = sxx.where(sxx > 1e-18)
        rho = sxy / sxx
        ssr = (syy - sxy * sxy / sxx).clip(lower=0.0)
        se = np.sqrt(ssr / (m - 1) / sxx)

        with np.errstate(divide="ignore", invalid="ignore"):
            tstat = np.where(se > 0, rho / se, -np.inf)
        tstat = pd.Series(tstat, index=df.index).where(rho.notna())

        pvalues = IndicatorService.mackinnon_pvalues(tstat.to_numpy())
        if pvalues is None:
            return None

        # Shift: the p-value used at candle t comes from candles before t.
        return pd.Series(pvalues, index=df.index).shift(1).to_numpy()

    @staticmethod
    def mackinnon_pvalues(tstats: np.ndarray, regression: str = "c", n_series: int = 2) -> np.ndarray | None:
        # Vectorised statsmodels.tsa.adfvalues.mackinnonp: same coefficients
        # and same branches, but for a whole array at once instead of one
        # Python call per candle. NaN stays NaN.
        try:
            from scipy.stats import norm
            from statsmodels.tsa import adfvalues
        except Exception:
            return None

        k = n_series - 1
        max_stat = adfvalues._tau_maxs[regression][k]
        min_stat = adfvalues._tau_mins[regression][k]
        star_stat = adfvalues._tau_stars[regression][k]
        small = np.asarray(adfvalues._tau_smallps[regression][k], dtype=float)[::-1]
        large = np.asarray(adfvalues._tau_largeps[regression][k], dtype=float)[::-1]

        values = np.asarray(tstats, dtype=float)
        result = np.full(values.shape, np.nan)
        known = ~np.isnan(values)

        above = known & (values > max_stat)
        below = known & (values < min_stat)
        middle = known & ~above & ~below
        use_small = middle & (values <= star_stat)
        use_large = middle & (values > star_stat)

        result[above] = 1.0
        result[below] = 0.0
        result[use_small] = norm.cdf(np.polyval(small, values[use_small]))
        result[use_large] = norm.cdf(np.polyval(large, values[use_large]))
        return result

    @staticmethod
    def calculate_cointegration_pvalue(
        df: pd.DataFrame
    ) -> float:

        try:
            from statsmodels.tsa.stattools import coint
        except Exception:
            return float("nan")

        clean = df[["close_a", "close_b"]].dropna()

        if len(clean) < 20:
            return float("nan")

        try:
            log_a = np.log(clean["close_a"].astype(float))
            log_b = np.log(clean["close_b"].astype(float))
            _, pvalue, _ = coint(log_a, log_b)
            return float(pvalue)
        except Exception:
            return float("nan")