---
title: "RingState Single-Threaded Benchmarks: CSE, Streaming & WASM"
description: Single-threaded internal benchmarks for RingState covering global CSE ablation, BatchEngine and StreamEngine presets, LiveEngine single-entity speedups, option pricing kernels, and Python native vs. TypeScript/WASM parity and timing.
tags:
  - architecture
  - python
  - typescript
  - streaming
---

**Key takeaway:** On an AMD Ryzen 9 9950X3D (Linux 6.12 `x86_64`) running single-threaded in-memory compute, enabling global CSE cuts intermediate node count by **52.5%** (59 → 28) and improves throughput by **1.65×–1.79×** on the overlapping benchmark script (up to **9.39M rows/s** Batch / **8.76M rows/s** Stream); multi-output presets such as `finance/lob_hft.txt`, `observability/apm_red_use.txt`, and `finance/alpha360.txt` run at **36.2–110.9 µs** per cross-section on `StreamEngine` (`128 × 128`), while `LiveEngine.put()` completes single-entity updates in **0.6–3.8 µs** (**2.8 µs** on `lob_hft.txt`, **3.8 µs** on `fi2010_lob.txt`, up to **46.0×** faster than full-slice streaming).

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
| `128 × 256` | `BatchEngine` | On | 6.15 | 3.49 | 9,394,776 | **1.77×** |
| `128 × 256` | `BatchEngine` | Off | 1.02 | 6.17 | 5,308,109 | 1.00× |
| `256 × 256` | `BatchEngine` | On | 6.27 | 7.15 | 9,170,077 | **1.65×** |
| `256 × 256` | `BatchEngine` | Off | 1.03 | 11.77 | 5,567,808 | 1.00× |
| `128 × 256` | `StreamEngine` | On | 6.08 | 4.19 | 7,822,145 | **1.72×** |
| `128 × 256` | `StreamEngine` | Off | 1.04 | 7.21 | 4,542,084 | 1.00× |
| `256 × 256` | `StreamEngine` | On | 6.42 | 7.48 | 8,760,174 | **1.79×** |
| `256 × 256` | `StreamEngine` | Off | 1.03 | 13.38 | 4,898,397 | 1.00× |

## 2. `BatchEngine` vs. `StreamEngine` Across Presets

On a `128 × 128` panel (128 timestamps × 128 entities, 16,384 rows), representative industry presets perform as follows:

| Preset | Output Cols | `BatchEngine` (ms) | `BatchEngine` (rows/s) | `StreamEngine` (ms) | Per-Slice (µs) |
| --- | ---: | ---: | ---: | ---: | ---: |
| `finance/lob_hft.txt` | 24 | 4.30 | 3,808,875 | 4.63 | 36.2 |
| `finance/fi2010_lob.txt` | 60 | 5.61 | 2,918,733 | 6.40 | 50.0 |
| `observability/apm_red_use.txt` | 21 | 6.13 | 2,671,314 | 5.86 | 45.8 |
| `iot/tsfresh_efficient.txt` | 24 | 7.24 | 2,263,974 | 6.75 | 52.7 |
| `finance/alpha360.txt` | 360 | 18.14 | 903,439 | 14.20 | 110.9 |
| `finance/alpha158.txt` | 158 | 35.43 | 462,371 | 33.84 | 264.3 |
| `finance/alpha101.txt` | 101 | 88.59 | 184,936 | 85.18 | 665.5 |
| `finance/alpha191.txt` | 191 | 86.99 | 188,335 | 92.17 | 720.1 |
| `finance/optchain.txt` | 69 | 385.92 | 42,454 | 388.87 | 3,038.0 |

Across all 33 industry presets, slice-by-slice `StreamEngine` throughput stays in the same order of magnitude as full `BatchEngine` execution while matching batch output bit-for-bit.

## 3. `LiveEngine` Single-Entity Update vs. Full-Slice Stream

When one entity updates within a timestamp, `LiveEngine.put()` recomputes only that entity's preview state, whereas `StreamEngine.step()` advances the full cross-section. Results below use `128 × 128` (128 timestamps × 128 entities), except `optchain.txt` at `128 × 64` (128 timestamps × 64 entities):

| Preset | Size | Output Cols | `StreamEngine` (µs/slice) | `LiveEngine.put` (µs/call) | `LiveEngine` (calls/s) | Speedup |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `finance/rsrs.txt` | `128 × 128` | 5 | 8.2 | 0.6 | 1,778,890 | **14.63×** |
| `finance/lob_hft.txt` | `128 × 128` | 24 | 36.4 | 2.8 | 357,540 | **13.00×** |
| `finance/fi2010_lob.txt` | `128 × 128` | 60 | 49.3 | 3.8 | 260,336 | **12.83×** |
| `finance/alpha360.txt` | `128 × 128` | 360 | 111.4 | 6.5 | 154,951 | **17.27×** |
| `finance/alpha158.txt` | `128 × 128` | 158 | 269.7 | 9.5 | 105,587 | **28.48×** |
| `finance/alpha101.txt` | `128 × 128` | 101 | 668.5 | 20.6 | 48,538 | **32.45×** |
| `finance/alpha191.txt` | `128 × 128` | 191 | 736.2 | 34.3 | 29,133 | **21.45×** |
| `iot/tsfresh_efficient.txt` | `128 × 128` | 24 | 52.7 | 1.4 | 706,086 | **37.22×** |
| `observability/apm_red_use.txt` | `128 × 128` | 21 | 42.6 | 1.7 | 576,195 | **24.54×** |
| `finance/optchain.txt` | `128 × 64` | 69 | 1,516.9 | 33.0 | 30,339 | **46.02×** |

Heavier per-entity math and larger cross-sections amplify `LiveEngine.put()` savings: `optchain.txt` reaches **46.02×**, `tsfresh_efficient.txt` and `alpha101.txt` reach **32×–37×**, and the HFT order-book presets `lob_hft.txt` and `fi2010_lob.txt` complete single-symbol updates in **2.8 µs** (358k updates/s) and **3.8 µs** (260k updates/s), respectively.

## 4. Option Pricing Kernels

Single-threaded, L2-cache-resident measurements at 4,096 rows across pricing, Greeks, and implied volatility kernels (`P+5G` computes price plus five Greeks; `s` is the number of tree steps):

| Kernel | 256 rows (ns/row) | 1,024 rows (ns/row) | 4,096 rows (ns/row) | 4,096 rows (ms) | 4,096 rows (rows/s) |
| --- | ---: | ---: | ---: | ---: | ---: |
| European BSM `P+5G` | 153 | 92 | 79 | 0.324 | 12,660,458 |
| European Black-76 `P+5G` | 164 | 101 | 93 | 0.379 | 10,808,186 |
| European BSM IV `P+IV` | 464 | 421 | 408 | 1.670 | 2,452,703 |
| American BAW Put `P+5G` | 2,095 | 2,000 | 1,943 | 7.960 | 514,559 |
| American BAW IV `P+IV` | 2,505 | 2,580 | 2,489 | 10.195 | 401,781 |
| American Binomial `s=50 P+5G` | 1,720 | 1,632 | 1,642 | 6.727 | 608,906 |
| American Binomial `s=200 P` | 4,274 | 4,318 | 4,438 | 18.180 | 225,309 |
| American Trinomial `s=50 P+5G` | 2,722 | 2,702 | 2,726 | 11.165 | 366,875 |
| American Trinomial `s=200 P` | 10,938 | 9,712 | 9,427 | 38.614 | 106,076 |

## 5. Python Native vs. TypeScript / WebAssembly

End-to-end runs on the same machine using identical deterministic inputs compare native `ringstate-py` (Python 3.14.11) against WebAssembly `ringstate-ts` (Bun 1.4.5), including language-boundary encoding and decoding (`stream_step` and `commit_only` use Arrow IPC; `live_put_obj` uses the compact single-row wire path directly from Python `dict` / TS object). `option_bsm_5g` runs `64 × 32` (2,048 rows), and the other five panel workloads run `64 × 128` (8,192 rows):

| Workload | Mode | Cross-Lang Parity | Python (ms) | TS / WASM (ms) | Python (rows/s) | TS / WASM (rows/s) | TS / Py Ratio |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| `momentum_cs` | `stream_step` | Bit-exact | 2.473 | 10.974 | 3,312,652 | 746,469 | 4.44× |
| `momentum_cs` | `live_put_obj` | Bit-exact | 0.201 | 0.315 | 317,921 | 203,096 | 1.57× |
| `momentum_cs` | `commit_only` | Bit-exact | 0.353 | 1.210 | 5,795,891 | 1,692,260 | 3.43× |
| `multi_window_panel` | `stream_step` | Bit-exact | 3.924 | 11.565 | 2,087,748 | 708,345 | 2.95× |
| `multi_window_panel` | `live_put_obj` | Bit-exact | 0.289 | 0.264 | 221,659 | 241,978 | 0.91× |
| `multi_window_panel` | `commit_only` | Bit-exact | 0.725 | 1.996 | 2,823,820 | 1,026,240 | 2.75× |
| `rolling_ols_rsrs` | `stream_step` | Bit-exact | 2.571 | 8.779 | 3,186,834 | 933,153 | 3.41× |
| `rolling_ols_rsrs` | `live_put_obj` | Bit-exact | 0.248 | 0.135 | 257,861 | 475,790 | 0.54× |
| `rolling_ols_rsrs` | `commit_only` | Bit-exact | 0.403 | 1.027 | 5,079,139 | 1,993,997 | 2.55× |
| `option_bsm_5g` | `stream_step` | `<= 1.4e-14` | 0.823 | 2.560 | 2,488,684 | 799,876 | 3.11× |
| `option_bsm_5g` | `live_put_obj` | `<= 3.6e-15` | 0.308 | 0.251 | 207,570 | 255,010 | 0.81× |
| `option_bsm_5g` | `commit_only` | `<= 1.4e-14` | 0.285 | 0.593 | 3,593,930 | 1,726,743 | 2.08× |
| `lob_hft` | `stream_step` | `<= 1.1e-16` | 9.048 | 18.243 | 905,412 | 449,047 | 2.02× |
| `lob_hft` | `live_put_obj` | Bit-exact | 0.961 | 0.458 | 66,581 | 139,882 | 0.48× |
| `lob_hft` | `commit_only` | `<= 1.1e-16` | 2.107 | 2.831 | 972,042 | 723,415 | 1.34× |
| `mixed_dtypes` | `stream_step` | Bit-exact | 2.730 | 7.080 | 3,000,254 | 1,157,127 | 2.59× |
| `mixed_dtypes` | `live_put_obj` | Bit-exact | 0.289 | 0.208 | 221,505 | 307,100 | 0.72× |
| `mixed_dtypes` | `commit_only` | Bit-exact | 0.347 | 0.900 | 5,899,388 | 2,275,106 | 2.59× |

Algebraic, rolling, regression, and cross-sectional workloads match bit-for-bit between native Python and TypeScript/WASM. Workloads that use platform math transcendentals (`exp`, `ln`) leave at most `1.4e-14` final-bit rounding difference between `x86_64` and `wasm32`. On slice stepping (`stream_step`) and commits (`commit_only`), WebAssembly latency is 1.3×–4.4× native Python (reaching **2.28M rows/s** on `mixed_dtypes` commits and **1.99M rows/s** on `rolling_ols_rsrs` commits); on single-row live updates (`live_put_obj`), the direct row-wire path delivers **67k–476k updates/s** (median **1.5–9.5 µs**) in both Python and Bun/WASM.

See [Consistency & Platform Support](/ringstate-docs/introduction/consistency-and-languages/) for the platform support matrix and runtime dependencies.
