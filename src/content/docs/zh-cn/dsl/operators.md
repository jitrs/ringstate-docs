---
title: RingState 全量算子参考 - 151 个内置算子
description: RingState 全量算子参考：逐点算子、横向多列、时序滚动/EWM/LLT/DMA/二元回归、Shift/累积、截面排序与组内统计回填及 OLS_RESID、期权定价与 Greeks/IV、时间提取及离线窗口帧。
tags:
  - dsl
  - streaming
---

本页列出 RingState DSL 支持的全部算子与执行模式；函数写法与点号方法写法可按习惯自由选用。所有算子均保持输入与输出行数一致，按每个时间截面或每条输入记录生成新派生列；将多行合并为单行的分组汇总属于上游预处理职责。标注为 `Streaming` 的算子可运行在 `BatchEngine`、`StreamEngine` 和 `LiveEngine` 上；标注为 `OfflineOnly` 的算子仅支持 `BatchEngine`。

如需机读版全量算子与参数清单，可直接访问 [`operators.json`](/ringstate-docs/operators.json)，顶层含 `version`、`count`，当前为 `151`，以及 `operators` 数组，每项包含 `name`、`aliases`、`category`、`signature`、`summary`、`over_policy`、`streaming`、`parameters` 字段。程序内也可直接调用 Python 的 `ringstate.lsp.list_operators()` 或 TypeScript 的 `listOperators()` 获取同一目录。

## 1. 逐点算子：Streaming + Batch，无需 `.over()`

| 类别 | 函数写法 | 方法写法 | 语义与说明 |
| --- | --- | --- | --- |
| 算术与幂 | `+`, `-`, `*`, `/`, `//`, `%`, `**`, `POW(a, b)`, `SIGNEDPOWER(x, p)` | `+`, `-`, `*`, `/`, `//`, `%`, `**`, `.pow(p)` | 混合数值与时间类型在编译期自动提升；`Pow` 与标量 `Div` 在批处理与流式模式下结果一致；`POW` / `**` 将输出提升为 `Float64` |
| 比较与逻辑 | `==`, `!=`, `<`, `<=`, `>`, `>=`, `&`, `\|`, `~`, `and`, `or`, `not` | `==`, `!=`, `<`, `<=`, `>`, `>=`, `&`, `\|`, `~` | IEEE-754 `NaN` / null 保护比较；三值 Kleene 布尔逻辑，如 `false & null` 为 `false`，`true \| null` 为 `true` |
| 按位 / 异或 | `^`，支持整数与 `Bool` | `^`，支持整数与 `Bool` | 整数按位异或，布尔逻辑异或，优先级介于 `\|` 与 `&` 之间 |
| 条件与截断 | `if(c, t, e)`, `CLIP(x, lo, hi)`, `GREATER(a, b)`, `LESS(a, b)` | `pl.when(c).then(t).otherwise(e)`, `.clip(lo, hi)` | 逐元素条件分支与空值安全极值 |
| Null / NaN 判断与填充 | `ISNULL(x)` / `IS_NULL(x)`, `ISNAN(x)` / `IS_NAN(x)`, `FILLNULL(x, v)` / `FILL_NULL(x, v)`, `FILLNAN(x, v)` / `FILL_NAN(x, v)` | `.is_null()`, `.is_nan()`, `.fill_null(v)`, `.fill_nan(v)` | 非浮点数值上 `is_nan` 返回 `false`；严格区分 `null` 缺失值与浮点 `NaN` |
| 有限性与成员判断 | `IS_NOT_NULL(x)`, `IS_NOT_NAN(x)`, `IS_FINITE(x)`, `IS_INFINITE(x)`, `IS_BETWEEN(x, lo, hi)`, `IS_IN(x, [...] \| LIST)` | `.is_not_null()`, `.is_not_nan()`, `.is_finite()`, `.is_infinite()`, `.is_between(lo, hi, closed=...)`, `.is_in([... ] \| LIST)` | `closed` 支持 `"both"` / `"left"` / `"right"` / `"none"`；`IS_IN` / `.is_in` 支持字面量列表与编译期 `List[T]` 外部常量 |
| 基础数学 | `ABS(x)`, `SIGN(x)`, `SQRT(x)`, `LOG(x)`, `EXP(x)` | `.abs()`, `.sign()`, `.sqrt()`, `.log()`, `.exp()` | `ABS` 与 `SIGN` 保持输入类型不变，例如 `Int64 -> Int64`；`SQRT`、`LOG`、`EXP` 将整数和 `Decimal` 提升为 `Float64`，`Float32` 保持精度 |
| 取整与舍入 | `FLOOR(x)`, `CEIL(x)`, `TRUNC(x)`, `ROUND(x[, d])` | `.floor()`, `.ceil()`, `.trunc()`, `.round(decimals=0)` | IEEE-754 偶数舍入 `round_ties_even`；整数类型原样返回 |
| 数值稳定数学 | `LOG1P(x)`, `EXPM1(x)`, `LOG2(x)`, `LOG10(x)`, `CBRT(x)`, `ERF(x)`, `HYPOT(a, b)` | `.log1p()`, `.expm1()`, `.log2()`, `.log10()`, `.cbrt()`, `.erf()`, `.hypot(b)`, `pl.hypot(a, b)` | Batch 与 Stream 共享同一套数学实现，`Float32` 保持精度，其余提升为 `Float64` |
| 三角与双曲函数 | `SIN`, `COS`, `TAN`, `ASIN`, `ACOS`, `ATAN`, `ATAN2(y, x)` / `ARCTAN2(y, x)`, `SINH`, `COSH`, `TANH` | `.sin()`, `.cos()`, `.tan()`, `.arcsin()` / `.asin()`, `.arccos()` / `.acos()`, `.arctan()` / `.atan()`, `.atan2(x)` / `.arctan2(x)`, `pl.atan2(y, x)` / `pl.arctan2(y, x)`, `.sinh()`, `.cosh()`, `.tanh()` | 整数和 `Decimal` 提升为 `Float64`，`Float32` 保持精度；批流逐位一致 |
| 平滑变换 | `PURIFY(x)`, `S_LOG_1P(x)`, `SIGMOID(x)`, `LOGIT(x)`, `SOFTSIGN(x)` | `.purify()`, `.s_log_1p()`, `.sigmoid()`, `.logit()`, `.softsign()` | `PURIFY` 将非有限值映射为 `null`；`S_LOG_1P` 计算 `sign(x) * log1p(abs(x))` |
| 字面量与类型转换 | `pl.lit(v[, dtype])` | `.cast(dtype[, strict=True])` | 默认 `strict=True`，启用 `Checked` 溢出检查；`strict=False` 切换为 `Wrapping` 回绕模式 |

## 2. 横向多列算子：Streaming + Batch，无需 `.over()`

| 函数写法 | 方法写法 | 语义与说明 |
| --- | --- | --- |
| `COALESCE(a, b, ...)` | `pl.coalesce(a, b, ...)` | 返回参数中第一个非 `null` 值，统一为提升后的类型 |
| `HORIZONTAL_SUM(a, b, ...)` | `pl.sum_horizontal(a, b, ...)` | `null` 视作 `0` 横向求和，全 `null` 返回 `0` |
| `HORIZONTAL_MEAN(a, b, ...)` | `pl.mean_horizontal(a, b, ...)` | 跳过 `null` 横向求均值，全 `null` 返回 `null` |
| `HORIZONTAL_MIN(a, b, ...)` | `pl.min_horizontal(a, b, ...)` | 跳过 `null` 求横向最小值 |
| `HORIZONTAL_MAX(a, b, ...)` | `pl.max_horizontal(a, b, ...)` | 跳过 `null` 求横向最大值 |
| `HORIZONTAL_ANY(a, b, ...)` | `pl.any_horizontal(a, b, ...)` | 三值 Kleene 横向逻辑或，如 `true \| null` 为 `true` |
| `HORIZONTAL_ALL(a, b, ...)` | `pl.all_horizontal(a, b, ...)` | 三值 Kleene 横向逻辑与，如 `false & null` 为 `false` |

## 3. 时序滚动、EWM、LLT、DMA 与二元回归：需显式 `.over("symbol")`

滚动算子支持通过 `min_samples=` 或别名 `min_periods=` 指定最小有效样本数；滚动方差与标准差默认 `ddof=1`，即分母为 N - 1，设为 `0` 时分母为 N。两种写法的默认 `min_samples` 不同，完整对照见 [语法与显式 .over()](/ringstate-docs/zh-cn/dsl/syntax/)：

- 函数写法：`MEAN`/`SUM`/`MIN`/`MAX`/`IDXMAX`/`IDXMIN`/`DECAY_LINEAR`/`WMA`/`PRODUCT`/`MEDIAN`/`COUNT`/`ROLLING_MAD`/`MAX_DRAWDOWN`/`MAX_DRAWDOWN_RATE` 默认 `1`；`STD`/`VAR`/`SLOPE`/`RSQUARE`/`RESI`/`ZSCORE` 默认 `2`；`SKEW` 默认 `3`；`KURT` 默认 `4`。
- 方法写法：`.rolling_mean`/`.rolling_sum`/`.rolling_std`/`.rolling_var`/`.rolling_min`/`.rolling_max` 默认等于窗口长度 `w`；`.rolling_skew` 默认 `3`；`.rolling_kurt` 默认 `4`；`.rolling_quantile`/`.rolling_median`/`.rolling_count`/`.rolling_mad`/`.rolling_max_drawdown`/`.rolling_max_drawdown_rate` 默认 `1`。

`EMA`、`LLT` 与 `EWM_MEAN` / `EWM_VAR` / `EWM_STD` 均支持以关键字指定 `span=`、`alpha=`、`halflife=` 或别名 `half_life=` 三者之一，且仅能指定其一；`EMA` 与 `LLT` 也支持直接按位置传入 `span`。`EWM_MEAN` / `EWM_VAR` / `EWM_STD` 固定使用 `adjust=False, ignore_nulls=True`，即递推更新并跳过空值，可选 `min_samples=` / `min_periods=`。`EWM_VAR` 与 `EWM_STD` 还支持 `bias=`，默认 `False` 且此时默认 `min_samples=2`，`bias=True` 时默认 `min_samples=1`。

| 类别 | 函数写法 | 方法写法 | 模式与说明 |
| --- | --- | --- | --- |
| 滚动矩、计数与积 | `SUM(x, w)`, `MEAN(x, w)`, `STD(x, w)`, `VAR(x, w)`, `PRODUCT(x, w)`, `SKEW(x, w)`, `KURT(x, w)`, `COUNT(x, w)`, `ROLLING_MAD(x, w)` | `.rolling_sum(w, ...)`, `.rolling_mean(w, ...)`, `.rolling_std(w, ddof=1, ...)`, `.rolling_var(w, ddof=1, ...)`, `.rolling_skew(w, ...)`, `.rolling_kurt(w, ...)`, `.rolling_count(w)`, `.rolling_mad(w)` | `Streaming`；`O(1)` 增量累加器加周期重同步；`rolling_count` 返回 `UInt32` |
| 滚动极值、分位与回撤 | `MIN(x, w)`, `MAX(x, w)`, `IDXMIN(x, w)`, `IDXMAX(x, w)`, `RANK(x, w)`, `QUANTILE(x, w, q)`, `MEDIAN(x, w)`, `MAX_DRAWDOWN(x, w)`, `MAX_DRAWDOWN_RATE(x, w)` | `.rolling_min(w)`, `.rolling_max(w)`, `.rolling_quantile(q, window_size=w)`, `.rolling_median(w)`, `.rolling_max_drawdown(w)`, `.rolling_max_drawdown_rate(w)` | `Streaming`；单调双端队列求极值，`O(W)` Quickselect 求分位数 |
| 加权、EWM、LLT 与 DMA | `WMA(x, w)`, `DECAY_LINEAR(x, w)`, `DECAY_EXP(x, w, factor)`, `SMA(x, n, m)`, `EMA(x, span)`, `LLT(x, span)`, `DMA(x, alpha)`, `EWM_MEAN(x, span=\|alpha=\|halflife=...)`, `EWM_VAR(x, ..., bias=False)`, `EWM_STD(x, ..., bias=False)` | `.rolling_decay_exp(w, factor)`, `.llt(span=\|alpha=...)`, `.dma(alpha)`, `.ewm_mean(span=\|alpha=\|halflife=...)`, `.ewm_var(..., bias=False)`, `.ewm_std(..., bias=False)` | `Streaming`；EWM 固定 `adjust=False, ignore_nulls=True`，以 `O(1)` 递推更新并跳过空值；`EMA` 与 `LLT` 同时支持位置参数 `span` 与关键字参数 `span=`/`alpha=`/`halflife=`；广发二阶 `LLT`；`DMA` 支持逐截面动态 `alpha` 表达式 |
| 滚动二元统计与 OLS | `COV(x, y, w)`, `CORR(x, y, w)`, `SLOPE(x, w)`, `RSQUARE(x, w)`, `RESI(x, w)`, `BETA(y, x, w)`, `INTERCEPT(y, x, w)`, `RESID_XY(y, x, w)`, `RSQUARE_XY(y, x, w)`, `CONDITIONAL_BETA(y, x, cond, w)`, `MULTI_RESI(y, x1, x2, x3, w)` | — | `Streaming`；同窗多输出自动融合为单一内核状态 |
| 滚动与事件复合算子 | `ZSCORE(x, w)`, `ROLLING_WINSORIZE(x, w[, k])`, `ROLLING_SCALE(x, w)`, `IR(x, w)`, `BARS_LAST(cond)`, `BARS_LAST_COUNT(cond)`, `VALUE_WHEN(cond, x)`, `CROSS(a, b)` | — | 编译期展开为滚动矩、`CUMSUM_RESET`、`FFILL` 与 `REF` 原语 |

## 4. Shift、累积、扩展窗口与离线填充：需显式 `.over("symbol")`

| 类别 | 函数写法 | 方法写法 | 模式与说明 |
| --- | --- | --- | --- |
| 移位、差分与收益率 | `LAG(x, n)`, `REF(x, n)`, `DELTA(x, n)`, `PCT_CHANGE(x[, n])`, `LOG_RETURN(x[, n])` | `.shift(n)`, `.diff(n)`, `.pct_change(n=1)`, `.log_return(n=1)` | `n >= 0`、收益率要求 `n >= 1` 且按实体分组时为 `Streaming`；`LAG(x, n)` / `.shift(n)` 中 `n < 0` 的前视移位或非实体分组为 `OfflineOnly` |
| 累积、扩展与扫描 | `CUMSUM(x)`, `CUMSUM_RESET(x[, reset_cond])`, `CUMPROD(x)`, `CUMMAX(x)`, `CUMMIN(x)`, `FFILL(x)` / `FORWARD_FILL(x)`, `SCANMUL(x, cond)`, `CUMCOUNT(x)`, `EXPANDING_MEAN(x)`, `EXPANDING_VAR(x[, ddof])`, `EXPANDING_STD(x[, ddof])` | `.cum_sum()`, `.cum_sum_reset([reset_cond])`, `.cum_prod()`, `.cum_max()`, `.cum_min()`, `.forward_fill()` / `.ffill()`, `.cum_count()`, `.expanding_mean()`, `.expanding_var(ddof=1)`, `.expanding_std(ddof=1)` | `Streaming`；扩展统计采用 `O(1)` Welford 算法；1 参 `CUMSUM_RESET` 遇变号清零，2 参遇 `reset_cond` 为真清零 |
| 离线前视填充与插值 | `BFILL(x)` / `BACKWARD_FILL(x)`, `INTERPOLATE(x)` | `.bfill()` / `.backward_fill()`, `.interpolate()` | `OfflineOnly`，含前视语义，仅支持 `BatchEngine` |

## 5. 截面排序、组内统计回填与多元回归：需显式 `.over("timestamp")` 或 `.over(["timestamp", "sector"])`

| 类别 | 函数写法 | 方法写法 | 模式与说明 |
| --- | --- | --- | --- |
| 截面排序 | `RANK(x)` | `.rank(method="average", descending=False, pct=False)` | `method` 支持 `average`、`min`、`max`、`dense`、`ordinal`；`pct=True` 返回 `Float64` 分位比例；含时间键的无帧无序分区为 `Streaming` |
| 组内统计回填 | `SUM(x)`, `MEAN(x)`, `MIN(x)`, `MAX(x)`, `COUNT(x)`, `STD(x)`, `VAR(x)`, `MEDIAN(x)`, `QUANTILE(x, q)`, `SKEW(x)`, `KURT(x)`, `NUNIQUE(x)`, `FIRST(x)`, `LAST(x)` | `.sum()`, `.mean()`, `.min()`, `.max()`, `.count()`, `.std()`, `.var()`, `.median()`, `.quantile(q)`, `.skew()`, `.kurtosis()`, `.n_unique()`, `.first()`, `.last()` | 将组内统计值回填到每行，不减少行数；`skew` 为 `n >= 3` 的总体偏度，`kurtosis` 为 `n >= 4` 的超额 Fisher 峰度，`n_unique` 返回 `UInt32` |
| 截面二元与多元 OLS | `COV(x, y)`, `CORR(x, y)`, `OLS_RESID(y, x1, ..., xk)` | `pl.cov(x, y)`, `pl.corr(x, y)` | `OLS_RESID` 求解带截距的中心化多元 OLS 残差，支持 2 到 8 个自变量；含空值、非有限值行以及样本不足或秩亏分区返回 `NaN`；`Streaming` |
| 截面复合算子 | `ZSCORE(x)`, `WINSORIZE(x[, k])`, `SCALE(x[, a])`, `MAD(x[, n, k])`, `DEMEAN(x)`, `MIN_MAX(x)`, `FILL_MEAN(x)`, `FILL_MIN(x)`, `FILL_MAX(x)`, `REGRESSION_NEUT(y, x)`, `QCUT(x, q)`, `SPEARMAN(x, y)`, `INDNEUTRALIZE(x, group)` | — | 展开为组内统计回填、排序或截面相关加逐点算子，均需显式 `.over(...)` |

## 6. 期权定价、Greeks 与隐含波动率：Streaming + Batch，无需 `.over()`

期权算子由内置期权定价内核按逐点方式计算，支持传入标量或列式表达式，批流逐位一致，返回值类型为 `Float64`。

完整签名如下：

```text
OPT_PRICE(is_call, s, k, t, r, q, sigma[, model=..., exercise=..., basis=..., steps=...])
OPT_DELTA(is_call, s, k, t, r, q, sigma[, model=..., exercise=..., basis=..., steps=...])
OPT_GAMMA(is_call, s, k, t, r, q, sigma[, model=..., exercise=..., basis=..., steps=...])
OPT_VEGA(is_call, s, k, t, r, q, sigma[, model=..., exercise=..., basis=..., steps=...])
OPT_THETA(is_call, s, k, t, r, q, sigma[, model=..., exercise=..., basis=..., steps=...])
OPT_RHO(is_call, s, k, t, r, q, sigma[, model=..., exercise=..., basis=..., steps=...])
OPT_IV(is_call, price, s, k, t, r, q[, model=...])
```

位置参数要求：`is_call` 必须为 `Bool`，`True` 表示看涨、`False` 表示看跌；标的价 `s`、行权价 `k`、年化剩余期限 `t`、无风险利率 `r`、分红率或贴水率 `q`、波动率 `sigma` 与市场期权价 `price` 接受任意数值类型，并在编译期统一为 `Float64`。

关键字参数约束：

- `model`：支持 `"bsm"`、`"black76"`、`"baw"`、`"binomial"`、`"trinomial"`，默认为 `"bsm"`。`black76` 使用 `forward = s * exp((r - q) * t)` 计算远期价格。`OPT_IV` 仅接受 `model` 关键字参数且仅求解 `"bsm"`、`"black76"` 与 `"baw"`；传入 `"binomial"` 或 `"trinomial"` 时运行期返回 `null`。
- `exercise`：支持 `"european"` 与 `"american"`。`bsm` 与 `black76` 仅支持欧式；`baw` 仅支持美式且默认 `"american"`；`binomial` 与 `trinomial` 同时支持欧式与美式，默认 `"european"`。
- `basis` 或别名 `greeks_basis`：支持 `"spot"` 与 `"forward"`。`black76` 仅支持且默认 `"forward"`；`baw`、`binomial`、`trinomial` 仅支持且默认 `"spot"`；`bsm` 默认 `"spot"`，也支持 `"forward"`。
- `steps`：仅用于 `"binomial"` 与 `"trinomial"`，取值范围为 1 到 4096，默认 200。

Greeks 单位与异常返回值：`vega` 按波动率每变动 1% 计量，`theta` 按每日历日计量，`rho` 按利率每变动 1% 计量。无效输入、越界参数或隐含波动率求解不收敛时，统一返回 `null`。

示例脚本：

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

## 7. 时间组件提取 `.dt.*`：Streaming + Batch，无需 `.over()`

| 函数写法 | 方法写法 | 输入类型 | 输出类型 |
| --- | --- | --- | --- |
| `DT_YEAR(t)` | `t.dt.year()` | `Date` / `Datetime(ms\|us\|ns)` | `Int32` |
| `DT_MONTH(t)` | `t.dt.month()` | `Date` / `Datetime(ms\|us\|ns)` | `Int8`，范围 1–12 |
| `DT_DAY(t)` | `t.dt.day()` | `Date` / `Datetime(ms\|us\|ns)` | `Int8`，范围 1–31 |
| `DT_WEEKDAY(t)` | `t.dt.weekday()` | `Date` / `Datetime(ms\|us\|ns)` | `Int8`，ISO 1–7 |
| `DT_ORDINAL_DAY(t)` | `t.dt.ordinal_day()` | `Date` / `Datetime(ms\|us\|ns)` | `Int16`，范围 1–366 |
| `DT_HOUR(t)` | `t.dt.hour()` | `Time` / `Datetime(ms\|us\|ns)` | `Int8`，范围 0–23 |
| `DT_MINUTE(t)` | `t.dt.minute()` | `Time` / `Datetime(ms\|us\|ns)` | `Int8`，范围 0–59 |
| `DT_SECOND(t)` | `t.dt.second()` | `Time` / `Datetime(ms\|us\|ns)` | `Int8`，范围 0–59 |

支持 1970 年前历史日期与闰年；调用未支持的 `.dt.*` 方法会返回诊断码 `E203`。

## 8. 离线自定义窗口帧：`OfflineOnly`，仅 `BatchEngine`

```python
schema {
    symbol: String
    timestamp: Int64
    close: Float64
    volume: Float64
}

key entity = "symbol"
key time = "timestamp"

# 按行偏移：当前行前 5 行到后 5 行
export row_sum = SUM($volume).over(
    partition_by="symbol",
    order_by="timestamp",
    frame=rows(-5, 5),
)

# 按值范围：当前时间戳前 300 单位到当前行
export range_mean = MEAN($close).over(
    partition_by="symbol",
    order_by="timestamp",
    frame=range(-300, current_row),
)

# 按相等排序键分组：从分区起点到当前组
export grp_max = MAX($close).over(
    partition_by="symbol",
    order_by="timestamp",
    frame=groups(unbounded_preceding, current_row),
)
```

支持窗口内统计回填的算子为 `sum`、`mean`、`min`、`max`、`count`、`std`、`var`，结果同样回填每行且不减少行数；`median`、`quantile`、`skew`、`kurtosis`、`n_unique`、`first`、`last` 以及二元截面算子不支持自定义 `frame=`。

`rows(start, end)`、`range(start, end)`、`groups(start, end)` 的两个边界参数支持以下写法：

- `unbounded_preceding`，或在起始边界传 `None` / `null`：分区起点
- `current_row`，或整数 `0`：当前行 / 当前组
- `unbounded_following`，或在结束边界传 `None` / `null`：分区终点
- 负整数如 `-5` 表示往前偏移 N 行 / 值 / 组；正整数如 `5` 表示往后偏移 N 行 / 值 / 组
- `RANGE` 帧还支持数值表达式与 `Duration` 时长边界，例如基于 `Datetime` 排序键的时长列
