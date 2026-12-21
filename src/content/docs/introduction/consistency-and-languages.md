---
title: RingState Bit-Exact Consistency & Platform Support
description: Bit-exact parity guarantees across BatchEngine, StreamEngine, and LiveEngine, compile-time zero-lookahead admission, deterministic numeric and temporal semantics, and Python vs. TypeScript/WASM packaging.
tags:
  - overview
  - python
  - typescript
  - streaming
---

RingState drives `BatchEngine`, `StreamEngine`, and `LiveEngine` from the same statically compiled `Plan`. It handles time-series and cross-sectional numerical compute, appending new derived columns per timestamp slice or input row while preserving the row count. Batch, streaming, and commit APIs expose columnar tables over Apache Arrow IPC, while single-entity `LiveEngine.put()` uniformly returns a native single-row object across Rust (`LiveRow`), Python (`dict`), and TypeScript (plain JS object) via a compact binary row wire codec for common types. This page covers semantic guarantees across modes and differences between host platforms.

## 1. Bit-Exact Parity Across All Three Modes

Maintaining separate offline and online implementations invites drift from small differences in window bounds, null propagation, or floating-point summation order. RingState prevents that drift with three rules:

1. **Single compiler frontend and optimizer**: Every DSL script compiles into the same static intermediate representation, undergoes global common subexpression elimination and stage scheduling, and produces an immutable `Plan`. All three engines execute the same optimized graph.
2. **Precision-preserving rewrites by default**: Under the default `fast_math = false` setting, the optimizer enables only algebraic rewrites that preserve IEEE-754 floating-point and `Decimal` rounding semantics. Associativity and distributivity rules that could alter float rounding stay disabled.
3. **Shared operator kernels**: Rolling windows, shifts, cross-sectional ranks, and group-stat broadcasts share the same numerical kernels across batch and incremental engines.

All 33 industry presets pass parity checks across `BatchEngine`, `StreamEngine`, an independent Python reference implementation, and a 5,200-tick long-horizon drift test.

## 2. Compile-Time Zero-Lookahead, Streaming Admission & Lean 4 Formal Verification

In streaming and live workloads, any operator that reads future timestamps breaks live execution or invalidates backtests. RingState scans the full computation graph at compile time and exposes the verdict as `plan.is_streaming` / `plan.isStreaming` (meanwhile, the built-in [Language Server (LSP)](/ringstate-docs/dsl/lsp/) emits an `E501` `Information` notice while editing):

- `true`: Every operator depends only on current or past timestamps. The plan can build `StreamEngine` and `LiveEngine`.
- `false`: The script is marked `OfflineOnly` and can build only `BatchEngine`.

In addition to static admission checks, RingState includes pure-Rust automated Lean 4 formal verification covering **pre-compile, post-compile, and post-optimization** consistency during development—formally guaranteeing DAG acyclicity, strict type soundness, point-in-time (PIT) causality, and optimizer equivalence—while `plan.verify_lean()` (Python) or `plan.verifyLean()` (TypeScript) verifies the compiled plan at runtime and returns `LeanVerification { passed, issues }`.

Operators that restrict a plan to offline batch execution include:

- Negative shifts: `lag(x, n)` with `n < 0`, which read `|n|` periods into the future.
- Backward fill and interpolation: `bfill`, `interpolate`.
- Custom window frames extending past the current row: two-sided `range` frames, or `rows` / `groups` frames whose upper bound lies after the current row.

Admission checks in `StreamEngine.build(plan)` and `LiveEngine.build(plan)` match the compile-time verdict 1-to-1. Passing a plan with lookahead dependencies throws `RingStateError` immediately at build time rather than failing mid-stream. For single-entity live preview and batched commit semantics in `LiveEngine`, see [Use Cases & Mode Selection](/ringstate-docs/introduction/overview/), [Python API Reference](/ringstate-docs/api/python/), and [TypeScript / WASM API Reference](/ringstate-docs/api/typescript/).

## 3. Deterministic IEEE-754, `Decimal`, and Temporal Math

To keep outputs identical across engines and platforms, RingState enforces fixed type-promotion and edge-case rules:

- Mixed numeric and temporal types promote at compile time via explicit `Cast` nodes; runtime kernels operate on homogeneous columns.
- Floating-point comparisons follow IEEE-754 `null` / `NaN` semantics, and unary negation `-x` preserves `-0.0`, preventing backend disagreements on `NaN` ordering or null propagation.
- `Decimal(p, s)` with precision `1 <= p <= 38` uses fixed-point exact arithmetic without converting through `f64`.
- `Date ± Duration` uses `i128` Euclidean floor division (rounding toward negative infinity). For example, adding `-1 ms` to `2026-01-02` divides `-1 ms / 86,400,000 ms`, floors to `-1 day`, and yields `2026-01-01` instead of truncating toward zero to the same day. `Date - Date` always returns `Duration(ms)`.

## 4. Python vs. TypeScript / WASM Differences

The same DSL script produces bit-exact results on Python and TypeScript/WASM for algebraic, rolling, regression, and cross-sectional operators. Option pricing calls platform math transcendentals (`exp` and `ln`), so final-bit rounding can differ by at most `1.4e-14` between `x86_64` and `wasm32`. Host binding differences are summarized below:

| Aspect | Python `ringstate-py` | TypeScript / WASM `ringstate-ts` |
| --- | --- | --- |
| Engines | `BatchEngine`, `StreamEngine`, `LiveEngine` | `StreamEngine`, `LiveEngine` |
| Naming | `snake_case`, e.g., `is_streaming`, `commit_at`, `entity_col` | `camelCase`, e.g., `isStreaming`, `commitAt`, `entityCol` |
| Language service API | `ringstate.lsp.analyze`, `complete`, `hover`, `signature_help`, `list_operators` | `analyzeScript`, `complete`, `hover`, `signatureHelp`, `listOperators` |
| Formal verification | `plan.verify_lean()` → `LeanVerification(passed, issues)` | `plan.verifyLean()` → `LeanVerification { passed, issues }` |
| 64-bit integers (`Int64` / `UInt64`) | Python `int` | `bigint` or safe integer `number` |
| `Timestamp` | PyArrow timestamp scalar or integer | `Date`, safe integer epoch-ms `number`, or `bigint`; `Date` and `number` scale to the schema unit (`ms`/`us`/`ns`), while `bigint` and `BigInt64Array` write raw column units |
| `LiveEngine.put()` return value | `dict[str, Any]` (`Date`→`date`, `Time`→`time`, `Datetime/Duration(ms\|us)`→`datetime`/`timedelta`, `Datetime/Duration(ns)`→`int`) | `Record<string, unknown>` (`Date`→epoch days `number`, `Int64`/`UInt64`/`Time`/`Datetime`/`Duration`→`bigint`, null→`null`) |
| Memory lifecycle | Freed automatically by Python GC | Call `plan.free()` and `engine.free()` explicitly to release WASM linear memory |
| Error types | Kernel, missing-column, and dtype errors raise `RingStateError`; input container errors raise `ValueError` or `TypeError` | Kernel, missing-column, and dtype errors throw `RingStateError`; input container errors throw `Error` or `TypeError` |
| Distribution & platforms | Prebuilt wheels for Linux `x86_64` and Windows `x86_64`, Python 3.11–3.14 | Cross-platform WebAssembly module for modern browsers, Node.js, and Bun |

## 5. Runtime Dependencies

- **Python `ringstate-py`**: Requires Python `>= 3.11` with `pyarrow>=21.0` as its sole runtime dependency—no NumPy, pandas, or Pydantic. Alongside PyArrow tables and record batches, protocol-based input adapters accept Polars, Pandas, NumPy structured arrays, and plain row objects. See [Python API Reference](/ringstate-docs/api/python/).
- **TypeScript / WASM `ringstate-ts`**: Pulls in its runtime dependencies plus `apache-arrow@^21.0.0` for direct use in modern browsers, Node.js, and Bun. Browser and edge workloads focus on incremental streaming and live single-entity updates, so the WebAssembly build ships `StreamEngine` and `LiveEngine`. See [TypeScript / WASM API Reference](/ringstate-docs/api/typescript/).

| Artifact | Target Platform & Runtime | Engines |
| --- | --- | --- |
| Native library `.so` | Linux `x86_64`, bundled in `ringstate-py` | `Batch` / `Stream` / `Live` |
| Native library `.dll` | Windows `x86_64`, bundled in `ringstate-py` | `Batch` / `Stream` / `Live` |
| Python wheel `.whl` | Linux / Windows `x86_64`, Python 3.11–3.14 | `Batch` / `Stream` / `Live` |
| WebAssembly `.wasm` | Browsers, Node.js, and Bun (`ringstate-ts`) | `Stream` / `Live` |

## 6. Single-Threaded Execution & Concurrency

The RingState core runs single-threaded and never spawns an internal global thread pool, avoiding thread contention.

To scale across CPU cores or nodes, run independent engine instances in parallel per request, shard, or entity group on Python servers. In browsers, Node.js, and Bun, isolate independent WASM engine instances inside Web Workers or Worker Threads.
