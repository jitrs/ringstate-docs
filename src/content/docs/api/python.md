---
title: RingState Python API Reference (ringstate-py)
description: Complete ringstate-py API reference covering compile, batch, stream, live, Plan, BatchEngine, StreamEngine, LiveEngine, ringstate.lsp, and RingStateError.
tags:
  - python
  - streaming
---

`ringstate-py` exposes RingState through native bindings for Python `>= 3.11` with prebuilt wheels for Python 3.11–3.14. Its only runtime dependency is `pyarrow>=21.0`.

```python
import ringstate as rs
```

Public exports include `compile`, `batch`, `stream`, `live`, `Plan`, `LeanVerification`, `BatchEngine`, `StreamEngine`, `LiveEngine`, and `RingStateError`. Language-service APIs live under the `ringstate.lsp` submodule.

## Usage Notes

1. `plan.output_schema` includes the `entity_col` and `time_col` key columns and sorts fields alphabetically. Both the `pyarrow.Table` returned by `eval()`, `step()`, `commit()`, and `commit_at()` and the `dict[str, Any]` returned by `put()` contain only exported output bindings (no key columns), ordered as declared in the script.
2. `plan.input_schema` is pruned to the key columns plus columns actually referenced by the script. Across all input formats, `eval()`, `step()`, and `put()` share the same Rust-side validation rules: unused extra columns are ignored silently, while missing required columns or dtype mismatches raise `RingStateError`. `LiveEngine.put()` requires the key columns and every referenced column; partial-column updates are not supported.
3. `LiveEngine.put()` returns a native `dict[str, Any]` single-entity live preview where cross-sectional columns are always `None`. Calling `commit()` when no `put()` updates are pending raises `RingStateError`; use `commit_at(ts)` to close an empty period. Calling `step()` while uncommitted `put()` updates are pending raises `RingStateError` without modifying internal state.
4. Stream / Live key and dtype limits: `time_col` accepts only `Int64`, `Int32`, `Date32`, or naive / `UTC` `Timestamp(ms|us|ns)`. `entity_col` must be a non-null `String` or Arrow dictionary-encoded string column (`Dictionary`, not Python `dict`). `Struct` columns are supported only on `BatchEngine`.

## Compilation and Factory Functions

### `compile(...) -> Plan`

Compiles a DSL script containing `schema { ... }` and `key` declarations into an immutable `Plan` that can be reused across multiple engine instances:

```python
def compile(
    script: str,
    *,
    fast_math: bool = False,
    opt_iter_limit: int | None = None,
    opt_node_limit: int | None = None,
    consts: Mapping[str, Any] | None = None,
) -> Plan
```

Parameters:

- `script`: RingState DSL script with top-level `schema { ... }`, `key entity = "..."`, and `key time = "..."` declarations. Missing any of them raises `RingStateError` with code `E205`.
- `fast_math`: Defaults to `False` to preserve IEEE-754 float and `Decimal` rounding. Set to `True` to enable float multiplication associativity and distributivity rewrites.
- `opt_iter_limit` / `opt_node_limit`: Optional compile-time optimizer iteration and node caps. Positive integers override built-in defaults; `None` or `0` keeps the defaults.
- `consts`: Optional mapping of external compile-time constants declared in the script via `const <NAME>: <Type>`. Keys must be `str` (non-`str` keys raise `TypeError`). Supports `bool`, `int`, `float`, finite `decimal.Decimal`, `datetime.date` (not `datetime.datetime`), timezone-naive `datetime.time`, `str`, and homogeneous `list`/`tuple` of `int`, `float`, or `str` (empty lists match any `List[T]`). `datetime.date` and `datetime.time` are tagged temporal values and raise `E401` when passed to non-matching types; `datetime.datetime` raises `TypeError`, and timezone-aware `datetime.time` raises `ValueError`. `Date`, `Time`, `Datetime`, and `Duration` also accept raw physical-unit `int` values; `Decimal(p, s)` accepts `Decimal`, `str`, or `int` and rejects `float` (`E401`).

### Shorthand Factory Functions

Each helper is equivalent to calling `compile(...)` followed by the corresponding engine's `.build(plan)`:

```python
rs.batch(script, *, fast_math=False, opt_iter_limit=None, opt_node_limit=None, consts=None) -> BatchEngine
rs.stream(script, *, fast_math=False, opt_iter_limit=None, opt_node_limit=None, consts=None) -> StreamEngine
rs.live(script, *, fast_math=False, opt_iter_limit=None, opt_node_limit=None, consts=None) -> LiveEngine
```

## Shared Metadata Properties

`Plan`, `BatchEngine`, `StreamEngine`, and `LiveEngine` all expose these read-only properties:

| Member | Type | Description |
| --- | --- | --- |
| `.input_schema` | `pyarrow.Schema` | Pruned minimal input schema containing the key columns and referenced columns |
| `.output_schema` | `pyarrow.Schema` | Full output schema containing key columns and all output bindings, sorted alphabetically by field name |
| `.entity_col` | `str` | Resolved entity key column name (e.g., `"symbol"`) |
| `.time_col` | `str` | Resolved time key column name (e.g., `"timestamp"`) |

## `Plan`

An immutable compiled execution plan that can be passed repeatedly to `BatchEngine.build(plan)`, `StreamEngine.build(plan)`, and `LiveEngine.build(plan)` within the same process. Each engine instance is single-threaded with no internal global thread pool; run multiple independent instances from the same `Plan` to parallelize across cores.

| Member | Type | Description |
| --- | --- | --- |
| `plan.is_streaming` | `bool` | `True` when the plan has no lookahead dependencies and can run on `StreamEngine` and `LiveEngine`; `False` when restricted to `BatchEngine` |
| `plan.verify_lean()` | `LeanVerification` | Runs built-in automated Lean 4 formal verification to check DAG acyclicity, strict typing, and point-in-time causality of the compiled plan |

### Formal Verification: `LeanVerification`

`plan.verify_lean()` returns an immutable `LeanVerification` dataclass:

```python
@dataclass(frozen=True)
class LeanVerification:
    passed: bool
    issues: list[str]
```

- `passed`: `True` when the plan passes Lean 4 formal verification (acyclic DAG, complete typing, and strict point-in-time causality); `False` when any check fails.
- `issues`: List of diagnostic messages when verification fails; empty list `[]` when verification passes.

```python
plan = rs.compile(script)
check = plan.verify_lean()
assert check.passed, f"Formal verification failed: {check.issues}"
```

## `BatchEngine`

Offline batch engine for multi-entity, multi-timestamp historical tables, combining vectorized row-wise stages with zero-copy columnar window kernels.

```python
class BatchEngine:
    @classmethod
    def build(cls, plan: Plan) -> BatchEngine: ...

    @classmethod
    def compile(
        cls,
        script: str,
        *,
        fast_math: bool = False,
        opt_iter_limit: int | None = None,
        opt_node_limit: int | None = None,
        consts: Mapping[str, Any] | None = None,
    ) -> BatchEngine: ...

    def eval(self, table: Any) -> pa.Table: ...

    def plan(self) -> Plan: ...
```

`eval(table)` evaluates a full historical table in one pass and returns a `pyarrow.Table` containing only exported output bindings in script declaration order. Accepted inputs include `pyarrow.Table` / `RecordBatch`, `polars.DataFrame`, `pandas.DataFrame`, objects implementing `__arrow_c_stream__` (Arrow PyCapsule) or `.to_arrow()`, 1D NumPy structured arrays, and column dicts—see [Data Inputs](/ringstate-docs/examples/inputs/) for examples. `plan()` returns the shared compiled `Plan`, which can be passed straight to `StreamEngine.build(...)` or `LiveEngine.build(...)` without recompiling.

## `StreamEngine`

Stateful `O(1)` incremental streaming engine that advances one or more full timestamp cross-sections per call.

```python
class StreamEngine:
    @classmethod
    def build(cls, plan: Plan) -> StreamEngine: ...

    @classmethod
    def compile(
        cls,
        script: str,
        *,
        fast_math: bool = False,
        opt_iter_limit: int | None = None,
        opt_node_limit: int | None = None,
        consts: Mapping[str, Any] | None = None,
    ) -> StreamEngine: ...

    def step(self, ticks_table: Any) -> pa.Table: ...

    def plan(self) -> Plan: ...
```

- `build(plan)`: Raises `RingStateError("plan requires offline execution and cannot run in streaming mode")` if `plan.is_streaming` is `False`.
- `step(ticks_table)`: Accepts one or more complete cross-sections in ascending timestamp order, updates ring buffers and accumulator state, and returns a `pyarrow.Table` in script declaration order.
- `plan()`: Returns the reusable `Plan` held by the engine for building `BatchEngine` or `LiveEngine` instances.

## `LiveEngine`

Stateful engine supporting real-time single-entity updates and batched cross-section commits via `step` (history replay), `put` (single-entity preview/revision), and `commit` / `commit_at` (period close).

```python
class LiveEngine:
    @classmethod
    def build(cls, plan: Plan) -> LiveEngine: ...

    @classmethod
    def compile(
        cls,
        script: str,
        *,
        fast_math: bool = False,
        opt_iter_limit: int | None = None,
        opt_node_limit: int | None = None,
        consts: Mapping[str, Any] | None = None,
    ) -> LiveEngine: ...

    def step(self, ticks_table: Any) -> pa.Table: ...
    def put(self, row: Any) -> dict[str, Any]: ...
    def commit(self) -> pa.Table: ...
    def commit_at(self, ts: int) -> pa.Table: ...
    def plan(self) -> Plan: ...

    @property
    def num_entities(self) -> int: ...
```

- `step(ticks_table)`: Advances state by one or more full cross-sections, matching `StreamEngine.step` (commonly used for startup warmup). Raises `RingStateError` without mutating state if uncommitted `put()` updates are pending.
- `put(row)`: Inserts or revises one entity's snapshot for the current period and returns a one-row preview `dict[str, Any]` (keyed by exported output bindings, excluding key columns, with `None` in all cross-sectional columns). Common types use the compact binary single-row wire codec to return native Python scalars directly, while `Decimal`, `Int128`, and `UInt128` fall back to Arrow IPC (`Struct` is `BatchEngine`-only). Scalar mapping: `Date` → `datetime.date`, `Time` → `datetime.time`, `Datetime(ms|us)` → `datetime.datetime`, `Duration(ms|us)` → `datetime.timedelta`, `Datetime(ns)` / `Duration(ns)` (and out-of-range temporal values) → raw physical `int`, `Decimal` → `decimal.Decimal`. Each call must supply the key columns and all referenced columns (no partial updates); extra columns are ignored, and missing columns or dtype mismatches raise `RingStateError`. Calling `put()` multiple times for the same entity before `commit()` overwrites the pending snapshot without advancing window counts. Accepts single-row Arrow / Polars / Pandas tables, `__arrow_c_stream__` PyCapsules or `.to_arrow()` objects, `dict` / `Mapping`, `ctypes.Structure`, Pydantic v1 / v2 `BaseModel`, `@dataclass`, `NamedTuple`, and NumPy structured records.
- `commit()`: Commits all pending entity updates at the current period timestamp, filling missing known entities with `None`, and returns the committed cross-section as a `pyarrow.Table`. Raises `RingStateError` if no `put()` updates are pending.
- `commit_at(ts: int)`: Closes the current period at an explicit integer timestamp `ts`, useful for advancing empty periods with no arrivals. `ts` is not rescaled and must match the physical unit of `time_col`: epoch ms/us/ns for `Timestamp(ms|us|ns)`, or days since `1970-01-01` for `Date32`.
- `plan()`: Returns the reusable `Plan` held by the engine for building `BatchEngine` or `StreamEngine` instances.
- `num_entities`: Total number of active entities currently tracked by the engine.

### End-to-End Example: `step`, `put`, `commit`, and `commit_at`

```python
import ringstate as rs

script = """
schema {
    timestamp: Int64
    symbol: String
    close: Float64
}

key entity = "symbol"
key time = "timestamp"

let ret1 = pct_change($close, 1).over("symbol")
export mom_2 = rolling_mean(ret1, 2).over("symbol")
export cs_rank = rank(mom_2).over("timestamp")
"""

plan = rs.compile(script)

# 1. History warmup: advance full cross-sections with step()
live = rs.LiveEngine.build(plan)
s1 = live.step({"timestamp": [1, 1], "symbol": ["A", "B"], "close": [10.0, 20.0]})
s2 = live.step({"timestamp": [2, 2], "symbol": ["A", "B"], "close": [11.0, 19.0]})
assert s2.column_names == ["mom_2", "cs_rank"]

# 2. Repeated put() revisions and single-entity preview: returns a native dict; cs_rank is always None
p1 = live.put({"timestamp": 3, "symbol": "A", "close": 11.5})
p2 = live.put({"timestamp": 3, "symbol": "A", "close": 12.1})
assert p2["cs_rank"] is None
live.put({"timestamp": 3, "symbol": "B", "close": 20.9})
f3 = live.commit()

# 3. Continue with put() + commit(), then advance an empty period with commit_at(ts)
live.put({"timestamp": 4, "symbol": "A", "close": 13.31})
live.put({"timestamp": 4, "symbol": "B", "close": 22.99})
f4 = live.commit()

# No entity reported at t=5; advance the empty period with commit_at(5)
f5 = live.commit_at(5)
assert f5.num_rows == live.num_entities
```

## Language Service & Operator Catalog: `ringstate.lsp`

`ringstate.lsp` wraps the compiled pure-Rust language-service core directly, offering in-process real-time static analysis, context-aware completion (including `$col` columns, all 181 built-in operators, user `fn`, and local `let`/`const`), hover docs (including `$col` column types and `fn` signatures), parameter signature help, and operator catalog queries. All `byte_offset` arguments are UTF-8 byte offsets. See [Built-in Language Service (LSP)](/ringstate-docs/dsl/lsp/) for full capabilities and the AI agent closed-loop workflow.

```python
from ringstate import lsp

def analyze(script: str) -> list[LspDiagnostic]: ...
def complete(script: str, byte_offset: int) -> list[LspCompletionItem]: ...
def hover(script: str, byte_offset: int) -> LspHover | None: ...
def signature_help(script: str, byte_offset: int) -> LspSignatureHelp | None: ...
def list_operators() -> list[LspOperatorDoc]: ...
```

The submodule also exports six read-only dataclasses:

| Type | Fields |
| --- | --- |
| `LspDiagnostic` | `code`, `severity` (`1`=Error / `2`=Warning / `3`=Information / `4`=Hint), `start_byte`, `end_byte`, `line`, `col`, `message`, `hint` |
| `LspCompletionItem` | `label`, `kind`, `detail`, `documentation`, `insert_text` |
| `LspHover` | `contents_markdown`, `start_byte`, `end_byte` |
| `LspParamInfo` | `label`, `documentation` |
| `LspSignatureHelp` | `label`, `documentation`, `parameters`, `active_parameter` |
| `LspOperatorDoc` | `name`, `aliases`, `category`, `signature`, `summary`, `over_policy`, `streaming`, `parameters` |

The CLI entry points `ringstate-lsp` and `python -m ringstate.lsp` run a standard stdio JSON-RPC 2.0 server with diagnostics, completion, hover, and signature help, with no third-party editor plugin dependencies.

## Error Handling: `RingStateError`

Compile-time diagnostics cover `E100`, `E201`–`E205`, `E301`–`E302`, and `E401`–`E402`, plus the `E501` LSP offline hint. Every compile error raises `RingStateError`. Runtime errors also raise `RingStateError`, including loading an `OfflineOnly` plan into a streaming engine, missing required columns, dtype mismatches, calling `step()` with uncommitted `put()` updates, calling `commit()` with no pending updates, and non-monotonic timestamps:

```python
bad_script = """
schema { timestamp: Int64, symbol: String, close: Float64 }
key entity = "symbol"
key time = "timestamp"
export lead1 = lag($close, -1).over("symbol")
"""

try:
    eng = rs.stream(bad_script)
except rs.RingStateError as exc:
    print("Compile or build failed:", exc)
```

Across all input formats, `eval()`, `step()`, and `put()` ignore extra unreferenced columns silently, while missing required columns or dtype mismatches raise `RingStateError` from the Rust engine. Standard `ValueError` or `TypeError` is raised only when the Python input container or `consts` argument itself is invalid (for example, an empty mapping, mismatched column lengths, non-`str` const keys, timezone-aware `datetime.time`, non-finite `Decimal`, or integer overflow).
