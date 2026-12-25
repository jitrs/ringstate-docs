---
title: RingState 全量算子参考 - 222 个内置算子
description: RingState DSL 全量算子参考：逐点算子、横向多列、时序滚动/EWM/LLT/DMA/Kalman/GARCH/序贯监控/平稳性与二元回归、Shift/累积、截面排序与组内统计回填及约束投影、期权定价与 Greeks/IV、时间提取及离线窗口帧。
tags:
  - dsl
  - streaming
---

本页列出 RingState DSL 支持的全部规范算子与执行模式。每个算子均只有唯一的小写 `snake_case` 函数调用形式（严格区分大小写，无别名），且保持输入与输出行数一致，按每个时间截面或每条输入记录生成新派生列；将多行合并为单行的分组汇总属于上游预处理职责。标注为 `Streaming` 的算子可运行在 `BatchEngine`、`StreamEngine` 和 `LiveEngine` 上；标注为 `OfflineOnly` 的算子仅支持 `BatchEngine`。

如需机读版全量算子与参数清单，可直接访问 [`operators.json`](/ringstate-docs/operators.json)，顶层含 `version`、`count`，当前为 `222`，以及 `operators` 数组，每项包含 `name`、`aliases`、`category`、`signature`、`summary`、`over_policy`、`streaming`、`parameters` 字段。程序内也可直接调用 Python 的 `ringstate.lsp.list_operators()` 或 TypeScript 的 `listOperators()` 获取同一目录。

## 1. 逐点算子：Streaming + Batch，无需 `.over()`

| 类别 | 规范 DSL 语法 | 语义与说明 |
| --- | --- | --- |
| 算术与幂 | `+`, `-`, `*`, `/`, `//`, `%`, `**`, `signed_power(x, p)` | 混合数值与时间类型在编译期自动提升；`**` 与标量 `/` 在批处理与流式模式下逐位一致；`**` 将输出提升为 `Float64`；`signed_power(x, p)` 计算 `sign(x) * abs(x) ** p` |
| 比较与布尔逻辑 | `==`, `!=`, `<`, `<=`, `>`, `>=`, `and`, `or`, `not` | IEEE-754 `NaN` / null 保护比较；三值 Kleene 布尔逻辑（`false and null` 为 `false`，`true or null` 为 `true`）；布尔异或使用 `a != b` |
| 整数按位运算 | `&`, `\|`, `^`, `~` | 仅适用于整数类型（传入 `Bool` 报 `E401`） |
| 条件与截断 | `if(cond, then_expr, else_expr)`, `clip(x, lower_bound, upper_bound)`, `greater(a, b)`, `less(a, b)` | 逐元素条件分支；`greater`/`less` 为空值传播的逐元素极值（区别于跳过空值的 `row_max`/`row_min`） |
| Null / NaN 判断与填充 | `is_null(x)`, `is_not_null(x)`, `is_nan(x)`, `is_not_nan(x)`, `fill_null(x, value)`, `fill_nan(x, value)` | 非浮点数值上 `is_nan` 返回 `false`；严格区分 `null` 缺失值与浮点 `NaN` |
| 有限性与成员判断 | `is_finite(x)`, `is_infinite(x)`, `is_between(x, lower_bound, upper_bound, closed="both")`, `is_in(x, [...] \| LIST)` | `closed` 支持 `"both"` / `"left"` / `"right"` / `"none"`；`is_in` 支持字面量列表与编译期 `List[T]` 外部常量 |
| 基础数学 | `abs(x)`, `sign(x)`, `sqrt(x)`, `cbrt(x)`, `log(x)`, `exp(x)` | `abs` 与 `sign` 保持输入类型不变（如 `Int64 -> Int64`）；`sqrt`、`cbrt`、`log`、`exp` 将整数和 `Decimal` 提升为 `Float64`，`Float32` 保持精度 |
| 取整与舍入 | `floor(x)`, `ceil(x)`, `trunc(x)`, `round(x, decimals=0)` | IEEE-754 偶数舍入 `round_ties_even`；整数类型原样返回 |
| 数值稳定数学 | `log1p(x)`, `expm1(x)`, `log2(x)`, `log10(x)`, `erf(x)`, `hypot(a, b)` | Batch 与 Stream 共享同一套数学实现，`Float32` 保持精度，其余提升为 `Float64` |
| 三角与双曲函数 | `sin(x)`, `cos(x)`, `tan(x)`, `asin(x)`, `acos(x)`, `atan(x)`, `atan2(y, x)`, `sinh(x)`, `cosh(x)`, `tanh(x)` | 整数和 `Decimal` 提升为 `Float64`，`Float32` 保持精度；批流逐位一致 |
| 平滑变换与 K 线形态 | `purify(x)`, `signed_log1p(x)`, `sigmoid(x)`, `logit(x)`, `softsign(x)`, `soft_threshold(x, tau)`, `wick_asym(open, high, low, close)` | `purify` 将非有限值映射为 `null`；`signed_log1p` 计算 `sign(x) * log1p(abs(x))`；`soft_threshold` 为 L1 近端软阈值/死区算子 `sign(x) * max(\|x\| - tau, 0)`；`wick_asym` 为 K 线上下影线不对称度（`high <= low` 返回 `0`） |
| 字面量与类型转换 | `1`, `1.5`, `true`, `false`, `"abc"`, `null`, `cast(x, Type, strict=true)` | 默认 `strict=true` 启用 `Checked` 溢出检查；`strict=false` 在溢出时返回 `null` |

## 2. 横向多列算子：Streaming + Batch，无需 `.over()`

| 规范 DSL 语法 | 语义与说明 |
| --- | --- |
| `coalesce(a, b, ...)` | 返回参数中第一个非 `null` 值，统一为提升后的类型 |
| `row_sum(a, b, ...)` | `null` 视作 `0` 横向求和，全 `null` 返回 `0` |
| `row_mean(a, b, ...)` | 跳过 `null` 横向求均值，全 `null` 返回 `null` |
| `row_min(a, b, ...)` | 跳过 `null` 求横向最小值 |
| `row_max(a, b, ...)` | 跳过 `null` 求横向最大值 |
| `row_any(a, b, ...)` | 三值 Kleene 横向逻辑或（`true or null` 为 `true`） |
| `row_all(a, b, ...)` | 三值 Kleene 横向逻辑与（`false and null` 为 `false`） |

## 3. 时序滚动、EWM、LLT、DMA 与二元回归：需显式 `.over("symbol")`

滚动算子支持通过 `min_samples=` 指定最小有效样本数；滚动方差与标准差默认 `ddof=1`（分母为 N - 1），设为 `0` 时分母为 N。默认 `min_samples` 见 [语法与显式 .over()](/ringstate-docs/zh-cn/dsl/syntax/)。

`ewm_mean`、`ewm_var`、`ewm_std` 接受 `span=`、`alpha=` 或 `halflife=` 三者之一，固定使用 `adjust=false, ignore_nulls=true`（递推更新并跳过空值），可选 `min_samples=`。`ewm_var` 与 `ewm_std` 还支持 `bias=`：默认 `false` 时 `min_samples` 默认 `2`，`bias=true` 时默认 `1`。`llt` 接受 `span=`、`alpha=` 或 `halflife=`（可选 `min_samples=1`）。

| 类别 | 规范 DSL 语法 | 模式与说明 |
| --- | --- | --- |
| 滚动矩、计数与积 | `rolling_sum(x, w)`, `rolling_mean(x, w)`, `rolling_std(x, w, ddof=1)`, `rolling_var(x, w, ddof=1)`, `rolling_product(x, w)`, `rolling_skew(x, w)`, `rolling_kurt(x, w)`, `rolling_count(x, w)`, `rolling_mad(x, w)` | `Streaming`；`O(1)` 增量累加器加周期重同步；`rolling_count` 返回 `UInt32` |
| 滚动极值、分位与回撤 | `rolling_min(x, w)`, `rolling_max(x, w)`, `rolling_idxmin(x, w)`, `rolling_idxmax(x, w)`, `rolling_rank(x, w)`, `rolling_quantile(x, w, q)`, `rolling_median(x, w)`, `rolling_max_drawdown(x, w)`, `rolling_max_drawdown_rate(x, w)` | `Streaming`；单调双端队列求极值，`O(W)` Quickselect 求分位数 |
| 加权、EWM、递推与 DMA | `rolling_wma(x, w)`, `rolling_decay_linear(x, w)`, `rolling_decay_exp(x, w, factor)`, `rma(x, n, m)`, `ewm_mean(x, span=\|alpha=\|halflife=)`, `ewm_var(x, ..., bias=false)`, `ewm_std(x, ..., bias=false)`, `llt(x, span=\|alpha=\|halflife=)`, `dma(x, weight)` | `Streaming`；`rma` 为 Wilder/TDX 递推加权均线（`alpha = m / n`）；EWM 固定 `adjust=false, ignore_nulls=true` 以 `O(1)` 递推更新并跳过空值；广发二阶 `llt`；`dma` 支持逐截面动态 `weight` 表达式 |
| 滚动二元统计与 OLS | `rolling_cov(x, y, w)`, `rolling_corr(x, y, w)`, `rolling_slope(x, w)`, `rolling_rsquare(x, w)`, `rolling_resid(x, w)`, `rolling_beta(y, x, w)`, `rolling_intercept(y, x, w)`, `rolling_resid_xy(y, x, w)`, `rolling_rsquare_xy(y, x, w)`, `rolling_cond_beta(y, x, cond, w)`, `rolling_multi_resid(y, x1, x2, x3, w)` | `Streaming`；同窗多输出自动融合为单一内核状态 |
| 滚动与事件复合算子 | `rolling_zscore(x, w)`, `rolling_winsorize(x, w, k=3.0)`, `rolling_min_max(x, w)`, `rolling_ir(x, w)`, `rolling_rising(x, w)`, `rolling_falling(x, w)`, `rolling_pivot_high(x, left, right)`, `rolling_pivot_low(x, left, right)`, `bars_last(cond)`, `bars_last_count(cond)`, `value_when(cond, x)`, `cross(a, b)`, `cross_under(a, b)`, `hysteresis(enter, exit)` | 编译期展开为滚动矩/极值、`cum_sum_reset`、`ffill`、`scan_mul` 与 `lag` 原语；`hysteresis` 为因果二值施密特触发器状态锁存（`enter` 置真、`exit` 复位） |
| 滚动信号、差分、非线性与阈值特征 | `rolling_abs_energy(x, w)`, `rolling_rms(x, w)`, `rolling_cv(x, w, ddof=1)`, `rolling_cid_ce(x, w, normalize=false)`, `rolling_mean_change(x, w)`, `rolling_mean_abs_change(x, w)`, `rolling_abs_sum_changes(x, w)`, `rolling_mean_second_deriv(x, w)`, `rolling_c3(x, w, lag_n=1)`, `rolling_time_reversal_asymmetry(x, w, lag_n=1)`, `rolling_range_count(x, w, lower_bound, upper_bound)`, `rolling_value_count(x, w, value)`, `rolling_ratio_above(x, w, threshold)`, `rolling_ratio_below(x, w, threshold)` | `Streaming`；编译期展开的能量/均方根/变异系数、CID-CE 复杂度、一/二阶差分、滞后非线性矩（要求 `w > 2 * lag_n`）及有限值计数（`UInt32`）/比例（`Float64`）复合算子；不支持自定义 `frame=` |
| 滚动波动率与半方差估计 | `rolling_parkinson_vol(high, low, w)`, `rolling_rogers_satchell_vol(open, high, low, close, w)`, `rolling_garman_klass_vol(open, high, low, close, w)`, `rolling_yang_zhang_vol(open, high, low, close, w)`, `rolling_downside_vol(x, w, threshold=0.0)`, `rolling_upside_vol(x, w, threshold=0.0)`, `rolling_semivar_ratio(x, w, threshold=0.0)` | `Streaming`；OHLC 区间波动率（Parkinson、Rogers-Satchell、Garman-Klass、Yang-Zhang）及下行/上行半标准差与下行半方差占比；`Float64` 输出 |
| 滚动平稳性、均值回复与路径复杂度 | `rolling_adf(x, w, lags=1)`, `rolling_hurst(x, w, method="variogram"\|"rs"\|"dfa")`, `rolling_vr(x, w, q=2)`, `rolling_ou_halflife(x, w)`, `rolling_fracdiff(x, d, w)`, `rolling_er(x, w)`, `rolling_lis_lds(x, w)` | `Streaming`；带截距 ADF 单位根检验 t 统计量（`lags` 支持 `0..=4`）、Hurst 指数（变差图 / R/S / DFA）、Lo-MacKinlay 方差比、OU 半衰期、固定宽度分数阶差分 FFD、Kaufman 效率比、最长递增/递减子序列不对称度 `LIS - LDS` |
| 滚动流动性、微观结构与稳健尾部 | `rolling_rsrs(high, low, w_ols, w_z)`, `corwin_schultz_spread(high, low)`, `rolling_payoff_odds(x, w)`, `rolling_amihud(ret, dollar_vol, w)`, `rolling_bowley_skew(x, w)`, `rolling_median_ad(x, w)`, `rolling_cvar(x, w, alpha=0.05)`, `rolling_semi_beta(y, x, w, quadrant="p"\|"n"\|"m_pos"\|"m_neg")`, `rolling_tail_beta(y, x, w, q=0.10, upper=false)`, `rolling_coskew(y, x, w)`, `rolling_levy_area(x, y, w)` | `Streaming`；右偏 RSRS、Corwin-Schultz 买卖价差、盈亏比、Amihud 非流动性、Bowley 分位偏度、中位绝对偏差 MAD、滚动下尾 CVaR、Bollerslev 四象限半 Beta、条件尾部 Beta、Kraus-Litzenberger 协偏度、离散 Lévy 签名面积 |
| 递推状态空间、GARCH 与序贯监控 | `kalman_local_trend(x, q=0.01, r=1.0, alpha=0.1)`, `kalman_coint_beta(y, x, q=1e-4, r=1.0, p0=1.0)`, `ewm_garch_vol(x, omega, alpha, beta)`, `e_process(z, mu)`, `e_cusum(z, mu)` | `Streaming`；全量 `O(1)` 递推内核：一维 Holt-Kalman 局部趋势滤波、二维 Joseph-form 协整 Beta 卡尔曼滤波、严格一步预测 GARCH(1,1) 条件波动率、对数空间高斯似然比 E-process 序贯检验与 Page/Lorden e-CUSUM 变点检测 |
| 递推趋势与止损反转 | `sar(high, low, acceleration=0.02, maximum=0.2)`, `sarext(high, low, start_value=0.0, offset_on_reverse=0.0, af_init_long=0.02, af_long=0.02, af_max_long=0.2, af_init_short=0.02, af_short=0.02, af_max_short=0.2)`, `supertrend(high, low, close, period=10, multiplier=3.0)`, `supertrend_dir(high, low, close, period=10, multiplier=3.0)` | `Streaming`（在 `.over("symbol")` 上）；`O(1)` 递推趋势反转内核：TA-Lib `TA_SAR`（`Float64`）、支持非对称多空加速因子与带符号输出（多头 `+sar` / 空头 `-sar`）的 TA-Lib `TA_SAREXT`（`Float64`）、Wilder ATR SuperTrend 追踪止损线（`Float64`）及趋势方向（`+1` 多头 / `-1` 空头，`Int8`） |

### 趋势、拐点与穿越复合算子语义说明

以下 5 个复合算子均在编译期静态展开为因果原语并参与全局 CSE，全部要求显式 `.over(...)`（通常为 `.over("symbol")`）：

- **`cross_under(a, b)`**：检测 `a` 从上方下穿 `b`，等价于 `lag(a, 1) >= lag(b, 1) and a < b`（`Bool` 输出），遵循 Kleene 三值 `and` 语义（例如当 `a < b` 为 `false` 时，即便首行 `lag(...)` 为 `null`，结果仍确定为 `false`）。
- **`rolling_rising(x, w)` / `rolling_falling(x, w)`**：检测 `x` 在最近 `w` 个步长内严格单调递增（`x > lag(x, 1)` 连续成立 `w` 次）或严格单调递减（`x < lag(x, 1)` 连续成立 `w` 次），输出 `Bool`；仅接受可排序数值、`Decimal` 或时间类型（不支持 `Bool` / `String` / `Struct`）。窗口内遇 `null` 时按三值语义返回 `null` 或 `false`，遇浮点 `NaN` 比较返回 `false`（严格区分 `NaN` 与 `null`）。
- **`rolling_pivot_high(x, left, right)` / `rolling_pivot_low(x, left, right)`**：严格时点因果（PIT）的局部极值拐点检测。在右侧确认延迟 `right` 根后于当前行触发，检查候选点 `lag(x, right)` 是否相对左侧 `left` 根严格更高/更低（`>` / `<`）且相对右侧 `right` 根不低于/不高于（`>=` / `<=`，平台极值在最右端点触发一次）。确认成立时返回候选点值，否则返回与输入同类型的 `null`；要求 `left >= 1`、`right >= 1` 且 `right + 1 <= 16,777,216`，拒绝自定义 `frame=`。

## 4. Shift、累积、扩展窗口与离线填充：需显式 `.over("symbol")`

| 类别 | 规范 DSL 语法 | 模式与说明 |
| --- | --- | --- |
| 移位、差分与收益率 | `lag(x, n=1)`, `delta(x, n=1)`, `pct_change(x, n=1)`, `log_return(x, n=1)` | `n >= 0`（收益率要求 `n >= 1`）且按实体分组时为 `Streaming`；`lag(x, n)` 中 `n < 0` 的前视移位或非实体分组为 `OfflineOnly` |
| 累积、扩展与扫描 | `cum_sum(x)`, `cum_sum_reset(x[, reset_cond])`, `cum_prod(x)`, `cum_max(x)`, `cum_min(x)`, `cum_count(x)`, `ffill(x)`, `scan_mul(x, cond)`, `expanding_mean(x)`, `expanding_var(x, ddof=1)`, `expanding_std(x, ddof=1)` | `Streaming`；扩展统计采用 `O(1)` Welford 算法；`cum_count` 返回 `UInt32`；1 参 `cum_sum_reset` 遇变号清零，2 参遇 `reset_cond` 为真清零 |
| 离线前视填充与插值 | `bfill(x)`, `interpolate(x)` | `OfflineOnly`，含前视语义，仅支持 `BatchEngine` |

## 5. 截面排序、组内统计回填与多元回归：需显式 `.over("timestamp")` 或 `.over(["timestamp", "sector"])`

| 类别 | 规范 DSL 语法 | 模式与说明 |
| --- | --- | --- |
| 截面排序 | `rank(x, method="average", descending=false, pct=false)` | `method` 支持 `average`、`min`、`max`、`dense`、`ordinal`；`pct=true` 返回 `Float64` 分位比例；含时间键的无帧无序分区为 `Streaming` |
| 组内统计回填 | `sum(x)`, `mean(x)`, `min(x)`, `max(x)`, `count(x)`, `std(x)`, `var(x)`, `median(x)`, `quantile(x, q)`, `cvar(x, alpha=0.05)`, `skew(x)`, `kurt(x)`, `n_unique(x)`, `first(x)`, `last(x)` | 将组内统计值回填到每行，不减少行数；`cvar` 为全分区下尾条件在险价值（Expected Shortfall）；`skew` 为 `n >= 3` 的总体偏度，`kurt` 为 `n >= 4` 的超额 Fisher 峰度，`n_unique` 返回 `UInt32` |
| 截面二元与多元 OLS | `cov(x, y)`, `corr(x, y)`, `spearman(x, y)`, `ols_resid(y, x1, ..., xk)`, `regression_neut(y, x)` | `ols_resid` 求解带截距的中心化多元 OLS 残差（支持 2 到 8 个自变量，`regression_neut` 为单自变量）；含空值、非有限值行以及样本不足或秩亏分区返回 `NaN`；`Streaming` |
| 截面复合与约束投影 | `zscore(x)`, `demean(x)`, `min_max(x)`, `scale(x, a=1.0)`, `winsorize(x, k=3.0)`, `mad_winsorize(x, n=3.0, k=1.4826)`, `qcut(x, q)`, `fill_mean(x)`, `fill_min(x)`, `fill_max(x)`, `n_eff(x)`, `project_box_zero_sum(x, limit)`, `project_simplex(x, lo=0.0, hi=1.0, total=1.0)` | 展开为组内统计回填、排序、逐点算子或截面欧氏投影（`n_eff` 为有效下注数 `sum(\|x\|)^2 / sum(x^2)`，`project_box_zero_sum` 投影至零和盒约束，`project_simplex` 投影至有界单纯形），均需显式 `.over(...)` |

## 6. 期权定价、Greeks 与隐含波动率：Streaming + Batch，无需 `.over()`

期权算子由内置期权定价内核按逐点方式计算，支持传入标量或列式表达式，批流逐位一致，返回值类型为 `Float64`。

完整签名如下：

```text
opt_price(is_call, spot, strike, tau, rate, div_yield, vol[, model=..., exercise=..., basis=..., steps=...])
opt_delta(is_call, spot, strike, tau, rate, div_yield, vol[, model=..., exercise=..., basis=..., steps=...])
opt_gamma(is_call, spot, strike, tau, rate, div_yield, vol[, model=..., exercise=..., basis=..., steps=...])
opt_vega(is_call, spot, strike, tau, rate, div_yield, vol[, model=..., exercise=..., basis=..., steps=...])
opt_theta(is_call, spot, strike, tau, rate, div_yield, vol[, model=..., exercise=..., basis=..., steps=...])
opt_rho(is_call, spot, strike, tau, rate, div_yield, vol[, model=..., exercise=..., basis=..., steps=...])
opt_iv(is_call, price, spot, strike, tau, rate, div_yield[, model=...])
```

位置参数要求：`is_call` 必须为 `Bool`，`true` 表示看涨、`false` 表示看跌；标的价 `spot`、行权价 `strike`、年化剩余期限 `tau`、无风险利率 `rate`、分红率或贴水率 `div_yield`、波动率 `vol` 与市场期权价 `price` 接受任意数值类型，并在编译期统一为 `Float64`。

关键字参数约束：

- `model`：支持 `"bsm"`、`"black76"`、`"baw"`、`"binomial"`、`"trinomial"`，默认为 `"bsm"`。`black76` 使用 `forward = spot * exp((rate - div_yield) * tau)` 计算远期价格。`opt_iv` 仅接受 `model` 关键字参数且仅求解 `"bsm"`、`"black76"` 与 `"baw"`；传入 `"binomial"` 或 `"trinomial"` 时运行期返回 `null`。
- `exercise`：支持 `"european"` 与 `"american"`。`bsm` 与 `black76` 仅支持欧式；`baw` 仅支持美式且默认 `"american"`；`binomial` 与 `trinomial` 同时支持欧式与美式，默认 `"european"`。
- `basis`：支持 `"spot"` 与 `"forward"`。`black76` 仅支持且默认 `"forward"`；`baw`、`binomial`、`trinomial` 仅支持且默认 `"spot"`；`bsm` 默认 `"spot"`，也支持 `"forward"`。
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

export call_px = opt_price($is_call, $spot, $strike, $ttm, $rate, $div_yield, $sigma, model="bsm")
export call_delta = opt_delta($is_call, $spot, $strike, $ttm, $rate, $div_yield, $sigma, model="bsm")
export amer_px = opt_price($is_call, $spot, $strike, $ttm, $rate, $div_yield, $sigma, model="baw", exercise="american")
export iv = opt_iv($is_call, $mkt_price, $spot, $strike, $ttm, $rate, $div_yield, model="bsm")
```

## 7. 时间组件提取 `dt_*`：Streaming + Batch，无需 `.over()`

| 规范 DSL 语法 | 输入类型 | 输出类型 |
| --- | --- | --- |
| `dt_year(t)` | `Date` / `Datetime("ms"\|"us"\|"ns")` | `Int32` |
| `dt_month(t)` | `Date` / `Datetime("ms"\|"us"\|"ns")` | `Int8`，范围 1–12 |
| `dt_day(t)` | `Date` / `Datetime("ms"\|"us"\|"ns")` | `Int8`，范围 1–31 |
| `dt_weekday(t)` | `Date` / `Datetime("ms"\|"us"\|"ns")` | `Int8`，ISO 1–7 |
| `dt_ordinal_day(t)` | `Date` / `Datetime("ms"\|"us"\|"ns")` | `Int16`，范围 1–366 |
| `dt_hour(t)` | `Time` / `Datetime("ms"\|"us"\|"ns")` | `Int8`，范围 0–23 |
| `dt_minute(t)` | `Time` / `Datetime("ms"\|"us"\|"ns")` | `Int8`，范围 0–59 |
| `dt_second(t)` | `Time` / `Datetime("ms"\|"us"\|"ns")` | `Int8`，范围 0–59 |

支持 1970 年前历史日期与闰年。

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
export win_row_sum = sum($volume).over(
    "symbol",
    order_by="timestamp",
    frame=rows(-5, 5),
)

# 按值范围：当前时间戳前 300 单位到当前行
export range_mean = mean($close).over(
    "symbol",
    order_by="timestamp",
    frame=range(-300, current_row),
)

# 按相等排序键分组：从分区起点到当前组
export grp_max = max($close).over(
    "symbol",
    order_by="timestamp",
    frame=groups(unbounded_preceding, current_row),
)
```

支持窗口内统计回填的算子为 `sum`、`mean`、`min`、`max`、`count`、`std`、`var`，结果同样回填每行且不减少行数；`median`、`quantile`、`skew`、`kurt`、`n_unique`、`first`、`last` 以及二元截面算子不支持自定义 `frame=`。

`rows(start, end)`、`range(start, end)`、`groups(start, end)` 的两个边界参数支持以下写法：

- `unbounded_preceding`，或在起始边界传 `null`：分区起点
- `current_row`，或整数 `0`：当前行 / 当前组
- `unbounded_following`，或在结束边界传 `null`：分区终点
- 负整数如 `-5` 表示往前偏移 N 行 / 值 / 组；正整数如 `5` 表示往后偏移 N 行 / 值 / 组
- `range` 帧还支持数值表达式与 `Duration` 时长边界，例如基于 `Datetime` 排序键使用 `cast(-300, Duration("ms"))`
