---
title: "RingState Single-Threaded Benchmarks: CSE, Streaming & WASM"
description: Single-threaded internal benchmarks for RingState covering global CSE ablation, BatchEngine and StreamEngine presets, LiveEngine single-entity speedups, option pricing kernels, and Python native vs. TypeScript/WASM parity and timing.
tags:
  - architecture
  - python
  - typescript
  - streaming
---

**Key takeaway:** On an AMD Ryzen 9 9950X3D (Linux 6.12 `x86_64`) running single-threaded in-memory compute, enabling global CSE cuts intermediate node count by **52.5%** (59 → 28) and improves throughput by **1.47×–1.84×** on the overlapping benchmark script; multi-output presets such as `finance/lob_hft.txt`, `observability/apm_red_use.txt`, and `finance/alpha360.txt` run at **32.5–105 µs** per cross-section on `StreamEngine` (`128 × 128`), while `LiveEngine.put()` completes single-entity updates in **0.5–3.6 µs** (**2.3 µs** on `lob_hft.txt`, **3.6 µs** on `fi2010_lob.txt`).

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
| `128 × 256` | `BatchEngine` | On | 6.97 | 4.55 | 7,209,173 | **1.47×** |
| `128 × 256` | `BatchEngine` | Off | 1.07 | 6.69 | 4,894,402 | 1.00× |
| `256 × 256` | `BatchEngine` | On | 6.41 | 7.73 | 8,474,416 | **1.67×** |
| `256 × 256` | `BatchEngine` | Off | 1.01 | 12.88 | 5,089,128 | 1.00× |
| `128 × 256` | `StreamEngine` | On | 6.29 | 4.24 | 7,719,423 | **1.84×** |
| `128 × 256` | `StreamEngine` | Off | 1.04 | 7.80 | 4,199,398 | 1.00× |
| `256 × 256` | `StreamEngine` | On | 7.03 | 7.89 | 8,301,291 | **1.81×** |
| `256 × 256` | `StreamEngine` | Off | 1.11 | 14.32 | 4,575,590 | 1.00× |

## 2. `BatchEngine` vs. `StreamEngine` Across Presets

On a `128 × 128` panel (128 timestamps × 128 entities, 16,384 rows), representative industry presets perform as follows:

| Preset | Output Cols | `BatchEngine` (ms) | `BatchEngine` (rows/s) | `StreamEngine` (ms) | Per-Slice (µs) |
| --- | ---: | ---: | ---: | ---: | ---: |
| `finance/lob_hft.txt` | 24 | 3.71 | 4,420,072 | 4.16 | 32.5 |
| `finance/fi2010_lob.txt` | 60 | 5.03 | 3,255,175 | 5.78 | 45.2 |
| `observability/apm_red_use.txt` | 21 | 5.66 | 2,896,842 | 5.28 | 41.3 |
| `iot/tsfresh_efficient.txt` | 24 | 7.23 | 2,267,411 | 7.15 | 55.9 |
| `finance/alpha360.txt` | 360 | 19.35 | 846,685 | 13.38 | 104.6 |
| `finance/alpha158.txt` | 158 | 36.22 | 452,316 | 34.04 | 266.0 |
| `finance/alpha101.txt` | 101 | 80.70 | 203,012 | 81.59 | 637.4 |
| `finance/alpha191.txt` | 191 | 92.75 | 176,643 | 89.53 | 699.5 |
| `finance/optchain.txt` | 69 | 499.91 | 32,774 | 499.90 | 3,905.5 |

Across all 33 industry presets, slice-by-slice `StreamEngine` throughput stays in the same order of magnitude as full `BatchEngine` execution while matching batch output bit-for-bit.

## 3. `LiveEngine` Single-Entity Update vs. Full-Slice Stream

When one entity updates within a timestamp, `LiveEngine.put()` recomputes only that entity's preview state, whereas `StreamEngine.step()` advances the full cross-section. Results below use `128 × 128` (128 timestamps × 128 entities), except `optchain.txt` at `128 × 64` (128 timestamps × 64 entities):

| Preset | Size | Output Cols | `StreamEngine` (µs/slice) | `LiveEngine.put` (µs/call) | `LiveEngine` (calls/s) | Speedup |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `finance/rsrs.txt` | `128 × 128` | 5 | 7.8 | 0.5 | 2,126,493 | **16.49×** |
| `finance/lob_hft.txt` | `128 × 128` | 24 | 32.5 | 2.3 | 426,165 | **13.83×** |
| `finance/fi2010_lob.txt` | `128 × 128` | 60 | 45.9 | 3.6 | 275,350 | **12.64×** |
| `finance/alpha360.txt` | `128 × 128` | 360 | 100.5 | 6.5 | 152,835 | **15.36×** |
| `finance/alpha158.txt` | `128 × 128` | 158 | 258.7 | 10.3 | 97,408 | **25.20×** |
| `finance/alpha101.txt` | `128 × 128` | 101 | 608.6 | 19.7 | 50,890 | **30.97×** |
| `finance/alpha191.txt` | `128 × 128` | 191 | 671.7 | 36.0 | 27,742 | **18.63×** |
| `iot/tsfresh_efficient.txt` | `128 × 128` | 24 | 55.6 | 1.4 | 716,866 | **39.82×** |
| `observability/apm_red_use.txt` | `128 × 128` | 21 | 42.5 | 1.7 | 594,729 | **25.30×** |
| `finance/optchain.txt` | `128 × 64` | 69 | 1,963.9 | 39.7 | 25,198 | **49.49×** |

Heavier per-entity math and larger cross-sections amplify `LiveEngine.put()` savings: `optchain.txt` reaches **49.49×**, `tsfresh_efficient.txt` and `alpha101.txt` reach **30×–39×**, and the HFT order-book presets `lob_hft.txt` and `fi2010_lob.txt` complete single-symbol updates in **2.3 µs** (426k updates/s) and **3.6 µs** (275k updates/s), respectively.

## 4. Option Pricing Kernels

Single-threaded, L2-cache-resident measurements at 4,096 rows across pricing, Greeks, and implied volatility kernels (`P+5G` computes price plus five Greeks; `s` is the number of tree steps):

| Kernel | 256 rows (ns/row) | 1,024 rows (ns/row) | 4,096 rows (ns/row) | 4,096 rows (ms) | 4,096 rows (rows/s) |
| --- | ---: | ---: | ---: | ---: | ---: |
| European BSM `P+5G` | 152 | 92 | 79 | 0.322 | 12,719,944 |
| European Black-76 `P+5G` | 165 | 105 | 92 | 0.375 | 10,915,273 |
| European BSM IV `P+IV` | 471 | 424 | 416 | 1.703 | 2,405,385 |
| American BAW Put `P+5G` | 2,101 | 2,031 | 2,013 | 8.244 | 496,862 |
| American BAW IV `P+IV` | 2,583 | 2,644 | 2,603 | 10.662 | 384,177 |
| American Binomial `s=50 P+5G` | 1,719 | 1,581 | 1,682 | 6.890 | 594,514 |
| American Binomial `s=200 P` | 4,459 | 4,351 | 4,328 | 17.729 | 231,029 |
| American Trinomial `s=50 P+5G` | 2,682 | 2,666 | 2,663 | 10.909 | 375,479 |
| American Trinomial `s=200 P` | 16,006 | 15,749 | 15,722 | 64.399 | 63,603 |

## 5. Python Native vs. TypeScript / WebAssembly

End-to-end runs on the same machine using identical deterministic inputs compare native `ringstate-py` (Python 3.14.11) against WebAssembly `ringstate-ts` (Bun 1.4.5), including language-boundary encoding and decoding (`stream_step` and `commit_only` use Arrow IPC; `live_put_obj` uses the compact single-row wire path directly from Python `dict` / TS object). `option_bsm_5g` runs `64 × 32` (2,048 rows), and the other five panel workloads run `64 × 128` (8,192 rows):

| Workload | Mode | Cross-Lang Parity | Python (ms) | TS / WASM (ms) | Python (rows/s) | TS / WASM (rows/s) | TS / Py Ratio |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| `momentum_cs` | `stream_step` | Bit-exact | 2.647 | 9.359 | 3,095,062 | 875,263 | 3.54× |
| `momentum_cs` | `live_put_obj` | Bit-exact | 0.199 | 0.208 | 321,118 | 308,166 | 1.05× |
| `momentum_cs` | `commit_only` | Bit-exact | 0.427 | 0.960 | 4,797,116 | 2,133,258 | 2.25× |
| `multi_window_panel` | `stream_step` | Bit-exact | 3.902 | 9.633 | 2,099,370 | 850,400 | 2.47× |
| `multi_window_panel` | `live_put_obj` | Bit-exact | 0.275 | 0.187 | 232,494 | 341,585 | 0.68× |
| `multi_window_panel` | `commit_only` | Bit-exact | 0.774 | 1.721 | 2,644,756 | 1,190,269 | 2.22× |
| `rolling_ols_rsrs` | `stream_step` | Bit-exact | 2.828 | 6.619 | 2,896,975 | 1,237,729 | 2.34× |
| `rolling_ols_rsrs` | `live_put_obj` | Bit-exact | 0.210 | 0.124 | 305,354 | 517,456 | 0.59× |
| `rolling_ols_rsrs` | `commit_only` | Bit-exact | 0.447 | 1.036 | 4,582,917 | 1,976,678 | 2.32× |
| `option_bsm_5g` | `stream_step` | `<= 1.4e-14` | 0.874 | 2.739 | 2,344,486 | 747,592 | 3.13× |
| `option_bsm_5g` | `live_put_obj` | `<= 3.6e-15` | 0.302 | 0.197 | 212,162 | 324,377 | 0.65× |
| `option_bsm_5g` | `commit_only` | `<= 1.4e-14` | 0.291 | 0.541 | 3,523,342 | 1,892,833 | 1.86× |
| `lob_hft` | `stream_step` | `<= 1.1e-16` | 7.796 | 16.940 | 1,050,763 | 483,587 | 2.17× |
| `lob_hft` | `live_put_obj` | Bit-exact | 0.647 | 0.402 | 98,930 | 159,036 | 0.62× |
| `lob_hft` | `commit_only` | `<= 1.1e-16` | 1.621 | 2.860 | 1,263,658 | 716,172 | 1.76× |
| `mixed_dtypes` | `stream_step` | Bit-exact | 2.578 | 6.517 | 3,177,325 | 1,256,933 | 2.53× |
| `mixed_dtypes` | `live_put_obj` | Bit-exact | 0.281 | 0.188 | 227,760 | 340,494 | 0.67× |
| `mixed_dtypes` | `commit_only` | Bit-exact | 0.401 | 0.954 | 5,113,351 | 2,146,949 | 2.38× |

Algebraic, rolling, regression, and cross-sectional workloads match bit-for-bit between native Python and TypeScript/WASM. Workloads that use platform math transcendentals (`exp`, `ln`) leave at most `1.4e-14` final-bit rounding difference between `x86_64` and `wasm32`. On slice stepping (`stream_step`) and commits (`commit_only`), WebAssembly latency is 1.8×–3.5× native Python; on single-row live updates (`live_put_obj`), the direct row-wire path delivers **100k–510k updates/s** (median **1.9–10.1 µs**) in both Python and Bun/WASM.

See [Consistency & Platform Support](/ringstate-docs/introduction/consistency-and-languages/) for the platform support matrix and runtime dependencies.
