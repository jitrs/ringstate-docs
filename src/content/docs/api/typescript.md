---
title: RingState TypeScript / WASM API Reference (ringstate-ts)
description: Complete ringstate-ts WASM API reference covering init, compile, stream, live, Plan, StreamEngine, LiveEngine, Timestamp unit behavior, and WASM memory cleanup.
tags:
  - typescript
  - streaming
---

`ringstate-ts` is a WebAssembly SDK for modern browsers, Node.js, and Bun ESM. Installing it pulls in its runtime dependencies and `apache-arrow@^21.0.0`.

```ts
import {
  init,
  compile,
  stream,
  live,
  analyzeScript,
  complete,
  hover,
  signatureHelp,
  listOperators,
  Plan,
  StreamEngine,
  LiveEngine,
  RingStateError,
  type CompileOptions,
  type LeanVerification,
  type ConstInput,
  type TableInput,
  type LiveRowInput,
  type ColumnValues,
  type WasmInput,
  type LspDiagnostic,
  type LspCompletionItem,
  type LspHover,
  type LspParamInfo,
  type LspSignatureHelp,
  type LspOperatorDoc,
} from "ringstate";
```

The WASM build exposes `Plan`, `StreamEngine`, and `LiveEngine` only (no native `BatchEngine`). To compute over a full multi-entity, multi-timestamp history table in the browser, Node.js, or Bun, pass the entire history table directly to `streamEng.step(historyTable)`.

## Usage Notes

1. `plan.outputSchema` includes the `entityCol` and `timeCol` key columns with fields sorted alphabetically. Both the Arrow `Table` returned by `step()`, `commit()`, and `commitAt()` and the plain JS object `Record<string, unknown>` returned by `put()` contain only the script's exported output bindings (no key columns), ordered as declared in the script.
2. `plan.inputSchema` is pruned to the key columns and the columns actually referenced by the script. Across all input formats, `step()` and `put()` follow the same Rust core validation rules: unreferenced extra columns are ignored silently, while missing required columns or dtype mismatches throw `RingStateError` from the Rust core. `LiveEngine.put()` also requires the key columns and all referenced columns; partial-column updates are not supported.
3. `LiveEngine.put()` returns a plain JS object `Record<string, unknown>` as a single-entity live preview in which cross-sectional output columns are always `null`. Calling `commit()` when the current cycle has no pending `put()` updates throws `RingStateError`; use `commitAt(ts)` to advance an empty cycle. Calling `step()` while uncommitted `put()` updates exist throws `RingStateError` without modifying internal state.
4. Stream and Live key and column constraints: `timeCol` accepts only `Int64`, `Int32`, `Date32`, and naive or `UTC` `Timestamp(ms|us|ns)`. `entityCol` must be a non-null `String` or Arrow dictionary-encoded string (`Dictionary`) column, not a plain JS object. `Struct` columns are supported only by the native `BatchEngine` and are unavailable in WASM.

## Initialization: `init(wasmInput?)`

Before calling `compile`, `stream`, `live`, or any other engine API, call `init()` once asynchronously. Top-level `await init()` is supported in ESM modules:

```ts
export type WasmInput = BufferSource | Response | WebAssembly.Module;

export async function init(wasmInput?: WasmInput): Promise<void>;
```

- Calling `await init()` with no arguments detects the runtime automatically: it reads the bundled `pkg/ringstate_ffi_bg.wasm` via `node:fs/promises` in Node.js and Bun, and loads it via `fetch()` in browsers. Repeated no-arg calls are idempotent.
- When Vite, Webpack, Cloudflare Workers, or another bundler needs a custom `.wasm` URL, or when you want to pass a `WebAssembly.Module`, `ArrayBuffer`, or `Response`, supply `wasmInput` explicitly:

```ts
// Custom URL for Vite / browser bundlers
import wasmUrl from "ringstate/pkg/ringstate_ffi_bg.wasm?url";
import { init } from "ringstate";

await init(await fetch(wasmUrl));

// Precompiled Module environments such as Cloudflare Workers
// import wasmModule from "ringstate/pkg/ringstate_ffi_bg.wasm";
// await init(wasmModule);
```

## Compile Options and Input Types

### `CompileOptions`

```ts
export interface CompileOptions {
  readonly fastMath?: boolean;
  readonly optIterLimit?: number | null;
  readonly optNodeLimit?: number | null;
  readonly consts?: Readonly<Record<string, ConstInput>>;
}
```

- `fastMath`: Defaults to `false`, preserving IEEE-754 and `Decimal` rounding behavior. Setting it to `true` lets the compiler apply floating-point multiplication associativity and distributivity rewrites.
- `optIterLimit` / `optNodeLimit`: Positive integers override the default compile-time optimizer iteration and node limits. Passing `null`, `undefined`, or `0` keeps the built-in defaults.
- `consts`: Optional record of external compile-time constants declared in the script via `const <NAME>: <Type>`. Supports `boolean`, `number`, `bigint`, `string` (also parsed exactly for `Decimal(p, s)`), `Date` (converted by UTC calendar day to a tagged `Date` const), homogeneous arrays, `BigInt64Array` for `List[Int64]`, `Float64Array` for `List[Float64]`, and empty `[]` for any `List[T]`. `-0` is passed as `Float64` / `List[Float64]` to preserve the `-0.0` sign bit; invalid `Date` and overflowing `bigint` throw `RangeError`; `Date` objects cannot coerce to `Int64` / `Datetime` / `Duration` (`E401`); `Date`, `Time`, `Datetime`, and `Duration` also accept raw physical-unit integer `number` or `bigint`; `Decimal(p, s)` rejects floating-point `number` (`E401`).

### `TableInput`: for `StreamEngine.step` and `LiveEngine.step`

```ts
export type ColumnValues = ArrayLike<unknown> | Iterable<unknown>;

export type TableInput =
  | Table
  | RecordBatch
  | Uint8Array
  | Readonly<Record<string, ColumnValues>>
  | ReadonlyArray<Record<string, unknown>>;
```

A `Uint8Array` is forwarded directly into WASM as a raw Arrow IPC Stream buffer. A columnar object whose values are matching `TypedArray` instances (such as `Float64Array`, `BigInt64Array`, or `Int32Array`) takes the zero-conversion fast path. See [Data Inputs](/ringstate-docs/examples/inputs/) for complete examples of every input format.

### `LiveRowInput`: for `LiveEngine.put`

```ts
export type LiveRowInput =
  | Table
  | RecordBatch
  | Map<string, unknown>
  | StructRow
  | Record<string, unknown>
  | object;
```

### `Timestamp` and `Date32` Unit Behavior

When writing Arrow `Timestamp` columns from JS objects or arrays, unit conversion depends on the value type:

- `Date` instances and safe-integer epoch-ms `number` values scale automatically to the target column unit (`MILLISECOND`, `MICROSECOND`, or `NANOSECOND`). For example, a `TimestampMicrosecond` column multiplies millisecond inputs by `1000n`.
- `bigint` and `BigInt64Array` values are written verbatim in the target column's physical unit without scaling. For `TimestampMicrosecond` or `TimestampNanosecond` columns, scale `bigint` and `BigInt64Array` values to microseconds or nanoseconds yourself.
- In `LiveEngine.commitAt(ts)`, the `ts: bigint` argument is not scaled and must match the physical unit of `timeCol`: epoch milliseconds, microseconds, or nanoseconds for `Timestamp(ms|us|ns)`, or integer days since `1970-01-01` for `Date32`.

## Compile and Factory Functions

```ts
export function compile(
  script: string,
  options?: CompileOptions,
): Plan;

export function stream(
  script: string,
  options?: CompileOptions,
): StreamEngine;

export function live(
  script: string,
  options?: CompileOptions,
): LiveEngine;
```

Every script must declare `schema { ... }`, `key entity = "..."`, and `key time = "..."` at the top level. Missing any of them throws `RingStateError` with code `E205`.

`stream()` and `live()` compile a temporary `Plan`, build the engine, and call `plan.free()` automatically in a `finally` block.

## Shared Metadata and WASM Memory Management

Each engine instance holds isolated single-threaded state and creates no internal global thread pool. Instances can run safely in parallel across browser Web Workers, Node.js or Bun Worker Threads, or isolated requests. `Plan`, `StreamEngine`, and `LiveEngine` all expose these members:

| Member | Type | Description |
| --- | --- | --- |
| `inputSchema` | `Schema` | Pruned minimal input schema containing the key columns and columns referenced by the script |
| `outputSchema` | `Schema` | Full output schema containing the key columns and all output bindings, sorted alphabetically by field name |
| `entityCol` | `string` | Name of the entity key column |
| `timeCol` | `string` | Name of the time key column |
| `free()` | `void` | Explicitly releases the underlying object in WASM linear memory |

WebAssembly objects live in linear heap memory, so the JavaScript garbage collector cannot track their real footprint. Call `.free()` explicitly when you finish with a `Plan`, `StreamEngine`, or `LiveEngine`, such as inside `try / finally` or a React `useEffect` cleanup callback:

```ts
await init();

const plan = compile(script);
const eng = LiveEngine.build(plan);
plan.free(); // Safe to free the Plan once the engine is built

try {
  // Call eng.step(...) / eng.put(...) / eng.commit()
} finally {
  eng.free();
}
```

## `Plan`

```ts
export class Plan {
  get inputSchema(): Schema;
  get outputSchema(): Schema;
  get entityCol(): string;
  get timeCol(): string;
  get isStreaming(): boolean;
  verifyLean(): LeanVerification;
  free(): void;
}
```

### Formal Verification: `LeanVerification`

`plan.verifyLean()` runs automated Lean 4 formal verification directly inside the WASM core to check DAG acyclicity, strict typing, and point-in-time causality of the compiled plan, returning a read-only `LeanVerification` object:

```ts
export interface LeanVerification {
  readonly passed: boolean;
  readonly issues: string[];
}
```

- `passed`: `true` when verification passes; `false` when any check fails.
- `issues`: List of diagnostic messages when verification fails; empty array `[]` when verification passes.

```ts
const plan = compile(script);
const check = plan.verifyLean();
if (!check.passed) {
  throw new Error(`Formal verification failed: ${check.issues.join("; ")}`);
}
```

## `StreamEngine`

```ts
export class StreamEngine {
  static build(plan: Plan): StreamEngine;
  static compile(script: string, options?: CompileOptions): StreamEngine;
  step(ticks: TableInput): Table;
  plan(): Plan;
  // Plus shared metadata properties and free()
}
```

- `build(plan)`: If `plan.isStreaming` is `false`, throws `RingStateError` with the message `"plan requires offline execution and cannot run in streaming mode"`.
- `step(ticks)`: Accepts one or more complete timestamp cross-sections in strictly ascending time order and returns an `apache-arrow` `Table` containing only the exported output bindings in script declaration order.
- `plan()`: Returns a reusable `Plan` handle sharing the current engine's compiled artifact. Pass it to `LiveEngine.build(...)` or another `StreamEngine`, then call `plan.free()` when done.

## `LiveEngine`

```ts
export class LiveEngine {
  static build(plan: Plan): LiveEngine;
  static compile(script: string, options?: CompileOptions): LiveEngine;

  step(ticks: TableInput): Table;
  put<T = Record<string, unknown>>(row: LiveRowInput): T;
  commit(): Table;
  commitAt(ts: bigint): Table;
  plan(): Plan;

  get numEntities(): bigint;
  // Plus shared metadata properties and free()
}
```

- `step(ticks)`: Advances state by one or more complete cross-sections. Throws `RingStateError` without mutating internal state if uncommitted `put()` updates exist.
- `put<T = Record<string, unknown>>(row)`: Inserts or revises one entity's snapshot for the current cycle and returns a one-row plain JS object (keyed by exported output bindings, excluding key columns, with `null` in all cross-sectional columns). Common types use the compact binary single-row wire codec to return native JS scalars directly, while `Decimal`, `Int128`, and `UInt128` fall back to Arrow IPC. Scalar mapping: `Bool` → `boolean`, `Int8..32`/`UInt8..32`/`Float32`/`Float64` and `Date` (epoch days) → `number`, `Int64`/`UInt64`/`Time`/`Datetime`/`Duration` → `bigint`, `String`/`Categorical` → `string`, null → `null`. Each call must include the key columns and all columns referenced by the script; partial-column updates are not supported. Extra columns are ignored silently, while missing required columns or dtype mismatches throw `RingStateError`. Multiple `put()` calls for the same entity before `commit()` do not advance window counts more than once.
- `commit()`: Commits all pending entity updates for the current cycle, fills absent entities with `null`, and returns the committed cross-section `Table`. Throws `RingStateError` if no `put()` updates are pending.
- `commitAt(ts: bigint)`: Commits the current cycle at the explicit `bigint` timestamp, useful for advancing an empty cycle with no incoming updates. `ts` must match the physical unit of `timeCol`.
- `plan()`: Returns a reusable `Plan` handle sharing the current engine's compiled artifact for `StreamEngine.build(...)` or another `LiveEngine`. Call `plan.free()` when done.
- `numEntities`: Returns the number of entities currently tracked by the engine as a `bigint`.

### Complete Example: `step`, `put`, `commit`, and `commitAt`

```ts
import { init, compile, LiveEngine } from "ringstate";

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
const liveEng = LiveEngine.build(plan);
plan.free();

try {
  // 1. Warm up history by stepping full cross-sections
  const s1 = liveEng.step([
    { timestamp: 1n, symbol: "A", close: 10.0 },
    { timestamp: 1n, symbol: "B", close: 20.0 },
  ]);
  const s2 = liveEng.step([
    { timestamp: 2n, symbol: "A", close: 11.0 },
    { timestamp: 2n, symbol: "B", close: 19.0 },
  ]);

  // 2. Repeated put revisions in one cycle: returns a plain JS object; cs_rank is always null
  liveEng.put({ timestamp: 3n, symbol: "A", close: 11.5 });
  const preview = liveEng.put({ timestamp: 3n, symbol: "A", close: 12.1 });
  console.log("preview cs_rank:", preview.cs_rank); // null
  liveEng.put({ timestamp: 3n, symbol: "B", close: 20.9 });
  const f3 = liveEng.commit();

  // 3. Continue with put + commit, then advance an empty cycle with commitAt(ts)
  liveEng.put({ timestamp: 4n, symbol: "A", close: 13.31 });
  liveEng.put({ timestamp: 4n, symbol: "B", close: 22.99 });
  const f4 = liveEng.commit();

  // No entities reported at t=5, so advance the empty cycle with commitAt(5n)
  const f5 = liveEng.commitAt(5n);
  console.log("s1/s2/f3/f4/f5 rows:", s1.numRows, s2.numRows, f3.numRows, f4.numRows, f5.numRows);
} finally {
  liveEng.free();
}
```

## Language Service and Operator Catalog

Call `await init()` once before using any function below. Under the hood, these functions invoke the isomorphic pure-Rust language-service core directly for real-time static diagnostics, context-aware completion and hover docs (`$col`, built-in operators, user `fn`, and local bindings), parameter signature help, and operator catalog queries. All `byteOffset` arguments are UTF-8 byte offsets. See [Built-in Language Service (LSP)](/ringstate-docs/dsl/lsp/) for full capabilities and the AI agent closed-loop workflow.

```ts
export function analyzeScript(script: string): LspDiagnostic[];
export function complete(script: string, byteOffset: number): LspCompletionItem[];
export function hover(script: string, byteOffset: number): LspHover | null;
export function signatureHelp(script: string, byteOffset: number): LspSignatureHelp | null;
export function listOperators(): LspOperatorDoc[];
```

The 6 exported read-only interfaces are:

| Type | Fields |
| --- | --- |
| `LspDiagnostic` | `code`, `severity` (`1`=Error / `2`=Warning / `3`=Information / `4`=Hint), `startByte`, `endByte`, `line`, `col`, `message`, `hint` |
| `LspCompletionItem` | `label`, `kind`, `detail`, `documentation`, `insertText` |
| `LspHover` | `contentsMarkdown`, `startByte`, `endByte` |
| `LspParamInfo` | `label`, `documentation` |
| `LspSignatureHelp` | `label`, `documentation`, `parameters`, `activeParameter` |
| `LspOperatorDoc` | `name`, `aliases`, `category`, `signature`, `summary`, `overPolicy`, `streaming`, `parameters` |

The package `bin` field also provides the `ringstate-lsp` CLI entrypoint, which exposes diagnostics, completion, hover, and signature help over standard stdio JSON-RPC 2.0.

## Error Handling: `RingStateError`

Compile-time diagnostics cover `E100`, `E201`–`E205`, `E301`–`E302`, and `E401`–`E402`, while the LSP offline hint code is `E501`. Both compile-time and runtime errors from the core engine are wrapped in `RingStateError`, which extends `Error` with `err.name === "RingStateError"`. In JS `consts`, invalid `Date` or overflowing `bigint` throws `RangeError`, and mixed-type arrays or unsupported values throw `TypeError`. Common runtime errors include loading an `OfflineOnly` plan into a streaming engine, missing required columns, column dtype mismatches, calling `step()` with uncommitted `put()` updates, calling `commit()` with no pending updates, and non-monotonic timestamps:

```ts
const badScript = `
schema { timestamp: Int64, symbol: String, close: Float64 }
key entity = "symbol"
key time = "timestamp"
export bad = rolling_mean($close, 5)
`;

try {
  const eng = stream(badScript);
} catch (err) {
  if (err instanceof RingStateError) {
    console.error("RingState error:", err.message); // includes E202 line/column and fix hint
  }
}
```
