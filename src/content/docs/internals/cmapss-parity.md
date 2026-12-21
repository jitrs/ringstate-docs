---
title: NASA C-MAPSS Parity & Performance
description: Reproducible row-by-row numerical parity, Lean 4 plan verification, and end-to-end performance benchmark on NASA C-MAPSS FD001 (20,631 rows × 14 sensors × 25 time-domain features = 350 outputs) across RingState Python Native and TypeScript / WASM SDKs.
tags:
  - architecture
  - python
  - typescript
  - streaming
  - lean
---

**Key Findings**: On the public **NASA C-MAPSS FD001** turbofan degradation dataset (100 engines, 20,631 rows, 14 active sensors, rolling window `W = 20`), a single RingState DSL script compiled into one shared `Plan` (passing Lean 4 formal verification via `plan.verify_lean()` / `plan.verifyLean()`) matches official `tsfresh` (`roll_time_series` + `extract_features`) across all **25 time-domain/statistical/trend feature families × 14 sensors = 350 outputs (7,220,850 cells)** in both numerical values and warmup missingness masks. Internally, Python Native (`BatchEngine` / `StreamEngine` / `LiveEngine`) achieves **`0.000e+00` bit-exact parity**, TypeScript / WASM (`StreamEngine` / `LiveEngine`) achieves **`0.000e+00` bit-exact parity**, and cross-language Python vs TypeScript / WASM is **bit-exact across 336 / 350 outputs (6,932,016 cells)** (with the remaining 14 `skewness` columns differing by at most `8.88e-16`).

> **Measurement Scope**: All RingState timings on this page are end-to-end measurements on AMD Ryzen 9 9950X3D (Linux 6.12 `x86_64`) using Python 3.14.11 (`ringstate-py`) and Bun 1.4.5 (`ringstate-ts` WASM), including cross-language boundary overhead. This page reports RingState's own engine timings only and omits external framework timing comparisons.

## Bundled Files

Place the following files in the same working directory, **`cd` into that directory**, and run the scripts directly (zero network downloads required):

| File | Description |
| --- | --- |
| [`fd001_input.feather`](/ringstate-docs/examples/cmapss-parity/fd001_input.feather) | Bundled NASA C-MAPSS `FD001` input table (ZSTD-22 compressed Feather v2, 473 KiB, 20,631 rows × 16 columns, sorted by `(cycle, engine_id)`) |
| [`generate_oracle.py`](/ringstate-docs/examples/cmapss-parity/generate_oracle.py) | Offline oracle generator: reads `./fd001_input.feather` and runs official `tsfresh` to write `./fd001_oracle.feather` |
| [`verify_parity.py`](/ringstate-docs/examples/cmapss-parity/verify_parity.py) | Python Native parity and timing script using only `ringstate` and `pyarrow` (`BatchEngine` / `StreamEngine` / `LiveEngine`) |
| [`verify_parity.ts`](/ringstate-docs/examples/cmapss-parity/verify_parity.ts) | TypeScript / WASM parity and timing script using only `ringstate` and `apache-arrow` with built-in `node:zlib` ZSTD decoding (`StreamEngine` / `LiveEngine`) |

## 1. Reproduction Steps

### Step 1: Generate the Official `tsfresh` Oracle with `generate_oracle.py`

In an environment with `tsfresh`, `pandas`, and `pyarrow` installed, `cd` into the directory containing `fd001_input.feather` and run:

```bash
python generate_oracle.py
```

The script reads `./fd001_input.feather` directly (no network access), invokes official `tsfresh.utilities.dataframe_functions.roll_time_series(max_timeshift=19, min_timeshift=19)` and `tsfresh.extract_features(...)`, aligns the extracted table to `(cycle, engine_id)`, and writes ZSTD level-22 compressed `./fd001_oracle.feather` (20,631 rows × 380 columns).

### Step 2: Run Python Native and TypeScript / WASM Parity Scripts

Once the oracle file is generated, run both verification scripts from the same directory with zero `tsfresh` dependency:

```bash
# Python Native (BatchEngine + StreamEngine + LiveEngine)
python verify_parity.py

# TypeScript / WASM (StreamEngine + LiveEngine)
bun verify_parity.ts
```

Both scripts compile the identical RingState DSL script into a shared `Plan`, run Lean 4 formal verification via `plan.verify_lean()` / `plan.verifyLean()` (type safety, DAG acyclicity, and causality checks), evaluate all 20,631 rows, verify row-by-row parity against `./fd001_oracle.feather`, and print canonical SHA-256 digests and end-to-end timings.

## 2. Core RingState DSL Script

Both `verify_parity.py` and `verify_parity.ts` compile the exact same declarative DSL: compile-time `fn` helpers express unbiased higher-moment conversions, complexity, linear trend, and extrema locations, expanded across all 14 active sensors × 25 features (350 outputs) for unified global CSE and operator fusion:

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

# Shown for sensor s2 (repeated identically across s3..s21 for 14 × 25 = 350 outputs)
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

## 3. Consistency Results

### 3.1 Lean 4 Plan Verification & Row-by-Row Parity Against Official `tsfresh` (350 Outputs / 7,220,850 Cells)

* **Lean 4 Formal Verification**: Both Python (`plan.verify_lean()`) and TypeScript / WASM (`plan.verifyLean()`) return `passed = true` with `issues = []` on the 350-output compiled plan.
* **Numerical & Missingness Parity**: Across all 14 active sensors (`s2, s3, s4, s7, s8, s9, s11, s12, s13, s14, s15, s17, s20, s21`) with `W = 20` (`min_samples = 20`), every warmup row (`cycle < 20`, `19 × 100 × 14 = 26,600` missing cells per feature family) matches 100% on missingness, and every non-warmup cell satisfies `abs(a - b) <= atol + rtol * max(|a|, |b|)` (`rtol=1e-7, atol=1e-8` for standard features; `rtol=1e-5, atol=1e-6` for higher moments `skewness`/`kurtosis`):

| `tsfresh` Feature Family (× 14 Sensors) | Max Abs Err | Max Rel Err | Warmup Missing OK | Status |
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
| `skewness` | `7.180e-11` | *(near-zero window abs err `7.18e-11`)* | 26,600 | PASS |
| `sum_values` | `8.731e-11` | `5.231e-16` | 26,600 | PASS |
| `kurtosis` | `1.381e-10` | `2.576e-07` | 26,600 | PASS |
| `standard_deviation` | `3.320e-10` | `7.225e-11` | 26,600 | PASS |
| `variance` | `3.260e-09` | `1.445e-10` | 26,600 | PASS |
| `abs_energy` | `7.153e-07` | `5.140e-16` | 26,600 | PASS |

### 3.2 Internal & Cross-Language Parity (Python Native vs TypeScript / WASM)

| Comparison | Cells Checked | Parity Result | Max Abs Err |
| --- | ---: | --- | ---: |
| Python `BatchEngine` vs `StreamEngine` vs `LiveEngine` | 7,220,850 | Bit-exact (identical SHA-256) | `0.000e+00` |
| TS / WASM `StreamEngine` vs `LiveEngine` | 7,220,850 | Bit-exact (identical SHA-256) | `0.000e+00` |
| Python Native vs TS / WASM (336 / 350 outputs, 24 feature families) | 6,932,016 | Bit-exact | `0.000e+00` |
| Python Native vs TS / WASM (14 `skewness` outputs) | 288,834 | `glibc pow` vs `wasm32 libm pow` (≤ 2 ULP) | `8.882e-16` |

## 4. Python Native vs TypeScript / WASM Performance

End-to-end timings and throughput on NASA C-MAPSS `FD001` (20,631 rows × 350 outputs = 7,220,850 feature values) comparing `ringstate-py` (Python 3.14.11 Native) and `ringstate-ts` (Bun 1.4.5 + WASM):

| Stage / Engine | Execution Mode | Python Native | TS / WASM | TS / Py Ratio |
| --- | --- | ---: | ---: | ---: |
| `compile` | Compile 350-output DAG + global CSE | `0.007 s` | `0.015 s` | `2.14×` |
| `BatchEngine` | Full-table `eval()` over 20,631 rows | `0.170 s` (121,359 rows/s) | — *(native-only)* | — |
| `StreamEngine` | 362 incremental `step()` calls (1 per cycle) | `0.301 s` (68,542 rows/s) | `0.544 s` (37,925 rows/s) | `1.81×` |
| `LiveEngine` | 20,631 `put()` calls + 362 `commit()` calls | `1.596 s` (12,927 rows/s) | `1.433 s` (14,397 rows/s) | **`0.90×`** |

> Note: Under `LiveEngine`, TS / WASM slightly outperforms Python Native end-to-end thanks to lower per-row object iteration overhead in Bun paired with compact binary wire encoding. All timings include cross-language boundary serialization, slicing, and result assembly.
