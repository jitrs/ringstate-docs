---
title: NASA C-MAPSS 一致性验证与性能实测
description: 基于公开工业数据集 NASA C-MAPSS FD001（20,631 行 × 14 传感器 × 25 项时域特征 = 350 输出列），复现官方 tsfresh 真值生成、Lean 4 编译计划检验、RingState Python 原生与 TypeScript / WASM 跨语言一致性校验及性能实测。
tags:
  - architecture
  - python
  - typescript
  - streaming
  - lean
---

**核心结论**：在公开工业涡扇发动机退化数据集 **NASA C-MAPSS FD001**（100 台发动机、20,631 行、14 个有效传感器、窗口 `W = 20`）上，RingState 使用同一份声明式 DSL 脚本编译出的共享 `Plan`（通过 `plan.verify_lean()` / `plan.verifyLean()` 形式化检验），在 **25 项 `tsfresh` 时域/统计/趋势特征 × 14 传感器 = 350 个输出列（7,220,850 个单元格）** 上与官方 `tsfresh`（`roll_time_series` + `extract_features`）逐行逐列通过严格数值与缺失掩码校验；Python 原生三引擎（`BatchEngine` / `StreamEngine` / `LiveEngine`）内部保持 **`0.000e+00` 逐位一致**，TypeScript / WASM 双引擎（`StreamEngine` / `LiveEngine`）内部亦保持 **`0.000e+00` 逐位一致**，Python 与 TypeScript / WASM 跨语言在 **336 / 350 输出列（6,932,016 单元格）上逐位一致**（其余 14 列 `skewness` 最大差异仅 `8.88e-16`）。

> **引用口径**：本页所有 RingState 性能数据均在 AMD Ryzen 9 9950X3D（Linux 6.12 `x86_64`）、Python 3.14.11（`ringstate-py`）与 Bun 1.4.5（`ringstate-ts` WASM）下端到端实测获得（含跨语言边界编解码开销），仅报告 RingState 各执行引擎的实测耗时与吞吐，不列示外部框架耗时对比。

## 配套文件

将以下文件下载到同一工作目录中，**`cd` 进入该目录后直接运行**（无需联网下载数据集）：

| 文件 | 说明 |
| --- | --- |
| [`fd001_input.feather`](/ringstate-docs/examples/cmapss-parity/fd001_input.feather) | NASA C-MAPSS `FD001` 输入数据（ZSTD-22 压缩 Feather v2，473 KiB，20,631 行 × 16 列，按 `(cycle, engine_id)` 排序） |
| [`generate_oracle.py`](/ringstate-docs/examples/cmapss-parity/generate_oracle.py) | 离线真值生成脚本：读取当前目录 `fd001_input.feather`，调用官方 `tsfresh` 生成 `fd001_oracle.feather` |
| [`verify_parity.py`](/ringstate-docs/examples/cmapss-parity/verify_parity.py) | Python 原生对拍与性能脚本：仅依赖 `ringstate` 与 `pyarrow`，运行 `BatchEngine` / `StreamEngine` / `LiveEngine` 并输出 SHA-256 摘要 |
| [`verify_parity.ts`](/ringstate-docs/examples/cmapss-parity/verify_parity.ts) | TypeScript / WASM 对拍与性能脚本：仅依赖 `ringstate` 与 `apache-arrow`（内置 `node:zlib` ZSTD 解压），运行 `StreamEngine` / `LiveEngine` 并输出 SHA-256 摘要 |

## 1. 复现步骤

### 第一步：用 `generate_oracle.py` 生成官方真值

在安装有 `tsfresh`、`pandas`、`pyarrow` 的独立环境中，`cd` 到上述文件所在目录直接运行：

```bash
python generate_oracle.py
```

脚本直接读取当前目录的 `fd001_input.feather`（不访问网络），调用官方 `tsfresh.utilities.dataframe_functions.roll_time_series(max_timeshift=19, min_timeshift=19)` 与 `tsfresh.extract_features(...)`，将对齐后的全量特征表以 ZSTD 最大压缩等级（level 22）写入当前目录 `fd001_oracle.feather`（20,631 行 × 380 列）。

### 第二步：用 `verify_parity.py` 与 `verify_parity.ts` 执行一致性与性能校验

生成真值后，在同一目录下分别运行 Python 原生版与 TypeScript / WASM 版（两者零 `tsfresh` 依赖）：

```bash
# Python 原生（BatchEngine + StreamEngine + LiveEngine）
python verify_parity.py

# TypeScript / WASM（StreamEngine + LiveEngine）
bun verify_parity.ts
```

两个脚本使用完全相同的声明式 DSL 编译共享 `Plan`，均在执行前调用 `plan.verify_lean()` / `plan.verifyLean()` 完成编译计划的 Lean 4 形式化检验（类型安全、DAG 无环与因果约束），随后驱动各自引擎执行全量 20,631 行对拍并输出规范化 SHA-256 摘要与端到端耗时。

## 2. 核心 RingState DSL 脚本

`verify_parity.py` 与 `verify_parity.ts` 共享同一份声明式 DSL：通过编译期 `fn` 封装高阶矩无偏换算、复杂度、线性趋势与极值位置公式，对 14 个有效传感器各展开 25 项特征（共 350 个输出列），由编译器统一做全局 CSE 与算子融合：

```text
schema {
    engine_id: String
    cycle: Int64
    s2: Float64
    s3: Float64
    s4: Float64
    s7: Float64
    s8: Float64
    s9: Float64
    s11: Float64
    s12: Float64
    s13: Float64
    s14: Float64
    s15: Float64
    s17: Float64
    s20: Float64
    s21: Float64
}

key entity = "engine_id"
key time = "cycle"

fn tsfresh_skew(x, w) = (sqrt(w * (w - 1.0)) / (w - 2.0)) * rolling_skew(x, w, min_samples=w).over("engine_id")
fn tsfresh_kurt(x, w) = ((w - 1.0) / ((w - 2.0) * (w - 3.0))) * ((w + 1.0) * rolling_kurt(x, w, min_samples=w).over("engine_id") + 6.0)
fn tsfresh_rms(x, w) = sqrt(rolling_mean(x * x, w, min_samples=w).over("engine_id"))
fn tsfresh_cid_ce(dx, w) = sqrt(rolling_sum(dx * dx, w - 1, min_samples=w - 1).over("engine_id"))
fn tsfresh_mean_second_deriv(dx, w) = (dx - lag(dx, w - 2).over("engine_id")) / (2.0 * (w - 2.0))
fn tsfresh_rvalue(slope, x, w) = sign(slope) * sqrt(rolling_rsquare(x, w, min_samples=w).over("engine_id"))
fn tsfresh_first_loc_max(x, w) = (rolling_idxmax(x, w, min_samples=w).over("engine_id") - 1.0) / w
fn tsfresh_first_loc_min(x, w) = (rolling_idxmin(x, w, min_samples=w).over("engine_id") - 1.0) / w

export engine_id = $engine_id
export cycle = $cycle

# 以传感器 s2 为例（其余 13 个传感器 s3..s21 同结构展开，共 14 × 25 = 350 个输出列）
let s2_dx = delta($s2, 1).over("engine_id")
let s2_mu = rolling_mean($s2, 20, min_samples=20).over("engine_id")
let s2_sd = rolling_std($s2, 20, min_samples=20, ddof=0).over("engine_id")
let s2_slope = rolling_slope($s2, 20, min_samples=20).over("engine_id")

export s2__mean = s2_mu
export s2__sum_values = rolling_sum($s2, 20, min_samples=20).over("engine_id")
export s2__standard_deviation = s2_sd
export s2__variance = rolling_var($s2, 20, min_samples=20, ddof=0).over("engine_id")
export s2__skewness = tsfresh_skew($s2, 20)
export s2__kurtosis = tsfresh_kurt($s2, 20)
export s2__minimum = rolling_min($s2, 20, min_samples=20).over("engine_id")
export s2__maximum = rolling_max($s2, 20, min_samples=20).over("engine_id")
export s2__absolute_maximum = rolling_max(abs($s2), 20, min_samples=20).over("engine_id")
export s2__median = rolling_median($s2, 20, min_samples=20).over("engine_id")
export s2__quantile_q25 = rolling_quantile($s2, 20, 0.25, min_samples=20).over("engine_id")
export s2__quantile_q75 = rolling_quantile($s2, 20, 0.75, min_samples=20).over("engine_id")
export s2__abs_energy = rolling_sum($s2 * $s2, 20, min_samples=20).over("engine_id")
export s2__root_mean_square = tsfresh_rms($s2, 20)
export s2__variation_coefficient = s2_sd / s2_mu
export s2__mean_change = ($s2 - lag($s2, 19).over("engine_id")) / 19.0
export s2__mean_abs_change = rolling_mean(abs(s2_dx), 19, min_samples=19).over("engine_id")
export s2__absolute_sum_of_changes = rolling_sum(abs(s2_dx), 19, min_samples=19).over("engine_id")
export s2__cid_ce = tsfresh_cid_ce(s2_dx, 20)
export s2__mean_second_derivative_central = tsfresh_mean_second_deriv(s2_dx, 20)
export s2__linear_trend_slope = s2_slope
export s2__linear_trend_intercept = s2_mu - s2_slope * 9.5
export s2__linear_trend_rvalue = tsfresh_rvalue(s2_slope, $s2, 20)
export s2__first_location_of_maximum = tsfresh_first_loc_max($s2, 20)
export s2__first_location_of_minimum = tsfresh_first_loc_min($s2, 20)
```

## 3. 一致性实验结果

### 3.1 Lean 4 编译计划检验与官方 `tsfresh` 逐行逐列对拍（350 列 / 7,220,850 单元格）

* **Lean 4 形式化检验**：Python (`plan.verify_lean()`) 与 TypeScript / WASM (`plan.verifyLean()`) 对 350 输出编译计划均返回 `passed = true`，`issues = []`。
* **数值与缺失掩码对拍**：对 14 个非恒定有效传感器（`s2, s3, s4, s7, s8, s9, s11, s12, s13, s14, s15, s17, s20, s21`）在窗口 `W = 20`（`min_samples = 20`）下计算 25 项严格 1-to-1 映射特征，所有 warmup 行（`cycle < 20`，每特征族 `19 × 100 × 14 = 26,600` 个单元格）缺失掩码 100% 对齐，全部有效单元格满足 `abs(a - b) <= atol + rtol * max(|a|, |b|)`（常规特征 `rtol=1e-7, atol=1e-8`，高阶矩 `skewness`/`kurtosis` `rtol=1e-5, atol=1e-6`）：

| `tsfresh` 特征族（× 14 传感器） | 最大绝对误差 | 最大相对误差 | Warmup 缺失对齐 | 结果 |
| --- | ---: | ---: | ---: | :---: |
| `minimum` | `0.000e+00` | `0.000e+00` | 26,600 | PASS |
| `maximum` | `0.000e+00` | `0.000e+00` | 26,600 | PASS |
| `absolute_maximum` | `0.000e+00` | `0.000e+00` | 26,600 | PASS |
| `median` | `0.000e+00` | `0.000e+00` | 26,600 | PASS |
| `quantile(q=0.25)` | `0.000e+00` | `0.000e+00` | 26,600 | PASS |
| `quantile(q=0.75)` | `0.000e+00` | `0.000e+00` | 26,600 | PASS |
| `mean_change` | `0.000e+00` | `0.000e+00` | 26,600 | PASS |
| `mean_abs_change` | `0.000e+00` | `0.000e+00` | 26,600 | PASS |
| `absolute_sum_of_changes` | `0.000e+00` | `0.000e+00` | 26,600 | PASS |
| `first_location_of_maximum` | `0.000e+00` | `0.000e+00` | 26,600 | PASS |
| `first_location_of_minimum` | `0.000e+00` | `0.000e+00` | 26,600 | PASS |
| `cid_ce(normalize=False)` | `7.105e-15` | `3.506e-16` | 26,600 | PASS |
| `mean_second_derivative_central` | `2.529e-14` | `7.978e-13` | 26,600 | PASS |
| `variation_coefficient` | `2.353e-13` | `7.225e-11` | 26,600 | PASS |
| `linear_trend(attr="slope")` | `1.175e-12` | `1.806e-09` | 26,600 | PASS |
| `root_mean_square` | `2.728e-12` | `4.357e-16` | 26,600 | PASS |
| `mean` | `3.638e-12` | `6.537e-16` | 26,600 | PASS |
| `linear_trend(attr="intercept")` | `1.114e-11` | `7.922e-15` | 26,600 | PASS |
| `linear_trend(attr="rvalue")` | `4.378e-11` | `1.789e-09` | 26,600 | PASS |
| `skewness` | `7.180e-11` | *(近零对称窗绝对误差 `7.18e-11`)* | 26,600 | PASS |
| `sum_values` | `8.731e-11` | `5.231e-16` | 26,600 | PASS |
| `kurtosis` | `1.381e-10` | `2.576e-07` | 26,600 | PASS |
| `standard_deviation` | `3.320e-10` | `7.225e-11` | 26,600 | PASS |
| `variance` | `3.260e-09` | `1.445e-10` | 26,600 | PASS |
| `abs_energy` | `7.153e-07` | `5.140e-16` | 26,600 | PASS |

### 3.2 引擎内部与 Python / TypeScript (WASM) 跨语言一致性

| 对比组 | 校验单元格数 | 一致性结果 | 最大绝对误差 |
| --- | ---: | --- | ---: |
| Python `BatchEngine` vs `StreamEngine` vs `LiveEngine` | 7,220,850 | 逐位一致（相同 SHA-256） | `0.000e+00` |
| TS / WASM `StreamEngine` vs `LiveEngine` | 7,220,850 | 逐位一致（相同 SHA-256） | `0.000e+00` |
| Python 原生 vs TS / WASM（336 / 350 输出列，24 项特征族） | 6,932,016 | 逐位一致 | `0.000e+00` |
| Python 原生 vs TS / WASM（14 列 `skewness`） | 288,834 | `glibc pow` vs `wasm32 libm pow` 尾数差（≤ 2 ULP） | `8.882e-16` |

## 4. Python 原生 vs TypeScript / WASM 性能实测

在 NASA C-MAPSS `FD001`（20,631 行 × 350 个输出列 = 7,220,850 个特征值）上，`ringstate-py`（Python 3.14.11 原生）与 `ringstate-ts`（Bun 1.4.5 + WASM）的端到端实测对比如下：

| 阶段 / 执行引擎 | 执行方式 | Python 原生 | TS / WASM | TS / Py 耗时比 |
| --- | --- | ---: | ---: | ---: |
| `compile` | 编译 350 输出 DAG + 全局 CSE | `0.007 s` | `0.015 s` | `2.14×` |
| `BatchEngine` | 全表 `eval()` 一次计算 20,631 行 | `0.170 s`（121,359 rows/s） | — *(仅原生)* | — |
| `StreamEngine` | 362 次 `step()` 逐 cycle 推进 | `0.301 s`（68,542 rows/s） | `0.544 s`（37,925 rows/s） | `1.81×` |
| `LiveEngine` | 20,631 次逐行 `put()` + 362 次 `commit()` | `1.596 s`（12,927 rows/s） | `1.433 s`（14,397 rows/s） | **`0.90×`** |

> 注：`LiveEngine` 模式下，TS / WASM 借助 Bun 运行时更低的逐行对象遍历开销与紧凑二进制直传协议，端到端耗时甚至略快于 CPython 字典逐行循环；以上全部计时均包含跨语言边界编解码、切片与结果拼接开销。
