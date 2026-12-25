---
title: RingState 三模式逐位一致性与跨平台支持
description: RingState 的三模式逐位一致性保障、编译期零前视准入、数值与时间确定性语义，以及 Python 与 TypeScript/WASM 平台差异与分发规格。
tags:
  - overview
  - python
  - typescript
  - streaming
---

RingState 使用同一份静态编译产物 `Plan` 驱动 `BatchEngine`、`StreamEngine` 与 `LiveEngine`，专注承担时序与截面数值计算，按每个时间截面或每条输入记录生成新派生列并保持输入与输出行数一致。批量、流式与截面提交通过 Apache Arrow IPC 协议向 Python 与 TypeScript/WASM 暴露列式表接口；单实体实时接口 `LiveEngine.put()` 则在三端统一返回原生单行对象（Rust `LiveRow` / Python `dict` / TS 普通对象），常规类型走紧凑二进制单行编解码。本页说明各执行模式之间的语义保障与跨平台规格。

## 1. 三模式逐位一致

离线回测与线上增量实现分别维护时，窗口边界、空值传播或浮点求和顺序的细微差异都会造成线上结果漂移。RingState 通过三项机制消除此类偏差：

1. **统一编译前端与优化器**：DSL 脚本先编译为同一静态中间表示，再经全局公共子表达式消除与阶段调度生成不可变 `Plan`。三种引擎执行的是同一份优化后计算图。
2. **默认保真的重写规则**：在默认的 `fast_math = false` 模式下，优化器仅启用严格保持 IEEE-754 浮点与 `Decimal` 舍入语义的等价重写，不启用浮点乘法结合律或分配律等会改变舍入结果的变换。
3. **共享底层算子内核**：滚动窗口、移位、截面排序与组内统计回填在批处理与增量流引擎中共用相同的数值计算内核。

34 套行业预置脚本均经过 `BatchEngine`、`StreamEngine`、独立 Python 基准实现以及 5,200 个截面的长周期漂移回归校验。

## 2. 编译期零前视、流式准入与 Lean 4 形式化验证

在线流式与实时更新场景下，任何依赖未来时间点数据的前视算子都会导致回测失真或线上无法执行。RingState 在编译期静态扫描整张计算图，并将判定结果暴露为 `plan.is_streaming` / `plan.isStreaming`（同时内置 [语言服务（LSP）](/ringstate-docs/zh-cn/dsl/lsp/) 会在编辑期给出 `E501` `Information` 提示）：

- 返回 `true` 时，所有算子仅依赖当前或过去时间点，允许构建 `StreamEngine` 与 `LiveEngine`。
- 返回 `false` 时，脚本被标记为 `OfflineOnly`，仅允许构建 `BatchEngine`。

除静态准入检查外，RingState 还内置纯 Rust 的自动化 Lean 4 形式化检验，开发与构建期覆盖**编译前、编译后与优化后**三阶段一致，形式化保障 DAG 无环性、严格类型健全性、时点严格因果性（PIT Causality）与优化器等价性；运行时可在 Python 与 TypeScript 中通过 `plan.verify_lean()` / `plan.verifyLean()` 校验已编译计划并获取 `LeanVerification { passed, issues }` 结论。

常见导致仅限离线批处理的算子包括：

- 负偏移移位：`lag(x, n)` 中 `n < 0`，用于读取未来第 `|n|` 期数据。
- 后向填充与插值：`bfill`、`interpolate`。
- 上界超过当前行的自定义窗口帧：双向 `range` 帧，或上界位于当前行之后的 `rows` / `groups` 帧。

`StreamEngine.build(plan)` 与 `LiveEngine.build(plan)` 的准入校验与编译期判定严格一致。将包含前视依赖的 `Plan` 传入流式或实时引擎时，构建阶段会立即抛出 `RingStateError`，不会在运行中途失败。关于 `LiveEngine` 的单实体实时预览与按批提交行为，请参阅 [应用场景与选型](/ringstate-docs/zh-cn/introduction/overview/)、[Python API 参考](/ringstate-docs/zh-cn/api/python/) 与 [TypeScript / WASM API 参考](/ringstate-docs/zh-cn/api/typescript/)。

## 3. IEEE-754、`Decimal` 与时间算术确定性

为保证跨引擎与跨平台结果一致，RingState 在类型提升和边界算术上执行固定规则：

- 混合数值与时间类型在编译期通过显式 `Cast` 节点完成提升，运行期内核只处理同质类型列。
- 浮点比较严格遵循 IEEE-754 的 `null` / `NaN` 语义，一元负号 `-x` 保留 `-0.0`，避免不同后端对 `NaN` 排序或空值传播产生分歧。
- 精度范围在 `1 <= p <= 38` 的 `Decimal(p, s)` 采用定点精确算术，不经由 `f64` 近似转换。
- `Date ± Duration` 统一采用 `i128` 向负无穷方向取整的除法。例如对 `2026-01-02` 加上 `-1 ms` 时，`-1 ms / 86,400,000 ms` 向下取整为 `-1 day`，结果落在 `2026-01-01`，而非向零截断停留在当天；`Date - Date` 统一返回 `Duration(ms)`。

## 4. Python 与 TypeScript / WASM 差异速查

同一份 DSL 脚本在 Python 与 TypeScript/WASM 上对代数、滚动、回归与截面算子产出逐位一致的数值结果；期权定价因涉及平台数学库的超越函数 `exp` 与 `ln`，在 `x86_64` 与 `wasm32` 间可能存在不大于 `1.4e-14` 的末位舍入差异。宿主语言绑定差异如下：

| 对比项 | Python `ringstate-py` | TypeScript / WASM `ringstate-ts` |
| --- | --- | --- |
| 支持引擎 | `BatchEngine`、`StreamEngine`、`LiveEngine` | `StreamEngine`、`LiveEngine` |
| 命名风格 | `snake_case`，如 `is_streaming`、`commit_at`、`entity_col` | `camelCase`，如 `isStreaming`、`commitAt`、`entityCol` |
| 语言服务 API | `ringstate.lsp.analyze`、`complete`、`hover`、`signature_help`、`list_operators` | `analyzeScript`、`complete`、`hover`、`signatureHelp`、`listOperators` |
| 形式化验证 | `plan.verify_lean()` → `LeanVerification(passed, issues)` | `plan.verifyLean()` → `LeanVerification { passed, issues }` |
| 64 位整数 `Int64` / `UInt64` | Python `int` | `bigint` 或安全整数 `number` |
| `Timestamp` 时间戳 | PyArrow 时间戳标量或整数 | `Date`、安全整数 epoch-ms `number` 或 `bigint`；`Date` 与 `number` 按 Schema 时间单位换算为 `ms`/`us`/`ns`，`bigint` 与 `BigInt64Array` 按列物理单位直写 |
| `LiveEngine.put()` 返回值 | `dict[str, Any]`（`Date`→`date`，`Time`→`time`，`Datetime/Duration(ms\|us)`→`datetime`/`timedelta`，`Datetime/Duration(ns)`→`int`） | `Record<string, unknown>`（`Date`→纪元天数 `number`，`Int64`/`UInt64`/`Time`/`Datetime`/`Duration`→`bigint`，空值→`null`） |
| 内存生命周期 | 随 Python GC 自动回收 | 需显式调用 `plan.free()` 与 `engine.free()` 释放 WASM 线性内存 |
| 异常类型 | 内核与列缺失或类型不匹配错误抛出 `RingStateError`，输入容器错误抛出 `ValueError` 或 `TypeError` | 内核与列缺失或类型不匹配错误抛出 `RingStateError`，输入容器错误抛出 `Error` 或 `TypeError` |
| 预编译分发与平台 | 预编译 wheel 提供 Linux `x86_64` 与 Windows `x86_64`，支持 Python 3.11–3.14 | 跨平台 WebAssembly 模块，支持现代浏览器、Node.js 与 Bun |

## 5. 运行依赖

- **Python `ringstate-py`**：要求 Python `>= 3.11`，唯一运行时依赖为 `pyarrow>=21.0`，不引入 NumPy、pandas 或 Pydantic。除 PyArrow 表与批外，内置按接口特征自动识别的输入适配器，可直接接收 Polars、Pandas、NumPy 结构化数组与常见行对象。接口详情见 [Python API 参考](/ringstate-docs/zh-cn/api/python/)。
- **TypeScript / WASM `ringstate-ts`**：自动拉取所需的运行时依赖与 `apache-arrow@^21.0.0`，可在现代浏览器、Node.js 与 Bun 中直接加载。浏览器与边缘侧场景以增量流计算和单实体实时更新为主，WebAssembly 端专注提供 `StreamEngine` 与 `LiveEngine`。接口详情见 [TypeScript / WASM API 参考](/ringstate-docs/zh-cn/api/typescript/)。

| 产物 | 目标平台与运行环境 | 支持引擎 |
| --- | --- | --- |
| 原生动态库 `.so` | Linux `x86_64`，内嵌于 `ringstate-py` | `Batch` / `Stream` / `Live` |
| 原生动态库 `.dll` | Windows `x86_64`，内嵌于 `ringstate-py` | `Batch` / `Stream` / `Live` |
| Python Wheel `.whl` | Linux / Windows `x86_64`，Python 3.11–3.14 | `Batch` / `Stream` / `Live` |
| WebAssembly `.wasm` | 浏览器、Node.js 与 Bun，`ringstate-ts` | `Stream` / `Live` |

## 6. 单线程执行与并发模型

RingState 内核专注单线程执行，不在内部创建全局线程池，避免线程争用。

需要利用多核或水平扩展时，Python 服务端可按请求、业务分片或实体组并行调度多个独立引擎实例；浏览器、Node.js 与 Bun 环境则可将独立 WASM 引擎实例隔离运行于多个 Web Worker 或 Worker Threads 中。
