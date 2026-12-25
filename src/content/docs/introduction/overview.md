---
title: RingState Use Cases & Mode Selection (Batch / Stream / Live)
description: Learn where RingState fits, how to choose among BatchEngine, StreamEngine, and LiveEngine, and where the boundary sits with upstream data systems.
tags:
  - overview
  - streaming
---

**RingState is a single-threaded, unified batch, streaming, and live compute engine for time-series and cross-sectional workloads.** Write expressions once in a declarative DSL, compile them into an immutable `Plan`, and execute that same plan with `BatchEngine`, `StreamEngine`, or `LiveEngine` with consistent results across modes and languages.

Time-series and cross-sectional systems often split offline research and online serving into two codebases (batch scripts plus hand-written stateful services), which increases engineering effort and introduces drift from subtle differences in window boundaries, null handling, or floating-point summation order. RingState eliminates that split through one compiled artifact, a built-in pure-Rust [Language Server (LSP)](/ringstate-docs/dsl/lsp/), compile-time `OfflineOnly` streaming admission checks, and automated Lean 4 formal verification (covering pre-compile, post-compile, and post-optimization consistency during development, while `plan.verify_lean()` / `plan.verifyLean()` verifies the compiled plan at runtime).

## Common Use Cases

- **Shared logic from research to serving**: Reuse the same DSL script and compiled plan across historical backtests and online feature services. This removes manual translation bugs and blocks lookahead dependencies at compile time.
- **Real-time risk, anomaly detection, and monitoring**: Support payment fraud scoring, multi-window SRE SLO burn-rate alerts, industrial equipment degradation tracking, and clinical early warning by combining long per-entity rolling windows with full cross-sectional ranks.
- **Interactive browser and edge analytics**: Run the WebAssembly core through `ringstate-ts` in browsers, Node.js, or Bun to compute incremental calculations and live single-entity revisions locally without round-tripping raw data to a server.
- **High-frequency entity revisions with batched commits**: When an entity reports multiple updates before a period closes, show immediate time-series previews per update while settling the full cross-section at period end with null padding for silent entities.
- **Multi-timeframe, threshold-bar, sector-index, and event-driven views**: Declare unidirectional derived views (`resample` with zero-calendar sessions, `volume_bar`/`dollar_bar`/`tick_bar`, `group_view`, and `event_view`) inside the same script, chain `View -> View` outputs, and align them back to base rows with strict PIT causality and `Batch == Stream == Live` parity.

## Execution Modes Compared

| Dimension | `BatchEngine` (Full Batch) | `StreamEngine` (Incremental Stream) | `LiveEngine` (Live Single-Entity) |
| --- | --- | --- | --- |
| Best fit | Historical backtests, offline feature recomputation, research with lookahead operators | Timestamp-aligned cross-sectional streams, online feature and monitoring services | Repeated intra-period entity overwrites, out-of-order entity arrivals within a period, live dashboards and previews |
| Input granularity | Complete historical table of entities × timestamps | `step()` with one or more complete timestamp slices | `put()` with a single entity row, `commit()` / `commit_at()` to finalize the slice, plus `step()` for historical warmup |
| Performance profile | Global common subexpression elimination and stage fusion; single-thread throughput reaches millions of rows/sec | Memory scales only with active entities and maximum window width; most core rolling statistics support `O(1)` incremental updates per entity per operator (rolling quantiles and cross-sectional ranks depend on window or slice size), reaching tens of microseconds per slice | Recomputes only changed entities on partial updates—**13–46×** faster than full-slice streaming |
| Lookahead operators | Supports `lag(x, -n)`, `bfill`, `interpolate`, and two-sided window frames | Marked `OfflineOnly` at compile time (LSP reports `E501`), rejected at build time | Marked `OfflineOnly` at compile time (LSP reports `E501`), with the same admission rules as `StreamEngine` |
| Runtime | Native Python only | Native Python, browser, Node.js, and Bun (WASM) | Native Python, browser, Node.js, and Bun (WASM) |

## Choosing a Mode

Walk through these three questions based on your input shape and operator dependencies:

1. **Do you need lookahead operators, or a one-shot pass over static historical data?**
   Use `BatchEngine`. It is available in native Python and supports full historical tables along with operators that inspect future rows.
2. **Do timestamps arrive in strictly increasing order, with a complete cross-section on each call?**
   Use `StreamEngine`. Each `step()` call advances one or more complete timestamps using fixed-capacity ring buffers, matching across Python and TypeScript/WASM.
3. **Do entities arrive separately or overwrite earlier values within the same timestamp?**
   Use `LiveEngine`. During cold start, call `step()` to fast-forward historical slices for warmup. In live mode, repeated `put()` calls for the same entity overwrite the current snapshot and return a native single-row time-series preview object (Rust `LiveRow`, Python `dict`, or plain JS object) without advancing window counts (cross-sectional columns return `None` / `null`). When the period closes, call `commit()` or `commit_at(ts)` to finalize the full cross-section and pad silent entities with nulls. Calling `step()` while uncommitted `put()` data is pending fails immediately without mutating state.

## Scope & Upstream Boundaries

RingState is a single-threaded numerical compute engine for fixed-schema time-series and cross-sectional workloads. Every operation preserves the row count, appending new derived columns per timestamp slice or input row. It does not replace distributed schedulers, message brokers, or general-purpose data frameworks; it handles rolling windows, regressions, and cross-sectional operators so research and serving can share one script with Rust speed and memory safety.

- **Single-threaded concurrency model**: The core focuses on single-thread throughput and low memory overhead with no internal global thread pool. To scale across cores or machines, schedule independent engine instances per request, shard, or entity group in the host service to avoid lock contention and tail-latency spikes.
- **Give to RingState**: Row-preserving grouped and pointwise math, plus unidirectional derived views (`resample`, threshold bars, `group_view`, `event_view`) that align back to base rows. Specify partition keys with `.over(...)` for rolling statistics, exponential smoothing, online regressions, composite expressions, intra-group ranking, group-stat broadcasts, and option pricing.
- **Keep upstream**: Row-changing operations such as reducing group-by aggregations, multi-table joins, row filters, text cleaning, I/O, external state persistence, and multi-core scheduling. Prepare joined, filtered, schema-aligned tables upstream, then pass them directly to RingState.

## Next Steps

- Read [Consistency & Platform Support](/ringstate-docs/introduction/consistency-and-languages/) for parity guarantees and Python vs. TypeScript/WASM differences.
- Walk through the [Quick Start](/ringstate-docs/examples/quickstart/) to run a complete example covering all three execution modes.
- Browse [Industry Presets](/ringstate-docs/examples/presets/) for 34 standard DSL scripts across 9 domains.
