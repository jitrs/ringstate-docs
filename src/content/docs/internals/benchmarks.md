---
title: "RingState Single-Threaded Benchmarks: CSE, Streaming & WASM"
description: Single-threaded internal benchmarks for RingState covering global CSE ablation, BatchEngine and StreamEngine presets, LiveEngine single-entity speedups, option pricing kernels, and Python native vs. TypeScript/WASM parity and timing.
tags:
  - architecture
  - python
  - typescript
---

**Key takeaway:** On an AMD Ryzen 9 9950X3D (Linux 6.12 `x86_64`) running single-threaded in-memory compute, enabling global CSE cuts intermediate node count by **52.5%** (59 → 28) and improves throughput by **1.56×–1.80×** on the overlapping benchmark script; multi-output presets such as `observability/apm_red_use.txt` run at **43–112 µs** per cross-section on `StreamEngine` (`128 × 128`).

> **Benchmark scope:** All figures come from one complete single-threaded internal run on the same host (1 warmup plus median of 3–5 timed runs, excluding serialization, transport, and slicing, with no internal global thread pool), without comparing against external frameworks.

## Environment & Methodology

| Item | Configuration |
| --- | --- |
| CPU / OS | AMD Ryzen 9 9950X3D (16 cores, 32 threads) / Linux 6.12 `x86_64` |
| Threading | Single-threaded; no internal global thread pool |
| Timing | In-memory compute path, 1 warmup plus median of 3–5 timed runs, excluding serialization, transport, and slicing |

Because RingState never spawns an internal global thread pool and scales across cores via parallel engine instances, all results below use single-threaded execution.

## 1. Global CSE Ablation

On a script with 24 overlapping expressions, enabling global CSE drops intermediate node count from 59 to 28 (-52.5%) and rolling operators from 21 to 10 (-52.4%):

| Dataset Size | Engine | Global CSE | Compile (ms) | Median Exec (ms) | Throughput (rows/s) | Speedup |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| `128 × 256` | `BatchEngine` | On | 6.54 | 3.37 | 9,733,511 | **1.56×** |
| `128 × 256` | `BatchEngine` | Off | 1.23 | 5.25 | 6,243,463 | 1.00× |
| `256 × 256` | `BatchEngine` | On | 6.48 | 6.85 | 9,566,365 | **1.66×** |
| `256 × 256` | `BatchEngine` | Off | 1.10 | 11.36 | 5,771,050 | 1.00× |
| `128 × 256` | `StreamEngine` | On | 6.70 | 3.85 | 8,502,889 | **1.79×** |
| `128 × 256` | `StreamEngine` | Off | 1.16 | 6.90 | 4,748,308 | 1.00× |
| `256 × 256` | `StreamEngine` | On | 6.59 | 7.12 | 9,205,809 | **1.80×** |
| `256 × 256` | `StreamEngine` | Off | 1.14 | 12.84 | 5,103,445 | 1.00× |

## 2. `BatchEngine` vs. `StreamEngine` Across Presets

On a `128 × 128` panel (128 timestamps × 128 entities, 16,384 rows), representative industry presets perform as follows:

| Preset | Output Cols | `BatchEngine` (ms) | `BatchEngine` (rows/s) | `StreamEngine` (ms) | Per-Slice (µs) |
| --- | ---: | ---: | ---: | ---: | ---: |
| `finance/lob_hft.txt` | 24 | 3.88 | 4,218,974 | 4.16 | 32.5 |
| `finance/fi2010_lob.txt` | 60 | 4.87 | 3,366,784 | 6.18 | 48.2 |
| `observability/apm_red_use.txt` | 21 | 5.95 | 2,753,137 | 5.50 | 43.0 |
| `iot/tsfresh_efficient.txt` | 24 | 7.31 | 2,241,568 | 7.30 | 57.0 |
| `finance/alpha360.txt` | 360 | 21.60 | 758,537 | 14.34 | 112.0 |
| `finance/alpha158.txt` | 158 | 36.55 | 448,203 | 33.70 | 263.3 |
| `finance/alpha101.txt` | 101 | 84.45 | 194,009 | 83.40 | 651.5 |
| `finance/alpha191.txt` | 191 | 88.06 | 186,053 | 94.62 | 739.2 |
| `finance/optchain.txt` | 69 | 400.38 | 40,921 | 397.57 | 3,106.0 |

Across all 33 industry presets, slice-by-slice `StreamEngine` throughput stays in the same order of magnitude as full `BatchEngine` execution while matching batch output bit-for-bit.

## 3. `LiveEngine` Single-Entity Update vs. Full-Slice Stream

When one entity updates within a timestamp, `LiveEngine.put()` recomputes only that entity's preview state, whereas `StreamEngine.step()` advances the full cross-section. Results below use `128 × 128` (128 timestamps × 128 entities), except `optchain.txt` at `128 × 64` (128 timestamps × 64 entities):

| Preset | Size | Output Cols | `StreamEngine` (µs/slice) | `LiveEngine.put` (µs/call) | `LiveEngine` (calls/s) | Speedup |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `finance/rsrs.txt` | `128 × 128` | 5 | 8.2 | 0.7 | 1,508,708 | **12.44×** |
| `finance/lob_hft.txt` | `128 × 128` | 24 | 34.0 | 4.6 | 215,772 | **7.34×** |
| `finance/fi2010_lob.txt` | `128 × 128` | 60 | 56.5 | 9.3 | 107,126 | **6.06×** |
| `finance/alpha360.txt` | `128 × 128` | 360 | 115.7 | 35.1 | 28,525 | **3.30×** |
| `finance/alpha158.txt` | `128 × 128` | 158 | 268.5 | 20.1 | 49,788 | **13.37×** |
| `finance/alpha101.txt` | `128 × 128` | 101 | 652.7 | 24.3 | 41,137 | **26.85×** |
| `finance/alpha191.txt` | `128 × 128` | 191 | 722.6 | 47.5 | 21,074 | **15.23×** |
| `iot/tsfresh_efficient.txt` | `128 × 128` | 24 | 57.4 | 2.9 | 344,115 | **19.74×** |
| `observability/apm_red_use.txt` | `128 × 128` | 21 | 44.6 | 3.1 | 324,697 | **14.47×** |
| `finance/optchain.txt` | `128 × 64` | 69 | 1,570.6 | 55.8 | 17,908 | **28.12×** |

Heavier per-entity math and larger cross-sections amplify `LiveEngine.put()` savings: `optchain.txt` reaches **28.12×**, `alpha101.txt` and `tsfresh_efficient.txt` reach **19×–26×**, and the HFT order-book preset `lob_hft.txt` completes a single-symbol update in **4.6 µs** (215k updates/s).

## 4. Option Pricing Kernels

Single-threaded, L2-cache-resident measurements at 4,096 rows across pricing, Greeks, and implied volatility kernels (`P+5G` computes price plus five Greeks; `s` is the number of tree steps):

| Kernel | 256 rows (ns/row) | 1,024 rows (ns/row) | 4,096 rows (ns/row) | 4,096 rows (ms) | 4,096 rows (rows/s) |
| --- | ---: | ---: | ---: | ---: | ---: |
| European BSM `P+5G` | 160 | 92 | 89 | 0.363 | 11,282,099 |
| European Black-76 `P+5G` | 165 | 108 | 102 | 0.420 | 9,757,306 |
| European BSM IV `P+IV` | 493 | 430 | 428 | 1.754 | 2,335,254 |
| American BAW Put `P+5G` | 2,129 | 2,147 | 2,107 | 8.629 | 474,658 |
| American BAW IV `P+IV` | 2,826 | 2,766 | 2,700 | 11.061 | 370,326 |
| American Binomial `s=50 P+5G` | 1,701 | 1,609 | 1,654 | 6.774 | 604,672 |
| American Binomial `s=200 P` | 4,569 | 4,518 | 4,374 | 17.914 | 228,645 |
| American Trinomial `s=50 P+5G` | 2,778 | 2,860 | 2,723 | 11.155 | 367,194 |
| American Trinomial `s=200 P` | 9,549 | 9,518 | 9,663 | 39.581 | 103,485 |

## 5. Python Native vs. TypeScript / WebAssembly

End-to-end runs on the same machine using identical deterministic inputs compare native `ringstate-py` (Python 3.14.11) against WebAssembly `ringstate-ts` (Bun 1.4.5), including Arrow IPC serialization and deserialization across the language boundary. The first three panel workloads run `64 × 128` (64 entities × 128 timestamps, 8,192 rows); `option_bsm_5g` runs `64 × 32` (64 entities × 32 contracts, 2,048 rows); `live_commit` times per-entity writes and commits over the final 8 slices:

| Workload | Mode | Cross-Lang Parity | Python (ms) | TS / WASM (ms) | Python (rows/s) | TS / WASM (rows/s) | TS / Py Ratio |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| `momentum_cs` | `stream_step` | Bit-exact | 2.689 | 10.780 | 3,046,042 | 759,946 | 4.01× |
| `momentum_cs` | `live_put` | Bit-exact | 0.934 | 4.046 | 68,511 | 15,820 | 4.33× |
| `momentum_cs` | `live_commit` | Bit-exact | 7.032 | 20.454 | 72,812 | 25,031 | 2.91× |
| `multi_window_panel` | `stream_step` | Bit-exact | 3.978 | 10.462 | 2,059,481 | 783,053 | 2.63× |
| `multi_window_panel` | `live_put` | Bit-exact | 1.524 | 4.097 | 41,997 | 15,623 | 2.69× |
| `multi_window_panel` | `live_commit` | Bit-exact | 11.731 | 31.953 | 43,646 | 16,023 | 2.72× |
| `rolling_ols_rsrs` | `stream_step` | Bit-exact | 2.900 | 6.799 | 2,824,528 | 1,204,824 | 2.34× |
| `rolling_ols_rsrs` | `live_put` | Bit-exact | 1.034 | 2.548 | 61,873 | 25,116 | 2.46× |
| `rolling_ols_rsrs` | `live_commit` | Bit-exact | 7.602 | 23.770 | 67,351 | 21,540 | 3.13× |
| `option_bsm_5g` | `stream_step` | `<= 1.4e-14` | 0.946 | 2.272 | 2,163,766 | 901,568 | 2.40× |
| `option_bsm_5g` | `live_put` | `<= 3.6e-15` | 1.206 | 3.233 | 53,067 | 19,796 | 2.68× |
| `option_bsm_5g` | `live_commit` | `<= 1.4e-14` | 9.351 | 29.731 | 54,752 | 17,221 | 3.18× |

Algebraic, rolling, regression, and cross-sectional workloads match bit-for-bit between native Python and TypeScript/WASM. Option pricing uses platform math transcendentals (`exp`, `ln`), leaving at most `1.4e-14` final-bit rounding difference between `x86_64` and `wasm32`. End-to-end WASM latency is 2.3×–4.3× native Python, while `rolling_ols_rsrs` streaming still exceeds 1.2 million rows/s.

See [Consistency & Platform Support](/ringstate-docs/introduction/consistency-and-languages/) for prebuilt binary and package sizes.
