"""NASA C-MAPSS FD001 x tsfresh 3-engine parity example using ringstate-py.

Reads local ``fd001_input.feather`` and ``fd001_oracle.feather`` from
this directory, runs RingState ``BatchEngine``, ``StreamEngine``, and
``LiveEngine`` across all 20,631 rows x 14 sensors x 25 features (350 outputs,
W = 20), and verifies row-by-row, column-by-column numerical parity against the
official ``tsfresh`` oracle.

Requirements: ``ringstate``, ``pyarrow``.
"""

from __future__ import annotations

import hashlib
import math
import struct
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.ipc as pa_ipc
import ringstate

DATA_DIR = Path(".")

WINDOW = 20
ACTIVE_SENSORS: tuple[str, ...] = (
    "s2",
    "s3",
    "s4",
    "s7",
    "s8",
    "s9",
    "s11",
    "s12",
    "s13",
    "s14",
    "s15",
    "s17",
    "s20",
    "s21",
)

VERIFIED_FEATURES: tuple[str, ...] = (
    "mean",
    "sum_values",
    "standard_deviation",
    "variance",
    "skewness",
    "kurtosis",
    "minimum",
    "maximum",
    "absolute_maximum",
    "median",
    "quantile_q25",
    "quantile_q75",
    "abs_energy",
    "root_mean_square",
    "variation_coefficient",
    "mean_change",
    "mean_abs_change",
    "absolute_sum_of_changes",
    "cid_ce",
    "mean_second_derivative_central",
    "linear_trend_slope",
    "linear_trend_intercept",
    "linear_trend_rvalue",
    "first_location_of_maximum",
    "first_location_of_minimum",
)

HIGHER_MOMENT_FEATURES = frozenset({"skewness", "kurtosis"})
STANDARD_RTOL = 1e-7
STANDARD_ATOL = 1e-8
MOMENT_RTOL = 1e-5
MOMENT_ATOL = 1e-6
ENGINE_PARITY_RTOL = 1e-11
ENGINE_PARITY_ATOL = 1e-11


@dataclass(frozen=True)
class FeatureParityStats:
    """Aggregated parity metrics for one tsfresh feature family across all sensors."""

    feature: str
    cells_checked: int
    warmup_null_ok: int
    missing_matches: int
    constant_window_rvalue_zero: int
    max_abs_err: float
    max_rel_err: float
    mismatches: int
    first_mismatch: str | None
    passed: bool


@dataclass(frozen=True)
class EngineParitySummary:
    """Internal parity metrics between two RingState engines."""

    lhs_name: str
    rhs_name: str
    cells_checked: int
    max_abs_err: float
    max_rel_err: float
    mismatches: int
    first_mismatch: str | None
    passed: bool


def _is_missing(value: float | None) -> bool:
    return value is None or math.isnan(value)


def _tolerances_for(feature: str) -> tuple[float, float]:
    if feature in HIGHER_MOMENT_FEATURES:
        return MOMENT_RTOL, MOMENT_ATOL
    return STANDARD_RTOL, STANDARD_ATOL


def build_dsl_script(
    sensors: tuple[str, ...] = ACTIVE_SENSORS,
    window: int = WINDOW,
) -> str:
    """Build a RingState DSL script computing all 25 tsfresh features per sensor."""
    if window < 4:
        raise ValueError(f"window must be >= 4 for kurtosis, got {window}")

    lines: list[str] = [
        "# NASA C-MAPSS FD001 x tsfresh 25-feature rolling parity script.",
        "schema {",
        "    engine_id: String",
        "    cycle: Int64",
        *(f"    {sensor}: Float64" for sensor in sensors),
        "}",
        "",
        'key entity = "engine_id"',
        'key time = "cycle"',
        "",
        'fn tsfresh_skew(x, w) = (sqrt(w * (w - 1.0)) / (w - 2.0)) * rolling_skew(x, w, min_samples=w).over("engine_id")',
        'fn tsfresh_kurt(x, w) = ((w - 1.0) / ((w - 2.0) * (w - 3.0))) * ((w + 1.0) * rolling_kurt(x, w, min_samples=w).over("engine_id") + 6.0)',
        'fn tsfresh_rms(x, w) = sqrt(rolling_mean(x * x, w, min_samples=w).over("engine_id"))',
        'fn tsfresh_cid_ce(dx, w) = sqrt(rolling_sum(dx * dx, w - 1, min_samples=w - 1).over("engine_id"))',
        'fn tsfresh_mean_second_deriv(dx, w) = (dx - lag(dx, w - 2).over("engine_id")) / (2.0 * (w - 2.0))',
        'fn tsfresh_rvalue(slope, x, w) = sign(slope) * sqrt(rolling_rsquare(x, w, min_samples=w).over("engine_id"))',
        'fn tsfresh_first_loc_max(x, w) = (rolling_idxmax(x, w, min_samples=w).over("engine_id") - 1.0) / w',
        'fn tsfresh_first_loc_min(x, w) = (rolling_idxmin(x, w, min_samples=w).over("engine_id") - 1.0) / w',
        "",
        "export engine_id = $engine_id",
        "export cycle = $cycle",
        "",
    ]

    half_span = (window - 1) / 2.0
    for sensor in sensors:
        lines.extend(
            [
                f'let {sensor}_dx = delta(${sensor}, 1).over("engine_id")',
                f'let {sensor}_mu = rolling_mean(${sensor}, {window}, min_samples={window}).over("engine_id")',
                f'let {sensor}_sd = rolling_std(${sensor}, {window}, min_samples={window}, ddof=0).over("engine_id")',
                f'let {sensor}_slope = rolling_slope(${sensor}, {window}, min_samples={window}).over("engine_id")',
                f"export {sensor}__mean = {sensor}_mu",
                f'export {sensor}__sum_values = rolling_sum(${sensor}, {window}, min_samples={window}).over("engine_id")',
                f"export {sensor}__standard_deviation = {sensor}_sd",
                f'export {sensor}__variance = rolling_var(${sensor}, {window}, min_samples={window}, ddof=0).over("engine_id")',
                f"export {sensor}__skewness = tsfresh_skew(${sensor}, {window})",
                f"export {sensor}__kurtosis = tsfresh_kurt(${sensor}, {window})",
                f'export {sensor}__minimum = rolling_min(${sensor}, {window}, min_samples={window}).over("engine_id")',
                f'export {sensor}__maximum = rolling_max(${sensor}, {window}, min_samples={window}).over("engine_id")',
                f'export {sensor}__absolute_maximum = rolling_max(abs(${sensor}), {window}, min_samples={window}).over("engine_id")',
                f'export {sensor}__median = rolling_median(${sensor}, {window}, min_samples={window}).over("engine_id")',
                f'export {sensor}__quantile_q25 = rolling_quantile(${sensor}, {window}, 0.25, min_samples={window}).over("engine_id")',
                f'export {sensor}__quantile_q75 = rolling_quantile(${sensor}, {window}, 0.75, min_samples={window}).over("engine_id")',
                f'export {sensor}__abs_energy = rolling_sum(${sensor} * ${sensor}, {window}, min_samples={window}).over("engine_id")',
                f"export {sensor}__root_mean_square = tsfresh_rms(${sensor}, {window})",
                f"export {sensor}__variation_coefficient = {sensor}_sd / {sensor}_mu",
                f'export {sensor}__mean_change = (${sensor} - lag(${sensor}, {window - 1}).over("engine_id")) / {float(window - 1)}',
                f'export {sensor}__mean_abs_change = rolling_mean(abs({sensor}_dx), {window - 1}, min_samples={window - 1}).over("engine_id")',
                f'export {sensor}__absolute_sum_of_changes = rolling_sum(abs({sensor}_dx), {window - 1}, min_samples={window - 1}).over("engine_id")',
                f"export {sensor}__cid_ce = tsfresh_cid_ce({sensor}_dx, {window})",
                f"export {sensor}__mean_second_derivative_central = tsfresh_mean_second_deriv({sensor}_dx, {window})",
                f"export {sensor}__linear_trend_slope = {sensor}_slope",
                f"export {sensor}__linear_trend_intercept = {sensor}_mu - {sensor}_slope * {half_span}",
                f"export {sensor}__linear_trend_rvalue = tsfresh_rvalue({sensor}_slope, ${sensor}, {window})",
                f"export {sensor}__first_location_of_maximum = tsfresh_first_loc_max(${sensor}, {window})",
                f"export {sensor}__first_location_of_minimum = tsfresh_first_loc_min(${sensor}, {window})",
                "",
            ]
        )

    return "\n".join(lines)


def _cycle_slice_bounds(input_table: pa.Table) -> list[tuple[int, int]]:
    cycles = input_table["cycle"].to_pylist()
    if not cycles:
        return []

    bounds: list[tuple[int, int]] = []
    start = 0
    prev = cycles[0]
    for idx in range(1, len(cycles)):
        cur = cycles[idx]
        if cur < prev:
            raise ValueError(
                f"input_table must be sorted by cycle ascending, found {cur} after {prev} at row {idx}"
            )
        if cur != prev:
            bounds.append((start, idx - start))
            start = idx
            prev = cur
    bounds.append((start, len(cycles) - start))
    return bounds


def _build_cycle_row_dicts(
    input_table: pa.Table,
    bounds: list[tuple[int, int]],
) -> list[list[dict[str, Any]]]:
    names = input_table.schema.names
    cols = [input_table[name].to_pylist() for name in names]
    n_cols = len(names)
    per_cycle: list[list[dict[str, Any]]] = []
    for offset, length in bounds:
        rows: list[dict[str, Any]] = []
        for row_idx in range(offset, offset + length):
            rows.append({names[c]: cols[c][row_idx] for c in range(n_cols)})
        per_cycle.append(rows)
    return per_cycle


def run_batch(plan: ringstate.Plan, input_table: pa.Table) -> tuple[pa.Table, float]:
    t0 = time.perf_counter()
    engine = ringstate.BatchEngine.build(plan)
    out = engine.eval(input_table)
    elapsed = time.perf_counter() - t0
    return out, elapsed


def run_stream(plan: ringstate.Plan, input_table: pa.Table) -> tuple[pa.Table, float]:
    bounds = _cycle_slice_bounds(input_table)
    t0 = time.perf_counter()
    engine = ringstate.StreamEngine.build(plan)
    chunks = [engine.step(input_table.slice(offset, length)) for offset, length in bounds]
    out = pa.concat_tables(chunks)
    elapsed = time.perf_counter() - t0
    return out, elapsed


def run_live(plan: ringstate.Plan, input_table: pa.Table) -> tuple[pa.Table, float]:
    bounds = _cycle_slice_bounds(input_table)
    per_cycle_rows = _build_cycle_row_dicts(input_table, bounds)
    t0 = time.perf_counter()
    engine = ringstate.LiveEngine.build(plan)
    chunks: list[pa.Table] = []
    for cycle_rows in per_cycle_rows:
        for row in cycle_rows:
            preview = engine.put(row)
            if not isinstance(preview, dict):
                raise TypeError(
                    f"LiveEngine.put must return dict preview, got {type(preview).__name__}"
                )
        committed = engine.commit()
        if committed.num_rows != len(cycle_rows):
            active_ids = {row["engine_id"] for row in cycle_rows}
            committed_ids = committed["engine_id"].to_pylist()
            keep_indices = [
                idx for idx, eid in enumerate(committed_ids) if eid in active_ids
            ]
            committed = committed.take(keep_indices)
        chunks.append(committed)
    out = pa.concat_tables(chunks)
    elapsed = time.perf_counter() - t0
    return out, elapsed


def _assert_keys_aligned(actual: pa.Table, oracle: pa.Table, label: str) -> None:
    if actual.num_rows != oracle.num_rows:
        raise AssertionError(
            f"{label}: row count mismatch actual={actual.num_rows} vs oracle={oracle.num_rows}"
        )
    if actual["engine_id"].to_pylist() != oracle["engine_id"].to_pylist():
        raise AssertionError(f"{label}: engine_id column order mismatch against oracle")
    if actual["cycle"].to_pylist() != oracle["cycle"].to_pylist():
        raise AssertionError(f"{label}: cycle column order mismatch against oracle")


def compare_against_oracle(
    actual: pa.Table,
    oracle: pa.Table,
    sensors: tuple[str, ...] = ACTIVE_SENSORS,
    features: tuple[str, ...] = VERIFIED_FEATURES,
    window: int = WINDOW,
) -> list[FeatureParityStats]:
    _assert_keys_aligned(actual, oracle, "oracle-comparison")
    cycles = oracle["cycle"].to_pylist()
    engines = oracle["engine_id"].to_pylist()
    n_rows = oracle.num_rows

    oracle_var_by_sensor: dict[str, list[float | None]] = {
        sensor: oracle[f"{sensor}__variance"].to_pylist() for sensor in sensors
    }

    results: list[FeatureParityStats] = []
    for feature in features:
        rtol, atol = _tolerances_for(feature)
        cells_checked = 0
        warmup_null_ok = 0
        missing_matches = 0
        constant_window_rvalue_zero = 0
        max_abs_err = 0.0
        max_rel_err = 0.0
        mismatches = 0
        first_mismatch: str | None = None

        for sensor in sensors:
            col_name = f"{sensor}__{feature}"
            act_vals: list[float | None] = actual[col_name].to_pylist()
            ora_vals: list[float | None] = oracle[col_name].to_pylist()
            var_vals = oracle_var_by_sensor[sensor]

            for row_idx in range(n_rows):
                cells_checked += 1
                cyc = cycles[row_idx]
                a = act_vals[row_idx]
                b = ora_vals[row_idx]
                a_miss = _is_missing(a)
                b_miss = _is_missing(b)

                if cyc < window:
                    if a_miss and b_miss:
                        warmup_null_ok += 1
                        missing_matches += 1
                    else:
                        mismatches += 1
                        if first_mismatch is None:
                            first_mismatch = (
                                f"{col_name}[row={row_idx}, {engines[row_idx]}, cycle={cyc}]: "
                                f"warmup expected missing, got actual={a!r}, oracle={b!r}"
                            )
                    continue

                if a_miss and b_miss:
                    missing_matches += 1
                    continue

                if (
                    feature == "linear_trend_rvalue"
                    and a_miss
                    and not b_miss
                    and b == 0.0
                    and var_vals[row_idx] == 0.0
                ):
                    constant_window_rvalue_zero += 1
                    missing_matches += 1
                    continue

                if a_miss != b_miss:
                    mismatches += 1
                    if first_mismatch is None:
                        first_mismatch = (
                            f"{col_name}[row={row_idx}, {engines[row_idx]}, cycle={cyc}]: "
                            f"missingness mismatch actual={a!r}, oracle={b!r}"
                        )
                    continue

                assert a is not None and b is not None
                abs_err = abs(a - b)
                denom = max(abs(a), abs(b))
                rel_err = abs_err / denom if denom > 0.0 else abs_err
                max_abs_err = max(max_abs_err, abs_err)
                max_rel_err = max(max_rel_err, rel_err)

                if abs_err > atol + rtol * denom:
                    mismatches += 1
                    if first_mismatch is None:
                        first_mismatch = (
                            f"{col_name}[row={row_idx}, {engines[row_idx]}, cycle={cyc}]: "
                            f"actual={a!r} vs oracle={b!r} "
                            f"(abs_err={abs_err:.3e}, rel_err={rel_err:.3e})"
                        )

        results.append(
            FeatureParityStats(
                feature=feature,
                cells_checked=cells_checked,
                warmup_null_ok=warmup_null_ok,
                missing_matches=missing_matches,
                constant_window_rvalue_zero=constant_window_rvalue_zero,
                max_abs_err=max_abs_err,
                max_rel_err=max_rel_err,
                mismatches=mismatches,
                first_mismatch=first_mismatch,
                passed=(mismatches == 0),
            )
        )

    return results


def compare_engine_tables(
    lhs: pa.Table,
    rhs: pa.Table,
    lhs_name: str,
    rhs_name: str,
    columns: tuple[str, ...],
    rtol: float = ENGINE_PARITY_RTOL,
    atol: float = ENGINE_PARITY_ATOL,
) -> EngineParitySummary:
    _assert_keys_aligned(lhs, rhs, f"{lhs_name}-vs-{rhs_name}")
    n_rows = lhs.num_rows
    cells_checked = 0
    max_abs_err = 0.0
    max_rel_err = 0.0
    mismatches = 0
    first_mismatch: str | None = None

    for col in columns:
        lhs_vals: list[float | None] = lhs[col].to_pylist()
        rhs_vals: list[float | None] = rhs[col].to_pylist()
        for row_idx in range(n_rows):
            cells_checked += 1
            a = lhs_vals[row_idx]
            b = rhs_vals[row_idx]
            a_miss = _is_missing(a)
            b_miss = _is_missing(b)
            if a_miss and b_miss:
                continue
            if a_miss != b_miss:
                mismatches += 1
                if first_mismatch is None:
                    first_mismatch = (
                        f"{col}[row={row_idx}]: {lhs_name}={a!r} vs {rhs_name}={b!r}"
                    )
                continue
            assert a is not None and b is not None
            abs_err = abs(a - b)
            denom = max(abs(a), abs(b))
            rel_err = abs_err / denom if denom > 0.0 else abs_err
            max_abs_err = max(max_abs_err, abs_err)
            max_rel_err = max(max_rel_err, rel_err)
            if abs_err > atol + rtol * denom:
                mismatches += 1
                if first_mismatch is None:
                    first_mismatch = (
                        f"{col}[row={row_idx}]: {lhs_name}={a!r} vs {rhs_name}={b!r} "
                        f"(abs_err={abs_err:.3e}, rel_err={rel_err:.3e})"
                    )

    return EngineParitySummary(
        lhs_name=lhs_name,
        rhs_name=rhs_name,
        cells_checked=cells_checked,
        max_abs_err=max_abs_err,
        max_rel_err=max_rel_err,
        mismatches=mismatches,
        first_mismatch=first_mismatch,
        passed=(mismatches == 0),
    )


def _load_artifacts(
    data_dir: Path = DATA_DIR,
) -> tuple[pa.Table, pa.Table]:
    input_path = data_dir / "fd001_input.feather"
    oracle_path = data_dir / "fd001_oracle.feather"

    if not oracle_path.exists():
        raise FileNotFoundError(
            f"Oracle file not found: {oracle_path}. "
            "Run generate_oracle.py first."
        )

    with pa_ipc.open_file(input_path) as reader:
        input_table = reader.read_all()
    with pa_ipc.open_file(oracle_path) as reader:
        oracle_table = reader.read_all()
    return input_table, oracle_table


def canonical_columns_sha256(table: pa.Table, feature_cols: tuple[str, ...]) -> str:
    """Compute canonical IEEE-754 SHA-256 digest matching verify_parity.ts."""
    digest = hashlib.sha256()
    qnan_le = struct.pack("<Q", 0x7FF8000000000000)
    pack_f64 = struct.Struct("<d").pack
    for col in feature_cols:
        for val in table[col].to_pylist():
            if val is None:
                digest.update(b"\x00")
            else:
                digest.update(b"\x01")
                digest.update(qnan_le if math.isnan(val) else pack_f64(val))
    return digest.hexdigest()


def run_parity(
    data_dir: Path = DATA_DIR,
) -> tuple[
    int,
    list[FeatureParityStats],
    list[EngineParitySummary],
    dict[str, float],
    dict[str, str],
]:
    input_table, oracle_table = _load_artifacts(data_dir)
    sensors = ACTIVE_SENSORS
    window = WINDOW

    script = build_dsl_script(sensors=sensors, window=window)
    t_compile0 = time.perf_counter()
    plan = ringstate.compile(script)
    compile_sec = time.perf_counter() - t_compile0

    lean_res = plan.verify_lean()
    if not lean_res.passed:
        raise AssertionError(f"Lean 4 verification failed: {lean_res.issues}")

    batch_table, batch_sec = run_batch(plan, input_table)
    stream_table, stream_sec = run_stream(plan, input_table)
    live_table, live_sec = run_live(plan, input_table)

    feature_cols = tuple(
        f"{sensor}__{feature}" for sensor in sensors for feature in VERIFIED_FEATURES
    )

    oracle_stats = compare_against_oracle(
        batch_table,
        oracle_table,
        sensors=sensors,
        features=VERIFIED_FEATURES,
        window=window,
    )
    engine_checks = [
        compare_engine_tables(batch_table, stream_table, "Batch", "Stream", feature_cols),
        compare_engine_tables(batch_table, live_table, "Batch", "Live", feature_cols),
        compare_engine_tables(stream_table, live_table, "Stream", "Live", feature_cols),
    ]
    timings = {
        "compile": compile_sec,
        "batch": batch_sec,
        "stream": stream_sec,
        "live": live_sec,
    }
    digests = {
        "batch": canonical_columns_sha256(batch_table, feature_cols),
        "stream": canonical_columns_sha256(stream_table, feature_cols),
        "live": canonical_columns_sha256(live_table, feature_cols),
    }
    return input_table.num_rows, oracle_stats, engine_checks, timings, digests


def _format_report(
    n_rows: int,
    oracle_stats: list[FeatureParityStats],
    engine_checks: list[EngineParitySummary],
    timings: dict[str, float],
    digests: dict[str, str],
) -> str:
    n_outputs = len(ACTIVE_SENSORS) * len(oracle_stats)

    lines = [
        f"NASA C-MAPSS FD001 x tsfresh Parity ({n_rows:,} rows x {len(ACTIVE_SENSORS)} sensors x {len(oracle_stats)} features = {n_outputs} outputs, W={WINDOW})",
        "Lean 4 Verification: PASSED",
        "",
        f"{'Feature Family':<32} {'Max Abs Err':>12} {'Max Rel Err':>12} {'Missing OK':>11} {'Status':>8}",
        "-" * 79,
    ]
    for st in oracle_stats:
        status = "PASS" if st.passed else f"FAIL({st.mismatches})"
        lines.append(
            f"{st.feature:<32} {st.max_abs_err:>12.3e} {st.max_rel_err:>12.3e} "
            f"{st.missing_matches:>11,d} {status:>8}"
        )
        if st.first_mismatch is not None:
            lines.append(f"  -> {st.first_mismatch}")

    lines.extend(
        [
            "",
            "Internal 3-Engine Parity (Batch == Stream == Live, rtol=1e-11, atol=1e-11):",
        ]
    )
    for chk in engine_checks:
        status = "PASS" if chk.passed else f"FAIL({chk.mismatches})"
        lines.append(
            f"  {chk.lhs_name:<6} vs {chk.rhs_name:<6}: "
            f"max_abs={chk.max_abs_err:.3e}, max_rel={chk.max_rel_err:.3e}, "
            f"cells={chk.cells_checked:,d} [{status}]"
        )
        if chk.first_mismatch is not None:
            lines.append(f"    -> {chk.first_mismatch}")

    lines.extend(
        [
            "",
            "Canonical Output SHA-256 (7,220,850 cells):",
            f"  BatchEngine  (Python) : {digests['batch']}",
            f"  StreamEngine (Python) : {digests['stream']}",
            f"  LiveEngine   (Python) : {digests['live']}",
            "",
            "Wall-Clock Timing (Python Native):",
            f"  ringstate compile : {timings['compile']:8.3f} s",
            f"  BatchEngine       : {timings['batch']:8.3f} s",
            f"  StreamEngine      : {timings['stream']:8.3f} s",
            f"  LiveEngine        : {timings['live']:8.3f} s",
        ]
    )

    return "\n".join(lines)


def main() -> int:
    n_rows, oracle_stats, engine_checks, timings, digests = run_parity(DATA_DIR)
    print(_format_report(n_rows, oracle_stats, engine_checks, timings, digests))

    all_ok = all(s.passed for s in oracle_stats) and all(c.passed for c in engine_checks)
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
