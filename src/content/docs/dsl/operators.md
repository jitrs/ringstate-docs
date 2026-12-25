---
title: RingState Operator Reference (222 Built-in Operators)
description: Full RingState DSL operator reference covering pointwise, row multi-column, rolling/EWM/LLT/DMA/Kalman/GARCH/sequential monitors/stationarity/bivariate, shift/cumulative, cross-sectional rank/group-agg/ols_resid/projections, options pricing/Greeks/IV, datetime extraction, and offline window frames.
tags:
  - dsl
  - streaming
---

This page lists every canonical RingState DSL operator and execution mode. Every operator has a single lowercase `snake_case` functional spelling (strictly case-sensitive, zero aliases) and preserves the input row count, emitting new columns for each timestamp cross-section or input record; collapsing rows with `group_by().agg()` belongs in upstream preprocessing. Operators marked `Streaming` run on `BatchEngine`, `StreamEngine`, and `LiveEngine`; operators marked `OfflineOnly` run only on `BatchEngine`.

For a machine-readable catalog of all operators and parameters, fetch [`operators.json`](/ringstate-docs/operators.json). Its top-level fields are `version`, `count` (currently `222`), and `operators`, where each entry contains `name`, `aliases`, `category`, `signature`, `summary`, `over_policy`, `streaming`, and `parameters`. You can also query the same catalog programmatically via `ringstate.lsp.list_operators()` in Python or `listOperators()` in TypeScript.

## 1. Pointwise Operators (`Streaming` + Batch, no `.over()`)

| Category | Canonical DSL Syntax | Semantics & notes |
| --- | --- | --- |
| Arithmetic & power | `+`, `-`, `*`, `/`, `//`, `%`, `**`, `signed_power(x, p)` | Mixed numeric and temporal types promote at compile time; `**` and scalar `/` match bit-for-bit across batch and streaming; `**` promotes output to `Float64`; `signed_power(x, p)` computes `sign(x) * abs(x) ** p` |
| Comparison & boolean logic | `==`, `!=`, `<`, `<=`, `>`, `>=`, `and`, `or`, `not` | IEEE-754 `NaN`/null-guarded comparisons; three-valued Kleene boolean logic (`false and null` is `false`, `true or null` is `true`); boolean XOR uses `a != b` |
| Integer bitwise | `&`, `\|`, `^`, `~` | Integer types only (passing `Bool` raises `E401`) |
| Conditionals & clamp | `if(cond, then_expr, else_expr)`, `clip(x, lower_bound, upper_bound)`, `greater(a, b)`, `less(a, b)` | Elementwise branching; `greater`/`less` are null-propagating elementwise max/min (contrast `row_max`/`row_min` which skip nulls) |
| Null / NaN checks & fills | `is_null(x)`, `is_not_null(x)`, `is_nan(x)`, `is_not_nan(x)`, `fill_null(x, value)`, `fill_nan(x, value)` | `is_nan` returns `false` on non-float numerics; strictly distinguishes `null` from float `NaN` |
| Finiteness & membership | `is_finite(x)`, `is_infinite(x)`, `is_between(x, lower_bound, upper_bound, closed="both")`, `is_in(x, [...] \| LIST)` | `closed` accepts `"both"` / `"left"` / `"right"` / `"none"`; `is_in` accepts literal lists and compile-time `List[T]` external consts |
| Basic math | `abs(x)`, `sign(x)`, `sqrt(x)`, `cbrt(x)`, `log(x)`, `exp(x)` | `abs` and `sign` preserve input dtype (e.g., `Int64 -> Int64`); `sqrt`, `cbrt`, `log`, `exp` promote integers and `Decimal` to `Float64` while keeping `Float32` |
| Rounding | `floor(x)`, `ceil(x)`, `trunc(x)`, `round(x, decimals=0)` | IEEE-754 `round_ties_even`; integers pass through unchanged |
| Numerically stable math | `log1p(x)`, `expm1(x)`, `log2(x)`, `log10(x)`, `erf(x)`, `hypot(a, b)` | Batch and stream share the same math implementation; `Float32` is preserved and other types promote to `Float64` |
| Trig & hyperbolic | `sin(x)`, `cos(x)`, `tan(x)`, `asin(x)`, `acos(x)`, `atan(x)`, `atan2(y, x)`, `sinh(x)`, `cosh(x)`, `tanh(x)` | Integers and `Decimal` promote to `Float64`; `Float32` is preserved; bit-exact across batch and stream |
| Smooth transforms & candlestick shape | `purify(x)`, `signed_log1p(x)`, `sigmoid(x)`, `logit(x)`, `softsign(x)`, `soft_threshold(x, tau)`, `wick_asym(open, high, low, close)` | `purify` maps non-finite values to `null`; `signed_log1p` computes `sign(x) * log1p(abs(x))`; `soft_threshold` is the L1 proximal/deadband operator `sign(x) * max(\|x\| - tau, 0)`; `wick_asym` computes candlestick wick asymmetry (`0` when `high <= low`) |
| Literals & casts | `1`, `1.5`, `true`, `false`, `"abc"`, `null`, `cast(x, Type, strict=true)` | Defaults to `strict=true` (`Checked` overflow mode); `strict=false` returns `null` on overflow |

## 2. Row Multi-Column Operators (`Streaming` + Batch, no `.over()`)

| Canonical DSL Syntax | Semantics & notes |
| --- | --- |
| `coalesce(a, b, ...)` | Returns the first non-`null` argument cast to the promoted dtype |
| `row_sum(a, b, ...)` | Sums across columns treating `null` as `0`; all-`null` rows return `0` |
| `row_mean(a, b, ...)` | Averages non-`null` values across columns; all-`null` rows return `null` |
| `row_min(a, b, ...)` | Minimum across columns ignoring `null` |
| `row_max(a, b, ...)` | Maximum across columns ignoring `null` |
| `row_any(a, b, ...)` | Three-valued Kleene OR across columns (`true or null` is `true`) |
| `row_all(a, b, ...)` | Three-valued Kleene AND across columns (`false and null` is `false`) |

## 3. Rolling, EWM, LLT, DMA, and Bivariate Time-Series Operators (requires `.over("symbol")`)

Rolling operators accept `min_samples=` to set the minimum valid sample count. Variance and standard deviation default to `ddof=1` (denominator `N - 1`); pass `ddof=0` for denominator `N`. See [Syntax & Explicit .over()](/ringstate-docs/dsl/syntax/) for default `min_samples` values.

`ewm_mean`, `ewm_var`, `ewm_std` accept exactly one of the keyword arguments `span=`, `alpha=`, or `halflife=`, and always use `adjust=false, ignore_nulls=true` (recursive updates skipping nulls) with optional `min_samples=`. `ewm_var` and `ewm_std` also accept `bias=`: when `bias=false` (default), `min_samples` defaults to `2`; when `bias=true`, it defaults to `1`. `llt` accepts `span=`, `alpha=`, or `halflife=` (and optional `min_samples=1`).

| Category | Canonical DSL Syntax | Mode & notes |
| --- | --- | --- |
| Rolling moments, count & product | `rolling_sum(x, w)`, `rolling_mean(x, w)`, `rolling_std(x, w, ddof=1)`, `rolling_var(x, w, ddof=1)`, `rolling_product(x, w)`, `rolling_skew(x, w)`, `rolling_kurt(x, w)`, `rolling_count(x, w)`, `rolling_mad(x, w)` | `Streaming`; `O(1)` incremental accumulators with periodic resync; `rolling_count` returns `UInt32` |
| Rolling extrema, quantiles & drawdown | `rolling_min(x, w)`, `rolling_max(x, w)`, `rolling_idxmin(x, w)`, `rolling_idxmax(x, w)`, `rolling_rank(x, w)`, `rolling_quantile(x, w, q)`, `rolling_median(x, w)`, `rolling_max_drawdown(x, w)`, `rolling_max_drawdown_rate(x, w)` | `Streaming`; monotonic deque for extrema, `O(W)` Quickselect for quantiles |
| Weighted, EWM, recursive & DMA | `rolling_wma(x, w)`, `rolling_decay_linear(x, w)`, `rolling_decay_exp(x, w, factor)`, `rma(x, n, m)`, `ewm_mean(x, span=\|alpha=\|halflife=)`, `ewm_var(x, ..., bias=false)`, `ewm_std(x, ..., bias=false)`, `llt(x, span=\|alpha=\|halflife=)`, `dma(x, weight)` | `Streaming`; `rma` is Wilder/TDX recursive weighted MA (`alpha = m / n`); EWM uses `adjust=false, ignore_nulls=true` with `O(1)` null-skipping updates; GF second-order `llt`; `dma` supports dynamic per-tick `weight` expressions |
| Rolling bivariate & OLS | `rolling_cov(x, y, w)`, `rolling_corr(x, y, w)`, `rolling_slope(x, w)`, `rolling_rsquare(x, w)`, `rolling_resid(x, w)`, `rolling_beta(y, x, w)`, `rolling_intercept(y, x, w)`, `rolling_resid_xy(y, x, w)`, `rolling_rsquare_xy(y, x, w)`, `rolling_cond_beta(y, x, cond, w)`, `rolling_multi_resid(y, x1, x2, x3, w)` | `Streaming`; multiple outputs over the same window fuse into a single kernel state |
| Rolling & event composites | `rolling_zscore(x, w)`, `rolling_winsorize(x, w, k=3.0)`, `rolling_min_max(x, w)`, `rolling_ir(x, w)`, `rolling_rising(x, w)`, `rolling_falling(x, w)`, `rolling_pivot_high(x, left, right)`, `rolling_pivot_low(x, left, right)`, `bars_last(cond)`, `bars_last_count(cond)`, `value_when(cond, x)`, `cross(a, b)`, `cross_under(a, b)`, `hysteresis(enter, exit)` | Expand at compile time into rolling moment/extrema, `cum_sum_reset`, `ffill`, `scan_mul`, and `lag` primitives; `hysteresis` is a causal binary Schmitt-trigger state latch (latches true on `enter`, resets false on `exit`) |
| Rolling signal, diff, nonlinear & threshold features | `rolling_abs_energy(x, w)`, `rolling_rms(x, w)`, `rolling_cv(x, w, ddof=1)`, `rolling_cid_ce(x, w, normalize=false)`, `rolling_mean_change(x, w)`, `rolling_mean_abs_change(x, w)`, `rolling_abs_sum_changes(x, w)`, `rolling_mean_second_deriv(x, w)`, `rolling_c3(x, w, lag_n=1)`, `rolling_time_reversal_asymmetry(x, w, lag_n=1)`, `rolling_range_count(x, w, lower_bound, upper_bound)`, `rolling_value_count(x, w, value)`, `rolling_ratio_above(x, w, threshold)`, `rolling_ratio_below(x, w, threshold)` | `Streaming`; compile-time composites for energy/RMS/CV, CID-CE complexity, first/second-order diffs, lagged nonlinear moments (`w > 2 * lag_n`), and finite-value counts (`UInt32`) / ratios (`Float64`); reject custom `frame=` |
| Rolling volatility & semi-variance estimators | `rolling_parkinson_vol(high, low, w)`, `rolling_rogers_satchell_vol(open, high, low, close, w)`, `rolling_garman_klass_vol(open, high, low, close, w)`, `rolling_yang_zhang_vol(open, high, low, close, w)`, `rolling_downside_vol(x, w, threshold=0.0)`, `rolling_upside_vol(x, w, threshold=0.0)`, `rolling_semivar_ratio(x, w, threshold=0.0)` | `Streaming`; OHLC range volatility estimators (Parkinson, Rogers-Satchell, Garman-Klass, Yang-Zhang) plus downside/upside semi-deviation and downside semi-variance ratio (`Float64`) |
| Rolling stationarity, mean-reversion & path complexity | `rolling_adf(x, w, lags=1)`, `rolling_hurst(x, w, method="variogram"\|"rs"\|"dfa")`, `rolling_vr(x, w, q=2)`, `rolling_ou_halflife(x, w)`, `rolling_fracdiff(x, d, w)`, `rolling_er(x, w)`, `rolling_lis_lds(x, w)` | `Streaming`; ADF unit-root t-statistic with constant (`lags` in `0..=4`), Hurst exponent (`variogram` / `rs` / `dfa`), Lo-MacKinlay variance ratio, OU half-life, fixed-width fractional differentiation (FFD), Kaufman efficiency ratio, and `LIS - LDS` monotonicity asymmetry |
| Rolling liquidity, microstructure & robust tail | `rolling_rsrs(high, low, w_ols, w_z)`, `corwin_schultz_spread(high, low)`, `rolling_payoff_odds(x, w)`, `rolling_amihud(ret, dollar_vol, w)`, `rolling_bowley_skew(x, w)`, `rolling_median_ad(x, w)`, `rolling_cvar(x, w, alpha=0.05)`, `rolling_semi_beta(y, x, w, quadrant="p"\|"n"\|"m_pos"\|"m_neg")`, `rolling_tail_beta(y, x, w, q=0.10, upper=false)`, `rolling_coskew(y, x, w)`, `rolling_levy_area(x, y, w)` | `Streaming`; right-skewed RSRS, Corwin-Schultz 2-bar spread, gain-to-loss payoff odds, Amihud illiquidity, Bowley quantile skewness, median absolute deviation, rolling lower-tail CVaR, Bollerslev quadrant semi-beta, tail-conditioned OLS beta, Kraus-Litzenberger coskewness, and discrete Lévy signed area |
| Recursive state-space, GARCH & sequential monitors | `kalman_local_trend(x, q=0.01, r=1.0, alpha=0.1)`, `kalman_coint_beta(y, x, q=1e-4, r=1.0, p0=1.0)`, `ewm_garch_vol(x, omega, alpha, beta)`, `e_process(z, mu)`, `e_cusum(z, mu)` | `Streaming`; `O(1)` recursive kernels: 1D Holt-Kalman local trend filter, 2D Joseph-form Kalman cointegration beta filter, strict one-step-ahead predictive GARCH(1,1) volatility, log-space Gaussian likelihood-ratio E-process monitor, and Page/Lorden e-CUSUM changepoint detector |
| Recursive trend & stop-and-reverse | `sar(high, low, acceleration=0.02, maximum=0.2)`, `sarext(high, low, start_value=0.0, offset_on_reverse=0.0, af_init_long=0.02, af_long=0.02, af_max_long=0.2, af_init_short=0.02, af_short=0.02, af_max_short=0.2)`, `supertrend(high, low, close, period=10, multiplier=3.0)`, `supertrend_dir(high, low, close, period=10, multiplier=3.0)` | `Streaming` (on `.over("symbol")`); `O(1)` recursive trend-reversal kernels: TA-Lib `TA_SAR` (`Float64`), TA-Lib `TA_SAREXT` with asymmetric long/short AF and signed output (`+sar` long / `-sar` short, `Float64`), Wilder ATR SuperTrend trailing stop line (`Float64`), and trend direction (`+1` bullish / `-1` bearish, `Int8`) |

### Trend, Pivot, and Cross Composite Operator Semantics

All five composite operators below expand statically at compile time into causal primitives, participate in global CSE, and require an explicit `.over(...)` (typically `.over("symbol")`):

- **`cross_under(a, b)`**: detects `a` crossing below `b`, equivalent to `lag(a, 1) >= lag(b, 1) and a < b` (`Bool` output), following three-valued Kleene `and` semantics (for example, when `a < b` is `false`, the result is still deterministically `false` even on the first row where `lag(...)` is `null`).
- **`rolling_rising(x, w)` / `rolling_falling(x, w)`**: detects whether `x` is strictly increasing (`x > lag(x, 1)` holds for `w` consecutive steps) or strictly decreasing (`x < lag(x, 1)` holds for `w` consecutive steps), returning `Bool`; accepts only orderable numeric, `Decimal`, or temporal types (`Bool` / `String` / `Struct` are not supported). Under three-valued logic, `null` inside the window yields `null` or `false`, while float `NaN` comparisons return `false` (strictly distinguishing `NaN` from `null`).
- **`rolling_pivot_high(x, left, right)` / `rolling_pivot_low(x, left, right)`**: strictly point-in-time (PIT) causal local extremum pivot detection. Triggered on the current row after a `right`-bar confirmation delay, checking whether the candidate `lag(x, right)` is strictly higher/lower (`>` / `<`) than the `left` preceding bars and at least as high/low (`>=` / `<=`) as the `right` following bars (a flat plateau triggers once at its rightmost point). Returns the candidate value when confirmed, or a `null` of the same dtype otherwise; requires `left >= 1`, `right >= 1`, and `right + 1 <= 16,777,216`, and rejects custom `frame=`.

## 4. Shift, Cumulative, Expanding, and Offline Fills (requires `.over("symbol")`)

| Category | Canonical DSL Syntax | Mode & notes |
| --- | --- | --- |
| Shift, diff & returns | `lag(x, n=1)`, `delta(x, n=1)`, `pct_change(x, n=1)`, `log_return(x, n=1)` | `Streaming` when `n >= 0` (returns require `n >= 1`) and partitioned by entity key; lookahead shifts (`lag(x, n)` with `n < 0`) or non-entity partitions are `OfflineOnly` |
| Cumulative, expanding & scan | `cum_sum(x)`, `cum_sum_reset(x[, reset_cond])`, `cum_prod(x)`, `cum_max(x)`, `cum_min(x)`, `cum_count(x)`, `ffill(x)`, `scan_mul(x, cond)`, `expanding_mean(x)`, `expanding_var(x, ddof=1)`, `expanding_std(x, ddof=1)` | `Streaming`; expanding stats use `O(1)` Welford updates; `cum_count` returns `UInt32`; 1-arg `cum_sum_reset` resets on sign change, 2-arg resets when `reset_cond` is true |
| Offline lookahead fills & interpolation | `bfill(x)`, `interpolate(x)` | `OfflineOnly` (lookahead semantics); `BatchEngine` only |

## 5. Cross-Sectional Rank, Broadcast Group Aggregates, and Multivariate OLS (requires `.over("timestamp")` or `.over(["timestamp", "sector"])`)

| Category | Canonical DSL Syntax | Mode & notes |
| --- | --- | --- |
| Cross-sectional rank | `rank(x, method="average", descending=false, pct=false)` | `method` accepts `average`, `min`, `max`, `dense`, `ordinal`; `pct=true` returns `Float64` percentile ranks; unframed, unordered partitions containing the time key are `Streaming` |
| Broadcast group aggregates | `sum(x)`, `mean(x)`, `min(x)`, `max(x)`, `count(x)`, `std(x)`, `var(x)`, `median(x)`, `quantile(x, q)`, `cvar(x, alpha=0.05)`, `skew(x)`, `kurt(x)`, `n_unique(x)`, `first(x)`, `last(x)` | Broadcasts group values to every row without reducing row count; `cvar` is full-partition lower-tail Conditional Value-at-Risk (Expected Shortfall); `skew` is population skewness (`n >= 3`), `kurt` is excess Fisher kurtosis (`n >= 4`), `n_unique` returns `UInt32` |
| Cross-sectional bivariate & multivariate OLS | `cov(x, y)`, `corr(x, y)`, `spearman(x, y)`, `ols_resid(y, x1, ..., xk)`, `regression_neut(y, x)` | `ols_resid` computes centered multivariate OLS residuals with intercept for 2 to 8 regressors (`regression_neut` for 1 regressor); rows with null/non-finite values, insufficient samples, or rank-deficient partitions return `NaN`; `Streaming` |
| Cross-sectional composites & constrained projections | `zscore(x)`, `demean(x)`, `min_max(x)`, `scale(x, a=1.0)`, `winsorize(x, k=3.0)`, `mad_winsorize(x, n=3.0, k=1.4826)`, `qcut(x, q)`, `fill_mean(x)`, `fill_min(x)`, `fill_max(x)`, `n_eff(x)`, `project_box_zero_sum(x, limit)`, `project_simplex(x, lo=0.0, hi=1.0, total=1.0)` | Expand into group-agg broadcasts, rank, pointwise ops, or cross-sectional Euclidean projections (`n_eff` is effective number of bets `sum(\|x\|)^2 / sum(x^2)`, `project_box_zero_sum` projects onto the zero-sum box, `project_simplex` projects onto the bounded simplex); all require explicit `.over(...)` |

## 6. Option Pricing, Greeks, and Implied Volatility (`Streaming` + Batch, no `.over()`)

Option operators run pointwise through built-in pricing kernels, accept scalar or columnar expressions, match bit-for-bit across batch and stream, and return `Float64`.

Full signatures:

```text
opt_price(is_call, spot, strike, tau, rate, div_yield, vol[, model=..., exercise=..., basis=..., steps=...])
opt_delta(is_call, spot, strike, tau, rate, div_yield, vol[, model=..., exercise=..., basis=..., steps=...])
opt_gamma(is_call, spot, strike, tau, rate, div_yield, vol[, model=..., exercise=..., basis=..., steps=...])
opt_vega(is_call, spot, strike, tau, rate, div_yield, vol[, model=..., exercise=..., basis=..., steps=...])
opt_theta(is_call, spot, strike, tau, rate, div_yield, vol[, model=..., exercise=..., basis=..., steps=...])
opt_rho(is_call, spot, strike, tau, rate, div_yield, vol[, model=..., exercise=..., basis=..., steps=...])
opt_iv(is_call, price, spot, strike, tau, rate, div_yield[, model=...])
```

Positional arguments: `is_call` must be `Bool` (`true` for call, `false` for put). Spot `spot`, strike `strike`, annualized time to maturity `tau`, risk-free rate `rate`, dividend or carry yield `div_yield`, volatility `vol`, and market option price `price` accept any numeric dtype and promote to `Float64` at compile time.

Keyword constraints:

- `model`: `"bsm"`, `"black76"`, `"baw"`, `"binomial"`, or `"trinomial"` (default `"bsm"`). `black76` computes the forward price as `forward = spot * exp((rate - div_yield) * tau)`. `opt_iv` accepts only `model` and solves `"bsm"`, `"black76"`, and `"baw"`; passing `"binomial"` or `"trinomial"` returns `null` at runtime.
- `exercise`: `"european"` or `"american"`. `bsm` and `black76` support European only; `baw` supports American only (default `"american"`); `binomial` and `trinomial` support both (default `"european"`).
- `basis`: `"spot"` or `"forward"`. `black76` supports `"forward"` only (default `"forward"`); `baw`, `binomial`, and `trinomial` support `"spot"` only (default `"spot"`); `bsm` defaults to `"spot"` and also supports `"forward"`.
- `steps`: used only by `"binomial"` and `"trinomial"`, valid range `1` to `4096`, default `200`.

Greeks units and invalid values: `vega` is per 1% volatility change, `theta` is per calendar day, and `rho` is per 1% rate change. Invalid inputs, out-of-range parameters, and non-convergent IV solves return `null`.

Example script:

```python
schema {
    symbol: String
    timestamp: Int64
    is_call: Bool
    spot: Float64
    strike: Float64
    ttm: Float64
    rate: Float64
    div_yield: Float64
    sigma: Float64
    mkt_price: Float64
}

key entity = "symbol"
key time = "timestamp"

export call_px = opt_price($is_call, $spot, $strike, $ttm, $rate, $div_yield, $sigma, model="bsm")
export call_delta = opt_delta($is_call, $spot, $strike, $ttm, $rate, $div_yield, $sigma, model="bsm")
export amer_px = opt_price($is_call, $spot, $strike, $ttm, $rate, $div_yield, $sigma, model="baw", exercise="american")
export iv = opt_iv($is_call, $mkt_price, $spot, $strike, $ttm, $rate, $div_yield, model="bsm")
```

## 7. Datetime Component Extraction `dt_*` (`Streaming` + Batch, no `.over()`)

| Canonical DSL Syntax | Input dtype | Output dtype |
| --- | --- | --- |
| `dt_year(t)` | `Date` / `Datetime("ms"\|"us"\|"ns")` | `Int32` |
| `dt_month(t)` | `Date` / `Datetime("ms"\|"us"\|"ns")` | `Int8` (1–12) |
| `dt_day(t)` | `Date` / `Datetime("ms"\|"us"\|"ns")` | `Int8` (1–31) |
| `dt_weekday(t)` | `Date` / `Datetime("ms"\|"us"\|"ns")` | `Int8` (ISO 1–7) |
| `dt_ordinal_day(t)` | `Date` / `Datetime("ms"\|"us"\|"ns")` | `Int16` (1–366) |
| `dt_hour(t)` | `Time` / `Datetime("ms"\|"us"\|"ns")` | `Int8` (0–23) |
| `dt_minute(t)` | `Time` / `Datetime("ms"\|"us"\|"ns")` | `Int8` (0–59) |
| `dt_second(t)` | `Time` / `Datetime("ms"\|"us"\|"ns")` | `Int8` (0–59) |

Pre-1970 dates and leap years are supported.

## 8. Offline Custom Window Frames (`OfflineOnly`, `BatchEngine` only)

```python
schema {
    symbol: String
    timestamp: Int64
    close: Float64
    volume: Float64
}

key entity = "symbol"
key time = "timestamp"

# Row offset: 5 rows preceding to 5 rows following the current row
export win_row_sum = sum($volume).over(
    "symbol",
    order_by="timestamp",
    frame=rows(-5, 5),
)

# Value range: 300 units before the current timestamp to the current row
export range_mean = mean($close).over(
    "symbol",
    order_by="timestamp",
    frame=range(-300, current_row),
)

# Peer groups by equal order key: partition start to the current group
export grp_max = max($close).over(
    "symbol",
    order_by="timestamp",
    frame=groups(unbounded_preceding, current_row),
)
```

Custom frames support `sum`, `mean`, `min`, `max`, `count`, `std`, and `var`, broadcast to every row without reducing row count. `median`, `quantile`, `skew`, `kurt`, `n_unique`, `first`, `last`, and binary cross-sectional operators do not support custom `frame=` clauses.

The two bounds in `rows(start, end)`, `range(start, end)`, and `groups(start, end)` accept:

- `unbounded_preceding` (or `null` as the start bound): start of the partition.
- `current_row` (or integer `0`): the current row or peer group.
- `unbounded_following` (or `null` as the end bound): end of the partition.
- Negative integers (e.g., `-5`) offset backward by N rows, units, or groups; positive integers (e.g., `5`) offset forward.
- `range` frames also accept numeric expressions and `Duration` bounds, such as `cast(-300, Duration("ms"))` offsets against a `Datetime` sort key.
