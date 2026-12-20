---
title: RingState Operator Reference (151 Built-in Operators)
description: Full RingState operator reference covering pointwise, horizontal, rolling/EWM/LLT/DMA/bivariate, shift/cumulative, cross-sectional rank/group-agg/OLS_RESID, options pricing/Greeks/IV, datetime extraction, and offline window frames.
tags:
  - dsl
  - streaming
---

This page lists every operator and execution mode supported by the RingState DSL. Function calls and method calls can be used interchangeably. Every operator preserves the input row count and emits new columns for each timestamp cross-section or input record; collapsing rows with `group_by().agg()` belongs in upstream preprocessing. Operators marked `Streaming` run on `BatchEngine`, `StreamEngine`, and `LiveEngine`; operators marked `OfflineOnly` run only on `BatchEngine`.

For a machine-readable catalog of all operators and parameters, fetch [`operators.json`](/ringstate-docs/operators.json). Its top-level fields are `version`, `count` (currently `151`), and `operators`, where each entry contains `name`, `aliases`, `category`, `signature`, `summary`, `over_policy`, `streaming`, and `parameters`. You can also query the same catalog programmatically via `ringstate.lsp.list_operators()` in Python or `listOperators()` in TypeScript.

## 1. Pointwise Operators (`Streaming` + Batch, no `.over()`)

| Category | Function style | Method style | Semantics & notes |
| --- | --- | --- | --- |
| Arithmetic & power | `+`, `-`, `*`, `/`, `//`, `%`, `**`, `POW(a, b)`, `SIGNEDPOWER(x, p)` | `+`, `-`, `*`, `/`, `//`, `%`, `**`, `.pow(p)` | Mixed numeric and temporal types promote at compile time; `Pow` and scalar `Div` match bit-for-bit across batch and streaming; `POW` / `**` promote output to `Float64` |
| Comparison & logic | `==`, `!=`, `<`, `<=`, `>`, `>=`, `&`, `\|`, `~`, `and`, `or`, `not` | `==`, `!=`, `<`, `<=`, `>`, `>=`, `&`, `\|`, `~` | IEEE-754 `NaN`/null-guarded comparisons; three-valued Kleene boolean logic (`false & null` is `false`, `true \| null` is `true`) |
| Bitwise / XOR | `^` (integers and `Bool`) | `^` (integers and `Bool`) | Bitwise XOR for integers, logical XOR for `Bool`; precedence sits between `\|` and `&` |
| Conditionals & clamp | `if(c, t, e)`, `CLIP(x, lo, hi)`, `GREATER(a, b)`, `LESS(a, b)` | `pl.when(c).then(t).otherwise(e)`, `.clip(lo, hi)` | Elementwise branching and null-safe min/max |
| Null / NaN checks & fills | `ISNULL(x)` / `IS_NULL(x)`, `ISNAN(x)` / `IS_NAN(x)`, `FILLNULL(x, v)` / `FILL_NULL(x, v)`, `FILLNAN(x, v)` / `FILL_NAN(x, v)` | `.is_null()`, `.is_nan()`, `.fill_null(v)`, `.fill_nan(v)` | `is_nan` returns `false` on non-float numerics; strictly distinguishes `null` from float `NaN` |
| Finiteness & membership | `IS_NOT_NULL(x)`, `IS_NOT_NAN(x)`, `IS_FINITE(x)`, `IS_INFINITE(x)`, `IS_BETWEEN(x, lo, hi)`, `IS_IN(x, [...] \| LIST)` | `.is_not_null()`, `.is_not_nan()`, `.is_finite()`, `.is_infinite()`, `.is_between(lo, hi, closed=...)`, `.is_in([... ] \| LIST)` | `closed` accepts `"both"` / `"left"` / `"right"` / `"none"`; `IS_IN` / `.is_in` accepts literal lists and compile-time `List[T]` external consts |
| Basic math | `ABS(x)`, `SIGN(x)`, `SQRT(x)`, `LOG(x)`, `EXP(x)` | `.abs()`, `.sign()`, `.sqrt()`, `.log()`, `.exp()` | `ABS` and `SIGN` preserve input dtype (e.g., `Int64 -> Int64`); `SQRT`, `LOG`, `EXP` promote integers and `Decimal` to `Float64` while keeping `Float32` |
| Rounding | `FLOOR(x)`, `CEIL(x)`, `TRUNC(x)`, `ROUND(x[, d])` | `.floor()`, `.ceil()`, `.trunc()`, `.round(decimals=0)` | IEEE-754 `round_ties_even`; integers pass through unchanged |
| Numerically stable math | `LOG1P(x)`, `EXPM1(x)`, `LOG2(x)`, `LOG10(x)`, `CBRT(x)`, `ERF(x)`, `HYPOT(a, b)` | `.log1p()`, `.expm1()`, `.log2()`, `.log10()`, `.cbrt()`, `.erf()`, `.hypot(b)`, `pl.hypot(a, b)` | Batch and stream share the same math implementation; `Float32` is preserved and other types promote to `Float64` |
| Trig & hyperbolic | `SIN`, `COS`, `TAN`, `ASIN`, `ACOS`, `ATAN`, `ATAN2(y, x)` / `ARCTAN2(y, x)`, `SINH`, `COSH`, `TANH` | `.sin()`, `.cos()`, `.tan()`, `.arcsin()` / `.asin()`, `.arccos()` / `.acos()`, `.arctan()` / `.atan()`, `.atan2(x)` / `.arctan2(x)`, `pl.atan2(y, x)` / `pl.arctan2(y, x)`, `.sinh()`, `.cosh()`, `.tanh()` | Integers and `Decimal` promote to `Float64`; `Float32` is preserved; bit-exact across batch and stream |
| Smooth transforms | `PURIFY(x)`, `S_LOG_1P(x)`, `SIGMOID(x)`, `LOGIT(x)`, `SOFTSIGN(x)` | `.purify()`, `.s_log_1p()`, `.sigmoid()`, `.logit()`, `.softsign()` | `PURIFY` maps non-finite values to `null`; `S_LOG_1P` computes `sign(x) * log1p(abs(x))` |
| Literals & casts | `pl.lit(v[, dtype])` | `.cast(dtype[, strict=True])` | Defaults to `strict=True` (`Checked` overflow mode); `strict=False` switches to `Wrapping` mode |

## 2. Horizontal Multi-Column Operators (`Streaming` + Batch, no `.over()`)

| Function style | Method style | Semantics & notes |
| --- | --- | --- |
| `COALESCE(a, b, ...)` | `pl.coalesce(a, b, ...)` | Returns the first non-`null` argument cast to the promoted dtype |
| `HORIZONTAL_SUM(a, b, ...)` | `pl.sum_horizontal(a, b, ...)` | Sums across columns treating `null` as `0`; all-`null` rows return `0` |
| `HORIZONTAL_MEAN(a, b, ...)` | `pl.mean_horizontal(a, b, ...)` | Averages non-`null` values across columns; all-`null` rows return `null` |
| `HORIZONTAL_MIN(a, b, ...)` | `pl.min_horizontal(a, b, ...)` | Minimum across columns ignoring `null` |
| `HORIZONTAL_MAX(a, b, ...)` | `pl.max_horizontal(a, b, ...)` | Maximum across columns ignoring `null` |
| `HORIZONTAL_ANY(a, b, ...)` | `pl.any_horizontal(a, b, ...)` | Three-valued Kleene OR across columns (`true \| null` is `true`) |
| `HORIZONTAL_ALL(a, b, ...)` | `pl.all_horizontal(a, b, ...)` | Three-valued Kleene AND across columns (`false & null` is `false`) |

## 3. Rolling, EWM, LLT, DMA, and Bivariate Time-Series Operators (requires `.over("symbol")`)

Rolling operators accept `min_samples=` (or alias `min_periods=`) to set the minimum valid sample count. Variance and standard deviation default to `ddof=1` (denominator `N - 1`); pass `ddof=0` for denominator `N`. Function and method styles use different default `min_samples`—see [Syntax & Explicit .over()](/ringstate-docs/dsl/syntax/) for the full table:

- Function style: `MEAN`/`SUM`/`MIN`/`MAX`/`IDXMAX`/`IDXMIN`/`DECAY_LINEAR`/`WMA`/`PRODUCT`/`MEDIAN`/`COUNT`/`ROLLING_MAD`/`MAX_DRAWDOWN`/`MAX_DRAWDOWN_RATE` default to `1`; `STD`/`VAR`/`SLOPE`/`RSQUARE`/`RESI`/`ZSCORE` default to `2`; `SKEW` defaults to `3`; `KURT` defaults to `4`.
- Method style: `.rolling_mean`/`.rolling_sum`/`.rolling_std`/`.rolling_var`/`.rolling_min`/`.rolling_max` default to the window length `w`; `.rolling_skew` defaults to `3`; `.rolling_kurt` defaults to `4`; `.rolling_quantile`/`.rolling_median`/`.rolling_count`/`.rolling_mad`/`.rolling_max_drawdown`/`.rolling_max_drawdown_rate` default to `1`.

`EMA`, `LLT`, and `EWM_MEAN` / `EWM_VAR` / `EWM_STD` accept exactly one of the keyword arguments `span=`, `alpha=`, or `halflife=` (alias `half_life=`). `EMA` and `LLT` also accept a positional `span`. `EWM_MEAN` / `EWM_VAR` / `EWM_STD` always use `adjust=False, ignore_nulls=True` (recursive updates skipping nulls) and accept optional `min_samples=` / `min_periods=`. `EWM_VAR` and `EWM_STD` also accept `bias=`: when `bias=False` (default), `min_samples` defaults to `2`; when `bias=True`, it defaults to `1`.

| Category | Function style | Method style | Mode & notes |
| --- | --- | --- | --- |
| Rolling moments, count & product | `SUM(x, w)`, `MEAN(x, w)`, `STD(x, w)`, `VAR(x, w)`, `PRODUCT(x, w)`, `SKEW(x, w)`, `KURT(x, w)`, `COUNT(x, w)`, `ROLLING_MAD(x, w)` | `.rolling_sum(w, ...)`, `.rolling_mean(w, ...)`, `.rolling_std(w, ddof=1, ...)`, `.rolling_var(w, ddof=1, ...)`, `.rolling_skew(w, ...)`, `.rolling_kurt(w, ...)`, `.rolling_count(w)`, `.rolling_mad(w)` | `Streaming`; `O(1)` incremental accumulators with periodic resync; `rolling_count` returns `UInt32` |
| Rolling extrema, quantiles & drawdown | `MIN(x, w)`, `MAX(x, w)`, `IDXMIN(x, w)`, `IDXMAX(x, w)`, `RANK(x, w)`, `QUANTILE(x, w, q)`, `MEDIAN(x, w)`, `MAX_DRAWDOWN(x, w)`, `MAX_DRAWDOWN_RATE(x, w)` | `.rolling_min(w)`, `.rolling_max(w)`, `.rolling_quantile(q, window_size=w)`, `.rolling_median(w)`, `.rolling_max_drawdown(w)`, `.rolling_max_drawdown_rate(w)` | `Streaming`; monotonic deque for extrema, `O(W)` Quickselect for quantiles |
| Weighted, EWM, LLT & DMA | `WMA(x, w)`, `DECAY_LINEAR(x, w)`, `DECAY_EXP(x, w, factor)`, `SMA(x, n, m)`, `EMA(x, span)`, `LLT(x, span)`, `DMA(x, alpha)`, `EWM_MEAN(x, span=\|alpha=\|halflife=...)`, `EWM_VAR(x, ..., bias=False)`, `EWM_STD(x, ..., bias=False)` | `.rolling_decay_exp(w, factor)`, `.llt(span=\|alpha=...)`, `.dma(alpha)`, `.ewm_mean(span=\|alpha=\|halflife=...)`, `.ewm_var(..., bias=False)`, `.ewm_std(..., bias=False)` | `Streaming`; EWM uses `adjust=False, ignore_nulls=True` with `O(1)` recursive updates skipping nulls; `EMA` and `LLT` accept positional `span` or keyword `span=`/`alpha=`/`halflife=`; GF second-order `LLT`; `DMA` supports dynamic per-tick `alpha` expressions |
| Rolling bivariate & OLS | `COV(x, y, w)`, `CORR(x, y, w)`, `SLOPE(x, w)`, `RSQUARE(x, w)`, `RESI(x, w)`, `BETA(y, x, w)`, `INTERCEPT(y, x, w)`, `RESID_XY(y, x, w)`, `RSQUARE_XY(y, x, w)`, `CONDITIONAL_BETA(y, x, cond, w)`, `MULTI_RESI(y, x1, x2, x3, w)` | — | `Streaming`; multiple outputs over the same window fuse into a single kernel state |
| Rolling & event composites | `ZSCORE(x, w)`, `ROLLING_WINSORIZE(x, w[, k])`, `ROLLING_SCALE(x, w)`, `IR(x, w)`, `BARS_LAST(cond)`, `BARS_LAST_COUNT(cond)`, `VALUE_WHEN(cond, x)`, `CROSS(a, b)` | — | Expand at compile time into rolling moment, `CUMSUM_RESET`, `FFILL`, and `REF` primitives |

## 4. Shift, Cumulative, Expanding, and Offline Fills (requires `.over("symbol")`)

| Category | Function style | Method style | Mode & notes |
| --- | --- | --- | --- |
| Shift, diff & returns | `LAG(x, n)`, `REF(x, n)`, `DELTA(x, n)`, `PCT_CHANGE(x[, n])`, `LOG_RETURN(x[, n])` | `.shift(n)`, `.diff(n)`, `.pct_change(n=1)`, `.log_return(n=1)` | `Streaming` when `n >= 0` (returns require `n >= 1`) and partitioned by entity key; lookahead shifts (`n < 0`) in `LAG(x, n)` / `.shift(n)` or non-entity partitions are `OfflineOnly` |
| Cumulative, expanding & scan | `CUMSUM(x)`, `CUMSUM_RESET(x[, reset_cond])`, `CUMPROD(x)`, `CUMMAX(x)`, `CUMMIN(x)`, `FFILL(x)` / `FORWARD_FILL(x)`, `SCANMUL(x, cond)`, `CUMCOUNT(x)`, `EXPANDING_MEAN(x)`, `EXPANDING_VAR(x[, ddof])`, `EXPANDING_STD(x[, ddof])` | `.cum_sum()`, `.cum_sum_reset([reset_cond])`, `.cum_prod()`, `.cum_max()`, `.cum_min()`, `.forward_fill()` / `.ffill()`, `.cum_count()`, `.expanding_mean()`, `.expanding_var(ddof=1)`, `.expanding_std(ddof=1)` | `Streaming`; expanding stats use `O(1)` Welford updates; 1-arg `CUMSUM_RESET` resets on sign change, 2-arg resets when `reset_cond` is true |
| Offline lookahead fills & interpolation | `BFILL(x)` / `BACKWARD_FILL(x)`, `INTERPOLATE(x)` | `.bfill()` / `.backward_fill()`, `.interpolate()` | `OfflineOnly` (lookahead semantics); `BatchEngine` only |

## 5. Cross-Sectional Rank, Broadcast Group Aggregates, and Multivariate OLS (requires `.over("timestamp")` or `.over(["timestamp", "sector"])`)

| Category | Function style | Method style | Mode & notes |
| --- | --- | --- | --- |
| Cross-sectional rank | `RANK(x)` | `.rank(method="average", descending=False, pct=False)` | `method` accepts `average`, `min`, `max`, `dense`, `ordinal`; `pct=True` returns `Float64` percentile ranks; unframed, unordered partitions containing the time key are `Streaming` |
| Broadcast group aggregates | `SUM(x)`, `MEAN(x)`, `MIN(x)`, `MAX(x)`, `COUNT(x)`, `STD(x)`, `VAR(x)`, `MEDIAN(x)`, `QUANTILE(x, q)`, `SKEW(x)`, `KURT(x)`, `NUNIQUE(x)`, `FIRST(x)`, `LAST(x)` | `.sum()`, `.mean()`, `.min()`, `.max()`, `.count()`, `.std()`, `.var()`, `.median()`, `.quantile(q)`, `.skew()`, `.kurtosis()`, `.n_unique()`, `.first()`, `.last()` | Broadcasts group values to every row without reducing row count; `skew` is population skewness (`n >= 3`), `kurtosis` is excess Fisher kurtosis (`n >= 4`), `n_unique` returns `UInt32` |
| Cross-sectional bivariate & multivariate OLS | `COV(x, y)`, `CORR(x, y)`, `OLS_RESID(y, x1, ..., xk)` | `pl.cov(x, y)`, `pl.corr(x, y)` | `OLS_RESID` computes centered multivariate OLS residuals with intercept for 2 to 8 regressors; rows with null/non-finite values, insufficient samples, or rank-deficient partitions return `NaN`; `Streaming` |
| Cross-sectional composites | `ZSCORE(x)`, `WINSORIZE(x[, k])`, `SCALE(x[, a])`, `MAD(x[, n, k])`, `DEMEAN(x)`, `MIN_MAX(x)`, `FILL_MEAN(x)`, `FILL_MIN(x)`, `FILL_MAX(x)`, `REGRESSION_NEUT(y, x)`, `QCUT(x, q)`, `SPEARMAN(x, y)`, `INDNEUTRALIZE(x, group)` | — | Expand into group-agg broadcasts, rank, or cross-sectional correlation plus pointwise ops; all require explicit `.over(...)` |

## 6. Option Pricing, Greeks, and Implied Volatility (`Streaming` + Batch, no `.over()`)

Option operators run pointwise through built-in pricing kernels, accept scalar or columnar expressions, match bit-for-bit across batch and stream, and return `Float64`.

Full signatures:

```text
OPT_PRICE(is_call, s, k, t, r, q, sigma[, model=..., exercise=..., basis=..., steps=...])
OPT_DELTA(is_call, s, k, t, r, q, sigma[, model=..., exercise=..., basis=..., steps=...])
OPT_GAMMA(is_call, s, k, t, r, q, sigma[, model=..., exercise=..., basis=..., steps=...])
OPT_VEGA(is_call, s, k, t, r, q, sigma[, model=..., exercise=..., basis=..., steps=...])
OPT_THETA(is_call, s, k, t, r, q, sigma[, model=..., exercise=..., basis=..., steps=...])
OPT_RHO(is_call, s, k, t, r, q, sigma[, model=..., exercise=..., basis=..., steps=...])
OPT_IV(is_call, price, s, k, t, r, q[, model=...])
```

Positional arguments: `is_call` must be `Bool` (`True` for call, `False` for put). Spot `s`, strike `k`, annualized time to maturity `t`, risk-free rate `r`, dividend or carry yield `q`, volatility `sigma`, and market option price `price` accept any numeric dtype and promote to `Float64` at compile time.

Keyword constraints:

- `model`: `"bsm"`, `"black76"`, `"baw"`, `"binomial"`, or `"trinomial"` (default `"bsm"`). `black76` computes the forward price as `forward = s * exp((r - q) * t)`. `OPT_IV` accepts only `model` and solves `"bsm"`, `"black76"`, and `"baw"`; passing `"binomial"` or `"trinomial"` returns `null` at runtime.
- `exercise`: `"european"` or `"american"`. `bsm` and `black76` support European only; `baw` supports American only (default `"american"`); `binomial` and `trinomial` support both (default `"european"`).
- `basis` (alias `greeks_basis`): `"spot"` or `"forward"`. `black76` supports `"forward"` only (default `"forward"`); `baw`, `binomial`, and `trinomial` support `"spot"` only (default `"spot"`); `bsm` defaults to `"spot"` and also supports `"forward"`.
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

export call_px = OPT_PRICE($is_call, $spot, $strike, $ttm, $rate, $div_yield, $sigma, model="bsm")
export call_delta = OPT_DELTA($is_call, $spot, $strike, $ttm, $rate, $div_yield, $sigma, model="bsm")
export amer_px = OPT_PRICE($is_call, $spot, $strike, $ttm, $rate, $div_yield, $sigma, model="baw", exercise="american")
export iv = OPT_IV($is_call, $mkt_price, $spot, $strike, $ttm, $rate, $div_yield, model="bsm")
```

## 7. Datetime Component Extraction `.dt.*` (`Streaming` + Batch, no `.over()`)

| Function style | Method style | Input dtype | Output dtype |
| --- | --- | --- | --- |
| `DT_YEAR(t)` | `t.dt.year()` | `Date` / `Datetime(ms\|us\|ns)` | `Int32` |
| `DT_MONTH(t)` | `t.dt.month()` | `Date` / `Datetime(ms\|us\|ns)` | `Int8` (1–12) |
| `DT_DAY(t)` | `t.dt.day()` | `Date` / `Datetime(ms\|us\|ns)` | `Int8` (1–31) |
| `DT_WEEKDAY(t)` | `t.dt.weekday()` | `Date` / `Datetime(ms\|us\|ns)` | `Int8` (ISO 1–7) |
| `DT_ORDINAL_DAY(t)` | `t.dt.ordinal_day()` | `Date` / `Datetime(ms\|us\|ns)` | `Int16` (1–366) |
| `DT_HOUR(t)` | `t.dt.hour()` | `Time` / `Datetime(ms\|us\|ns)` | `Int8` (0–23) |
| `DT_MINUTE(t)` | `t.dt.minute()` | `Time` / `Datetime(ms\|us\|ns)` | `Int8` (0–59) |
| `DT_SECOND(t)` | `t.dt.second()` | `Time` / `Datetime(ms\|us\|ns)` | `Int8` (0–59) |

Pre-1970 dates and leap years are supported. Unsupported `.dt.*` methods return diagnostic `E203`.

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
export row_sum = SUM($volume).over(
    partition_by="symbol",
    order_by="timestamp",
    frame=rows(-5, 5),
)

# Value range: 300 units before the current timestamp to the current row
export range_mean = MEAN($close).over(
    partition_by="symbol",
    order_by="timestamp",
    frame=range(-300, current_row),
)

# Peer groups by equal order key: partition start to the current group
export grp_max = MAX($close).over(
    partition_by="symbol",
    order_by="timestamp",
    frame=groups(unbounded_preceding, current_row),
)
```

Custom frames support `sum`, `mean`, `min`, `max`, `count`, `std`, and `var`, broadcast to every row without reducing row count. `median`, `quantile`, `skew`, `kurtosis`, `n_unique`, `first`, `last`, and binary cross-sectional operators do not support custom `frame=` clauses.

The two bounds in `rows(start, end)`, `range(start, end)`, and `groups(start, end)` accept:

- `unbounded_preceding` (or `None` / `null` as the start bound): start of the partition.
- `current_row` (or integer `0`): the current row or peer group.
- `unbounded_following` (or `None` / `null` as the end bound): end of the partition.
- Negative integers (e.g., `-5`) offset backward by N rows, units, or groups; positive integers (e.g., `5`) offset forward.
- `RANGE` frames also accept numeric expressions and `Duration` bounds, such as duration offsets against a `Datetime` sort key.
