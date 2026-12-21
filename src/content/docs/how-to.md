---
title: RingState Guide for AI Assistants
description: Self-contained installation, verification, core contract, and machine-readable reference links for any AI assistant working with RingState.
tags:
  - getting-started
---

You are helping a user install, verify, and write expressions for **RingState** — a single-threaded, unified batch, streaming, and live compute engine for time-series and cross-sectional workloads.

Follow these steps in order. Do not skip verification.

## 1. Evaluate Technical Fit & Select a Mode

Before installing, fetch the overview page to confirm RingState fits the user's workload and to pick the right execution mode (`BatchEngine`, `StreamEngine`, or `LiveEngine`) and upstream/downstream boundary:

- Overview (Markdown): `https://jitrs.github.io/ringstate-docs/introduction/overview.md`

If the workload requires row-changing aggregations, joins, filters, or distributed scheduling, handle those upstream and use RingState only for the row-preserving time-series / cross-sectional calculations.

## 2. Detect the User's Runtime

Check whether the project uses Python, TypeScript/JavaScript, or both:

- **Python (`ringstate-py`)**: Requires Python `>= 3.11` (prebuilt wheels for Python 3.11–3.14 on Linux `x86_64` and Windows `x86_64`). Only runtime dependency: `pyarrow>=21.0`.
- **TypeScript / WASM (`ringstate-ts`)**: Supports modern browsers, Node.js (`22.18+` or `npx tsx` to run `.ts` directly), and Bun ESM. Installs `apache-arrow@^21.0.0` automatically.

If unclear, ask the user which runtime they want before installing.

## 3. Install the Package

- Python:
  ```bash
  pip install ringstate
  ```
- TypeScript / WASM (pick the project's existing package manager):
  ```bash
  npm install ringstate
  # or: pnpm add ringstate / bun add ringstate
  ```

## 4. Understand the Core Contract (Do Not Violate)

1. **Row-preserving only**: Every RingState computation preserves input row count and appends derived columns. Grouped calculations that preserve rows use `.over("symbol")` or `.over("timestamp")`. Row-changing aggregations (`group_by().agg()`), joins, and filters belong upstream.
2. **Inline schema and keys are required**: Every DSL script must declare:
   - `schema { ... }` (at least one column)
   - `key entity = "..."`
   - `key time = "..."`
3. **One `Plan`, three engines**:
   - `BatchEngine` (Python only): full historical panel; allows lookahead operators (`lag(x, -n)`, `bfill`, `interpolate`, forward window frames).
   - `StreamEngine` (Python & TS/WASM): strictly increasing timestamp slices via `step()`. Lookahead operators are rejected at compile time.
   - `LiveEngine` (Python & TS/WASM): repeated single-entity updates via `put()` (cross-section columns are `null`/`None` during preview), finalized per period via `commit()` or `commit_at(ts)`. Supports `step()` for historical warmup.
4. **Always free WASM handles in TypeScript**: Call `.free()` on `LiveEngine`, `StreamEngine`, and `Plan` when done.
5. **Single-threaded core**: RingState never spawns an internal global thread pool. Scale across cores by running independent engine instances in parallel.
6. **Input schemas**: `eval()`, `step()`, and `put()` require `entity_col`, `time_col`, and every column referenced by the script. Extra unreferenced columns are ignored.

## 5. Run a Minimal Verification Check

### Python

```python
import pyarrow as pa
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
assert plan.is_streaming is True

ticks = [
    {"timestamp": [1, 1], "symbol": ["A", "B"], "close": [10.0, 20.0]},
    {"timestamp": [2, 2], "symbol": ["A", "B"], "close": [11.0, 19.0]},
    {"timestamp": [3, 3], "symbol": ["A", "B"], "close": [12.1, 20.9]},
]
full_panel = {
    "timestamp": [1, 1, 2, 2, 3, 3],
    "symbol":    ["A", "B", "A", "B", "A", "B"],
    "close":     [10.0, 20.0, 11.0, 19.0, 12.1, 20.9],
}

batch_out = rs.BatchEngine.build(plan).eval(full_panel)
stream_eng = rs.StreamEngine.build(plan)
stream_out = pa.concat_tables([stream_eng.step(t) for t in ticks])
assert batch_out.equals(stream_out)
print("RingState Python OK:", batch_out.column_names)
```

### TypeScript / WASM

```ts
import { init, compile, StreamEngine, LiveEngine } from "ringstate";

await init();

const script = `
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
`;

const plan = compile(script);
const streamEng = StreamEngine.build(plan);
const s1 = streamEng.step([
  { timestamp: 1n, symbol: "A", close: 10.0 },
  { timestamp: 1n, symbol: "B", close: 20.0 },
]);

const liveEng = LiveEngine.build(plan);
liveEng.put({ timestamp: 1n, symbol: "A", close: 9.8 });
liveEng.put({ timestamp: 1n, symbol: "A", close: 10.0 });
liveEng.put({ timestamp: 1n, symbol: "B", close: 20.0 });
const f1 = liveEng.commit();

console.log("RingState TS/WASM OK:", s1.schema.fields.map((f) => f.name), f1.numRows);

liveEng.free();
streamEng.free();
plan.free();
```

## 6. Fetch Reference Docs Only As Needed

Use these machine-readable endpoints instead of scraping HTML:

- **Operator catalog (167 built-in operators, JSON)**: `https://jitrs.github.io/ringstate-docs/operators.json`
- **Index for LLMs**: `https://jitrs.github.io/ringstate-docs/llms.txt`
- **Full docs (English)**: `https://jitrs.github.io/ringstate-docs/en/llms-full.txt`
- **Full docs (Chinese)**: `https://jitrs.github.io/ringstate-docs/zh-cn/llms-full.txt`
- **Key per-page Markdown docs**:
  - Use cases & mode selection: `https://jitrs.github.io/ringstate-docs/introduction/overview.md`
  - DSL syntax & `.over()`: `https://jitrs.github.io/ringstate-docs/dsl/syntax.md`
  - Operators: `https://jitrs.github.io/ringstate-docs/dsl/operators.md`
  - Types & diagnostics (`E100–E402`, `E501`): `https://jitrs.github.io/ringstate-docs/dsl/types-and-errors.md`
  - Data inputs: `https://jitrs.github.io/ringstate-docs/examples/inputs.md`
  - Python API: `https://jitrs.github.io/ringstate-docs/api/python.md`
  - TypeScript / WASM API: `https://jitrs.github.io/ringstate-docs/api/typescript.md`
  - Industry presets (33 scripts across 9 industries): `https://jitrs.github.io/ringstate-docs/examples/presets.md`

You can also inspect operators programmatically via `ringstate.lsp.list_operators()` (Python) or `listOperators()` (TypeScript).

## 7. Report Back to the User

Confirm:
1. Which package and version were installed.
2. Whether the verification snippet passed.
3. Ask what schema, entity/time keys, and expressions they want to build next.
