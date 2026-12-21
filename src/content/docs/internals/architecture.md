---
title: RingState Compilation Architecture & Execution Engine Internals
description: Overview of RingState's static compilation pipeline, global common subexpression elimination, stage and multi-output fusion, streaming ring state, live single-entity snapshots, and single-threaded execution model.
tags:
  - architecture
  - streaming
  - lean
---

**RingState moves every statically known optimization and memory decision to compile time.** A DSL script passes through frontend parsing and type checking, equivalence-graph global common subexpression elimination (CSE), and static stage scheduling to emit an immutable `Plan` reused directly by single-threaded `BatchEngine`, `StreamEngine`, and `LiveEngine` executors—avoiding dynamic runtime dispatch and offline/online drift.

## Compilation & Execution Pipeline

```text
DSL script (inline schema and keys)
        │
        ▼  [1. Frontend Parsing & Type Checking]
   Parse ─▶ Static expansion (let/const/fn/for) ─▶ Compile-time promotion & diagnostics
        │
        ▼  [2. Global Common Subexpression Elimination]
   Equivalence rewrites ─▶ Multi-root shared static DAG extraction
        │
        ▼  [3. Static Stage Scheduling & Lean 4 Formal Verification]
   Same-key stage merging ─▶ Multi-output rolling fusion ─▶ Liveness & slot planning
        │       (Automated Lean 4 verification across pre-compile / post-compile / post-opt)
        │
        ▼  Immutable Execution Plan (Plan)
   ┌────┴──────────────────────┬──────────────────────────┐
   ▼                           ▼                          ▼
BatchEngine                StreamEngine               LiveEngine
Vectorized batch +         Fixed-capacity rings +     Reusable entity snapshot +
shared columnar kernels    static slot reuse          preview / batched commit
```

## 1. Static Immutable Plans

The computation graph never mutates at runtime. Any logic change recompiles into a new immutable `Plan` that can be reused directly across `BatchEngine`, `StreamEngine`, and `LiveEngine`. In a single pass, the frontend parses inline `schema` and key declarations, expands `let`/`const`/`fn`/`for` statically, inserts explicit promotions for mixed types, and prunes inputs down to the minimal referenced column set. It also runs streaming admission checks and emits structured diagnostics: undeclared columns, invalid types, and syntax errors fail compilation immediately; scripts with lookahead or offline window dependencies are marked `OfflineOnly` (LSP emits an `E501` `Information` notice), runnable on `BatchEngine` but rejected at build time by `StreamEngine` and `LiveEngine`—eliminating dynamic runtime dispatch and offline/online drift.

## 2. Equivalence-Graph Global CSE

The optimizer applies phased equivalence-graph rewrites across the full multi-output graph. It merges repeated subexpressions, rolling windows, and algebraically equivalent forms across the entire script, extracting a single multi-root shared DAG. By default, rewrite rules preserve IEEE-754 floating-point semantics, the sign of `-0.0`, and `Decimal` rounding boundaries instead of trading precision for simplification. Floating-point multiplication associativity and distributivity rules run only when `fast_math` is explicitly enabled.

## 3. Stage Merging & Multi-Output Fusion

On the globally deduplicated DAG, the compiler schedules topological stages, merges adjacent operators sharing the same `.over(...)` partition keys to cut redundant grouping and index builds, and splits pure pointwise ops from partitioned window waves. Related rolling statistics, extrema, quantiles, and online regressions sharing an input column and window length fuse into a single multi-output state machine that produces every output in one window pass. Dead intermediate columns drop right after their last consumer to limit peak memory.

## 4. Fixed-Capacity Rings, Static Slot Reuse & Entity Snapshots

`StreamEngine` pre-allocates fixed-capacity ring buffers sized to each operator's compile-time window width. Memory depends only on window width and active entities—never on total runtime. Most core rolling statistics support `O(1)` incremental updates per entity per operator; operators such as rolling quantiles and cross-sectional ranks depend on window width or cross-section size. Static liveness analysis assigns colors to intermediate nodes so non-overlapping values share a fixed pool of reusable slots. Execution overwrites slots in place instead of allocating and freeing temporary buffers on the hot path, materializing Arrow outputs only for requested result columns. `LiveEngine` layers a reusable single-entity snapshot buffer and a zero-`StreamBatch` single-row output path on top to provide live previews, idempotent intra-slice revisions, and atomic batched commits: all three SDKs expose one `put()` method returning a native single-row object (Rust accepts both `&StreamBatch` and `&LiveRow` and returns `LiveRow`; Python returns `dict`; TypeScript returns a plain JS object, with common types crossing FFI via a compact binary row wire codec that skips 1-row Arrow table construction).

## 5. End-to-End Automated Lean 4 Formal Verification

RingState embeds a pure-Rust Lean 4 formal verification kernel (isomorphic across native and WebAssembly with no external Lean toolchain required) that runs automated formal checks across three key stages—**pre-compile, post-compile, and post-optimization**:

- **DAG acyclicity & topological completeness**: Guarantees the static computation graph is strictly acyclic, all node references are valid, and output bindings are complete.
- **Strict static type soundness**: Verifies that all operator inputs, implicit/explicit `Cast` promotions, and output column types remain strictly consistent before and after compilation.
- **Point-in-time (PIT) causality**: Formally proves that streaming plans never depend on future timestamps, eliminating lookahead leakage.
- **Optimizer equivalence**: Verifies rewrite equivalence across global CSE and equivalence-graph rewrites so simplifications never break semantic boundaries.

In application code, Python and TypeScript SDKs trigger verification directly via `plan.verify_lean()` and `plan.verifyLean()`, returning a concise `LeanVerification { passed, issues }` summary suited for CI gates, production rollout checks, or AI agent loops.

## 6. Shared Kernels & Single-Threaded Execution

`BatchEngine` runs pure pointwise expressions on batched SIMD vectors while sharing the same columnar kernels with `StreamEngine` for rolling windows, shifts, cross-sectional ranks, group-stat broadcasts, and deterministic transcendentals. That keeps batch, streaming, and live modes bit-exact. All three engines execute single-threaded with no internal global thread pool; host services scale across cores by scheduling independent engine instances concurrently.
