"""Generate official tsfresh rolling-window oracle features for NASA C-MAPSS FD001.

Reads the bundled ``fd001_input.feather`` in the current directory (no network
download), runs official ``tsfresh`` (``roll_time_series`` +
``extract_features``) at window ``W = 20``, and writes ZSTD-22 compressed
``fd001_oracle.feather`` into the current directory.

Requirements: ``tsfresh``, ``pandas``, ``pyarrow``.
"""

from __future__ import annotations

import argparse
import importlib
import os
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.ipc as pa_ipc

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

CANONICAL_FEATURES: tuple[str, ...] = (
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
    "last_location_of_maximum",
    "first_location_of_minimum",
    "last_location_of_minimum",
)

FC_PARAMETERS: dict[str, list[dict[str, Any]] | None] = {
    "mean": None,
    "sum_values": None,
    "standard_deviation": None,
    "variance": None,
    "skewness": None,
    "kurtosis": None,
    "minimum": None,
    "maximum": None,
    "absolute_maximum": None,
    "median": None,
    "quantile": [{"q": 0.25}, {"q": 0.75}],
    "abs_energy": None,
    "root_mean_square": None,
    "variation_coefficient": None,
    "mean_change": None,
    "mean_abs_change": None,
    "absolute_sum_of_changes": None,
    "cid_ce": [{"normalize": False}],
    "mean_second_derivative_central": None,
    "linear_trend": [{"attr": "slope"}, {"attr": "intercept"}, {"attr": "rvalue"}],
    "first_location_of_maximum": None,
    "last_location_of_maximum": None,
    "first_location_of_minimum": None,
    "last_location_of_minimum": None,
}

TSFRESH_SUFFIX_TO_CANONICAL: dict[str, str] = {
    "mean": "mean",
    "sum_values": "sum_values",
    "standard_deviation": "standard_deviation",
    "variance": "variance",
    "skewness": "skewness",
    "kurtosis": "kurtosis",
    "minimum": "minimum",
    "maximum": "maximum",
    "absolute_maximum": "absolute_maximum",
    "median": "median",
    "quantile__q_0.25": "quantile_q25",
    "quantile__q_0.75": "quantile_q75",
    "abs_energy": "abs_energy",
    "root_mean_square": "root_mean_square",
    "variation_coefficient": "variation_coefficient",
    "mean_change": "mean_change",
    "mean_abs_change": "mean_abs_change",
    "absolute_sum_of_changes": "absolute_sum_of_changes",
    "cid_ce__normalize_False": "cid_ce",
    "mean_second_derivative_central": "mean_second_derivative_central",
    'linear_trend__attr_"slope"': "linear_trend_slope",
    'linear_trend__attr_"intercept"': "linear_trend_intercept",
    'linear_trend__attr_"rvalue"': "linear_trend_rvalue",
    "first_location_of_maximum": "first_location_of_maximum",
    "last_location_of_maximum": "last_location_of_maximum",
    "first_location_of_minimum": "first_location_of_minimum",
    "last_location_of_minimum": "last_location_of_minimum",
}

DEFAULT_DATA_DIR = Path(".")


def load_input_dataframe(input_path: Path, pd: Any) -> Any:
    if not input_path.exists():
        raise FileNotFoundError(f"Bundled input file not found: {input_path}")
    with pa_ipc.open_file(input_path) as reader:
        table = reader.read_all()

    data: dict[str, Any] = {
        "engine_id": table["engine_id"].to_pylist(),
        "cycle": table["cycle"].to_numpy(zero_copy_only=False),
    }
    for sensor in ACTIVE_SENSORS:
        data[sensor] = table[sensor].to_numpy(zero_copy_only=False)

    df = pd.DataFrame(data)
    df["cycle"] = df["cycle"].astype("int64")
    for sensor in ACTIVE_SENSORS:
        df[sensor] = df[sensor].astype("float64")
    return df


def rename_tsfresh_columns(raw_columns: list[str]) -> dict[str, str]:
    rename_map: dict[str, str] = {}
    for col in raw_columns:
        sensor, sep, suffix = col.partition("__")
        if not sep or sensor not in ACTIVE_SENSORS:
            raise ValueError(f"Unexpected tsfresh column name: {col!r}")
        canonical_feat = TSFRESH_SUFFIX_TO_CANONICAL.get(suffix)
        if canonical_feat is None:
            raise ValueError(f"Unmapped tsfresh feature suffix {suffix!r} in {col!r}")
        rename_map[col] = f"{sensor}__{canonical_feat}"
    return rename_map


def compute_tsfresh_oracle(
    input_df: Any,
    pd: Any,
    tsfresh: Any,
    df_funcs: Any,
    n_jobs: int,
) -> pa.Table:
    df_by_engine = input_df.sort_values(
        ["engine_id", "cycle"], ascending=[True, True]
    ).reset_index(drop=True)

    rolled = df_funcs.roll_time_series(
        df_by_engine,
        column_id="engine_id",
        column_sort="cycle",
        max_timeshift=WINDOW - 1,
        min_timeshift=WINDOW - 1,
        n_jobs=n_jobs,
    )
    rolled = rolled.drop(columns=["engine_id"])
    extracted = tsfresh.extract_features(
        rolled,
        column_id="id",
        column_sort="cycle",
        default_fc_parameters=FC_PARAMETERS,
        disable_progressbar=True,
        n_jobs=n_jobs,
    )

    rename_map = rename_tsfresh_columns(list(extracted.columns))
    extracted = extracted.rename(columns=rename_map)

    expected_feature_cols = [
        f"{sensor}__{feat}"
        for sensor in ACTIVE_SENSORS
        for feat in CANONICAL_FEATURES
    ]
    actual_cols = set(extracted.columns)
    missing = [c for c in expected_feature_cols if c not in actual_cols]
    extra = sorted(actual_cols - set(expected_feature_cols))
    if missing or extra:
        raise RuntimeError(
            f"tsfresh column mismatch: missing={missing[:5]} ({len(missing)}), "
            f"extra={extra[:5]} ({len(extra)})"
        )

    if not isinstance(extracted.index, pd.MultiIndex):
        extracted.index = pd.MultiIndex.from_tuples(
            extracted.index, names=["engine_id", "cycle"]
        )
    else:
        extracted.index = extracted.index.set_names(["engine_id", "cycle"])

    target_index = pd.MultiIndex.from_arrays(
        [input_df["engine_id"].to_numpy(), input_df["cycle"].to_numpy()],
        names=["engine_id", "cycle"],
    )
    aligned = extracted.reindex(target_index)

    warmup_mask = input_df["cycle"].to_numpy() < WINDOW

    arrays: list[pa.Array] = [
        pa.array(input_df["engine_id"].tolist(), type=pa.string()),
        pa.array(input_df["cycle"].to_numpy(dtype="int64"), type=pa.int64()),
    ]
    fields: list[pa.Field] = [
        pa.field("engine_id", pa.string()),
        pa.field("cycle", pa.int64()),
    ]
    for col_name in expected_feature_cols:
        values = aligned[col_name].to_numpy(dtype="float64", copy=False)
        arrays.append(pa.array(values, type=pa.float64(), mask=warmup_mask))
        fields.append(pa.field(col_name, pa.float64()))

    return pa.Table.from_arrays(arrays, schema=pa.schema(fields))


def write_feather_zstd22(table: pa.Table, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    options = pa_ipc.IpcWriteOptions(
        compression=pa.Codec("zstd", compression_level=22)
    )
    with (
        pa.OSFile(str(path), "wb") as sink,
        pa_ipc.new_file(sink, table.schema, options=options) as writer,
    ):
        writer.write_table(table)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Compute official tsfresh oracle features from ./fd001_input.feather."
    )
    parser.add_argument(
        "--n-jobs",
        type=int,
        default=max(1, min(os.cpu_count() or 1, 8)),
        help="Worker processes passed to tsfresh (default: min(cpu_count, 8)).",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    pd = importlib.import_module("pandas")
    tsfresh = importlib.import_module("tsfresh")
    df_funcs = importlib.import_module("tsfresh.utilities.dataframe_functions")

    input_path = DEFAULT_DATA_DIR / "fd001_input.feather"
    oracle_path = DEFAULT_DATA_DIR / "fd001_oracle.feather"

    input_df = load_input_dataframe(input_path, pd)
    oracle_table = compute_tsfresh_oracle(
        input_df=input_df,
        pd=pd,
        tsfresh=tsfresh,
        df_funcs=df_funcs,
        n_jobs=args.n_jobs,
    )

    write_feather_zstd22(oracle_table, oracle_path)

    print(f"Input Feather : {input_path} ({len(input_df)} rows, {input_path.stat().st_size:,} bytes)")
    print(f"Oracle Feather: {oracle_path} ({oracle_table.shape}, {oracle_path.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
