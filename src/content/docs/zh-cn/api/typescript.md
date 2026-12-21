---
title: RingState TypeScript / WASM API 参考 - ringstate-ts
description: ringstate-ts WASM 完整 API 参考：init、compile、stream、live、Plan、StreamEngine、LiveEngine、Timestamp 单位行为与 WASM 内存释放。
tags:
  - typescript
  - streaming
---

`ringstate-ts` 是面向现代浏览器、Node.js 与 Bun ESM 的 WebAssembly SDK，安装时会自动拉取运行时依赖与 `apache-arrow@^21.0.0`。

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

WASM 端仅暴露 `Plan`、`StreamEngine` 与 `LiveEngine`，不含原生 `BatchEngine`。在浏览器、Node.js 或 Bun 中需要计算多实体多时间点完整历史表时，可以将整张历史表直接传入 `streamEng.step(historyTable)`。

## 调用注意事项

1. `plan.outputSchema` 包含 `entityCol` 与 `timeCol` 主键列，且字段按字母序排列；`step()` / `commit()` / `commitAt()` 返回的 Arrow `Table` 与 `put()` 返回的原生对象 `Record<string, unknown>` 均仅包含脚本导出的输出绑定列，不含主键列，且按脚本声明顺序排列。
2. `plan.inputSchema` 会裁剪为主键列与脚本实际引用到的列。`step()` 与 `put()` 在所有输入格式下均遵循统一的 Rust 内核校验规则：未被引用的多余列会被静默忽略；缺失必需列或列类型不匹配会由 Rust 内核抛出 `RingStateError`。`LiveEngine.put()` 同样要求传入主键列与脚本引用的全部列，不支持部分列更新。
3. `LiveEngine.put()` 返回单行原生 JS 对象 `Record<string, unknown>` 作为单实体实时预览，截面算子输出列此时恒为 `null`；若当前周期没有待提交的 `put()` 更新，直接调用 `commit()` 会抛出 `RingStateError`，空周期需改用 `commitAt(ts)`；若存在未提交的 `put()` 更新，调用 `step()` 会抛出 `RingStateError` 且不修改内部状态。
4. Stream / Live 的主键与列类型约束：`timeCol` 仅支持 `Int64`、`Int32`、`Date32` 以及无时区或 `UTC` 的 `Timestamp(ms|us|ns)`；`entityCol` 必须为非空 `String` 或 Arrow 字典编码字符串列 `Dictionary` 而非 JS 对象；`Struct` 列仅原生 `BatchEngine` 支持，WASM 端不可用。

## 初始化：`init(wasmInput?)`

在调用 `compile`、`stream`、`live` 等任何引擎 API 之前，必须先异步调用一次 `init()`，ESM 模块中支持顶层 `await init()`：

```ts
export type WasmInput = BufferSource | Response | WebAssembly.Module;

export async function init(wasmInput?: WasmInput): Promise<void>;
```

- 无参调用 `await init()` 会自动识别运行环境：在 Node.js 与 Bun 中通过 `node:fs/promises` 读取随包发布的 `pkg/ringstate_ffi_bg.wasm`，在浏览器中通过 `fetch()` 加载。多次无参调用是幂等的。
- 若 Vite、Webpack、Cloudflare Workers 等打包器需要自定义 `.wasm` 路径，或需要直接传入 `WebAssembly.Module`、`ArrayBuffer`、`Response`，可显式传入 `wasmInput`：

```ts
// Vite / 浏览器自定义路径
import wasmUrl from "ringstate/pkg/ringstate_ffi_bg.wasm?url";
import { init } from "ringstate";

await init(await fetch(wasmUrl));

// Cloudflare Workers 等预编译 Module 环境
// import wasmModule from "ringstate/pkg/ringstate_ffi_bg.wasm";
// await init(wasmModule);
```

## 编译选项与输入类型

### `CompileOptions`

```ts
export interface CompileOptions {
  readonly fastMath?: boolean;
  readonly optIterLimit?: number | null;
  readonly optNodeLimit?: number | null;
  readonly consts?: Readonly<Record<string, ConstInput>>;
}
```

- `fastMath`：默认 `false`，保留 IEEE-754 与 `Decimal` 舍入语义；设为 `true` 时允许编译器启用浮点乘法结合律与分配律改写。
- `optIterLimit` / `optNodeLimit`：传入正整数时覆盖默认的编译期优化器迭代步数与节点上限；传入 `null`、`undefined` 或 `0` 时使用内置默认值。
- `consts`：可选对象，向脚本中通过 `const <NAME>: <Type>` 声明的外部编译期常量传值。支持 `boolean`、`number`、`bigint`、`string`、可用于 `Decimal(p, s)` 精确解析的十进制字符串、`Date` 按 UTC 日历天换算为带标签的 `Date` 常量，以及同构数组、`BigInt64Array` 对应 `List[Int64]`、`Float64Array` 对应 `List[Float64]`、空数组 `[]` 可匹配任意 `List[T]`。其中 `-0` 作为 `Float64` / `List[Float64]` 传入并保留 `-0.0` 符号位；无效 `Date` 与越界 `bigint` 抛 `RangeError`；`Date` 对象不可隐式转为 `Int64` / `Datetime` / `Duration`，会报 `E401`；`Date` / `Time` / `Datetime` / `Duration` 也接受按物理单位编码的整数 `number` 或 `bigint`；`Decimal(p, s)` 拒绝浮点 `number`，会报 `E401`。

### `TableInput`：用于 `StreamEngine.step` 与 `LiveEngine.step`

```ts
export type ColumnValues = ArrayLike<unknown> | Iterable<unknown>;

export type TableInput =
  | Table
  | RecordBatch
  | Uint8Array
  | Readonly<Record<string, ColumnValues>>
  | ReadonlyArray<Record<string, unknown>>;
```

传入 `Uint8Array` 时按原始 Arrow IPC Stream 字节流直接透传进 WASM；传入列式对象且列值为匹配的 `TypedArray` 如 `Float64Array`、`BigInt64Array`、`Int32Array` 时走零转换快速路径。各类输入格式的完整示例见 [数据接入与输入格式](/ringstate-docs/zh-cn/examples/inputs/)。

### `LiveRowInput`：用于 `LiveEngine.put`

```ts
export type LiveRowInput =
  | Table
  | RecordBatch
  | Map<string, unknown>
  | StructRow
  | Record<string, unknown>
  | object;
```

### `Timestamp` 与 `Date32` 单位行为

当使用 JS 对象或数组写入 Arrow `Timestamp` 列时，不同值类型的单位换算规则不同：

- `Date` 实例与安全整数 epoch-ms `number` 均会根据目标列时间单位 `MILLISECOND`、`MICROSECOND` 或 `NANOSECOND` 自动缩放，例如 `TimestampMicrosecond` 列会将毫秒值乘以 `1000n`。
- `bigint` 与 `BigInt64Array` 按目标列的原始物理单位直接写入，不做缩放。若目标列为 `TimestampMicrosecond` 或 `TimestampNanosecond`，传入 `bigint` / `BigInt64Array` 时需自行对齐到微秒或纳秒。
- 调用 `LiveEngine.commitAt(ts)` 时，参数 `ts: bigint` 不做单位缩放，必须与 `timeCol` 的物理存储单位保持一致：`Timestamp(ms|us|ns)` 对应纪元毫秒、微秒或纳秒，`Date32` 对应自 `1970-01-01` 起的整数天数。

## 编译与工厂函数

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

脚本顶层必须声明 `schema { ... }`、`key entity = "..."` 与 `key time = "..."`；若缺失任一声明，会抛出包含 `E205` 的 `RingStateError`。

`stream()` 与 `live()` 内部会编译临时 `Plan`、构建引擎，并在 `finally` 中自动调用 `plan.free()` 释放临时计划。

## 公共元数据与 WASM 内存管理

每个引擎实例均采用单线程独立状态模型，不创建内部全局线程池，可在浏览器 Web Worker、Node.js / Bun Worker Threads 或单次请求中安全隔离并发运行。`Plan`、`StreamEngine`、`LiveEngine` 均提供以下成员：

| 成员 | 类型 | 说明 |
| --- | --- | --- |
| `inputSchema` | `Schema` | 裁剪后的最小必需输入 Schema，包含主键列与脚本引用的列 |
| `outputSchema` | `Schema` | 完整输出 Schema，包含主键列与所有输出绑定列，按字段名字母序排列 |
| `entityCol` | `string` | 实体主键列名 |
| `timeCol` | `string` | 时间主键列名 |
| `free()` | `void` | 显式释放 WASM 线性内存中的底层对象 |

WebAssembly 对象分配在线性堆内存中，JavaScript 垃圾回收器无法感知其真实占用。不再使用 `Plan`、`StreamEngine`、`LiveEngine` 时，应显式调用 `.free()`，例如放在 `try / finally` 或 React `useEffect` 清理函数中：

```ts
await init();

const plan = compile(script);
const eng = LiveEngine.build(plan);
plan.free(); // 引擎构建完成后即可释放 Plan

try {
  // 使用 eng.step(...) / eng.put(...) / eng.commit()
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

### 形式化验证：`LeanVerification`

`plan.verifyLean()` 在 WASM 内核中直接执行自动化 Lean 4 形式化验证，校验当前执行计划的 DAG 无环性、严格类型与时点严格因果性，返回只读对象 `LeanVerification`：

```ts
export interface LeanVerification {
  readonly passed: boolean;
  readonly issues: string[];
}
```

- `passed`：为 `true` 表示验证通过；为 `false` 表示存在未通过项。
- `issues`：验证未通过时的诊断说明列表；验证通过时为空数组 `[]`。

```ts
const plan = compile(script);
const check = plan.verifyLean();
if (!check.passed) {
  throw new Error(`形式化验证未通过: ${check.issues.join("; ")}`);
}
```

## `StreamEngine`

```ts
export class StreamEngine {
  static build(plan: Plan): StreamEngine;
  static compile(script: string, options?: CompileOptions): StreamEngine;
  step(ticks: TableInput): Table;
  plan(): Plan;
  // 以及公共元数据属性与 free()
}
```

- `build(plan)`：若 `plan.isStreaming` 为 `false`，抛出消息为 `"plan requires offline execution and cannot run in streaming mode"` 的 `RingStateError`。
- `step(ticks)`：传入一个或多个按时间递增的完整时间戳截面，返回仅含输出绑定列且按脚本声明顺序排列的 `apache-arrow` `Table`。
- `plan()`：返回与当前引擎共享编译结果的可复用 `Plan` 句柄，可直接传给 `LiveEngine.build(...)` 或新建另一个 `StreamEngine`，使用完毕后需调用 `plan.free()` 释放。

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
  // 以及公共元数据属性与 free()
}
```

- `step(ticks)`：按一个或多个完整截面快进状态。若存在未提交的 `put()` 更新，会抛出 `RingStateError` 且不修改内部状态。
- `put<T = Record<string, unknown>>(row)`：写入或修订单实体当前周期快照并返回单行原生 JS 对象（键为脚本导出的输出绑定列，不含主键列，截面算子列此时为 `null`）。常规类型走紧凑二进制单行编解码直出原生标量，`Decimal` / `Int128` / `UInt128` 回退 Arrow IPC；返回标量映射为：`Bool` → `boolean`、`Int8..32`/`UInt8..32`/`Float32`/`Float64` 与 `Date`（纪元天数）→ `number`、`Int64`/`UInt64`/`Time`/`Datetime`/`Duration` → `bigint`、`String`/`Categorical` → `string`、空值 → `null`。每次写入须包含主键列与脚本引用的全部列，不支持部分列更新；多余列静默忽略，缺失必需列或类型不匹配抛出 `RingStateError`。同一实体在 `commit()` 前多次 `put()` 不重复推进窗口计数。
- `commit()`：提交当前周期所有实体的待提交更新，未到达实体自动补 `null`，返回已提交截面 `Table`。若当前周期无任何 `put()` 数据，会抛出 `RingStateError`。
- `commitAt(ts: bigint)`：显式以 `bigint` 时间戳提交当前周期，适合推进无更新到达的空周期；`ts` 需与 `timeCol` 物理存储单位对齐。
- `plan()`：返回与当前引擎共享编译结果的可复用 `Plan` 句柄，便于直接传给 `StreamEngine.build(...)` 或新建另一个 `LiveEngine`，使用完毕后需调用 `plan.free()` 释放。
- `numEntities`：返回引擎当前追踪的实体数，类型为 `bigint`。

### 完整运行示例：`step`、`put`、`commit` 与 `commitAt`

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
  // 1. 历史预热：多次 step 推进完整截面
  const s1 = liveEng.step([
    { timestamp: 1n, symbol: "A", close: 10.0 },
    { timestamp: 1n, symbol: "B", close: 20.0 },
  ]);
  const s2 = liveEng.step([
    { timestamp: 2n, symbol: "A", close: 11.0 },
    { timestamp: 2n, symbol: "B", close: 19.0 },
  ]);

  // 2. 同截面多次 put 修订与单实体预览：返回原生对象，截面列 cs_rank 恒为 null
  liveEng.put({ timestamp: 3n, symbol: "A", close: 11.5 });
  const preview = liveEng.put({ timestamp: 3n, symbol: "A", close: 12.1 });
  console.log("preview cs_rank:", preview.cs_rank); // null
  liveEng.put({ timestamp: 3n, symbol: "B", close: 20.9 });
  const f3 = liveEng.commit();

  // 3. 后续周期继续 put + commit，并推进空周期 commitAt(ts)
  liveEng.put({ timestamp: 4n, symbol: "A", close: 13.31 });
  liveEng.put({ timestamp: 4n, symbol: "B", close: 22.99 });
  const f4 = liveEng.commit();

  // t=5 无任何实体上报时，使用 commitAt(5n) 推进空周期
  const f5 = liveEng.commitAt(5n);
  console.log("s1/s2/f3/f4/f5 rows:", s1.numRows, s2.numRows, f3.numRows, f4.numRows, f5.numRows);
} finally {
  liveEng.free();
}
```

## 语言服务与算子目录

调用下列函数前须先执行一次 `await init()`；底层直接运行同构的纯 Rust 语言服务内核，支持实时静态诊断、`$col` / 内置算子 / 用户 `fn` 与局部绑定的上下文补全与悬停文档、参数签名帮助及算子目录查询，所有 `byteOffset` 参数均为 UTF-8 字节偏移量。完整能力与 AI Agent 闭环工作流见 [内置语言服务（LSP）](/ringstate-docs/zh-cn/dsl/lsp/)。

```ts
export function analyzeScript(script: string): LspDiagnostic[];
export function complete(script: string, byteOffset: number): LspCompletionItem[];
export function hover(script: string, byteOffset: number): LspHover | null;
export function signatureHelp(script: string, byteOffset: number): LspSignatureHelp | null;
export function listOperators(): LspOperatorDoc[];
```

导出的 6 个只读接口类型如下：

| 类型 | 字段 |
| --- | --- |
| `LspDiagnostic` | `code`、`severity`（`1`=Error / `2`=Warning / `3`=Information / `4`=Hint）、`startByte`、`endByte`、`line`、`col`、`message`、`hint` |
| `LspCompletionItem` | `label`、`kind`、`detail`、`documentation`、`insertText` |
| `LspHover` | `contentsMarkdown`、`startByte`、`endByte` |
| `LspParamInfo` | `label`、`documentation` |
| `LspSignatureHelp` | `label`、`documentation`、`parameters`、`activeParameter` |
| `LspOperatorDoc` | `name`、`aliases`、`category`、`signature`、`summary`、`overPolicy`、`streaming`、`parameters` |

包内 `bin` 字段同时提供 `ringstate-lsp` 命令行入口，以标准 stdio JSON-RPC 2.0 协议对外暴露诊断、补全、悬停与签名提示能力。

## 异常处理：`RingStateError`

编译期诊断码覆盖 `E100`、`E201`–`E205`、`E301`–`E302` 与 `E401`–`E402`，LSP 离线提示码为 `E501`。来自底层内核的编译错误与运行期错误均被包装为继承自 `Error` 的 `RingStateError`，且 `err.name === "RingStateError"`；JS 侧 `consts` 遇到无效 `Date` 或越界 `bigint` 抛 `RangeError`，遇到混合类型数组或不支持的值抛 `TypeError`。常见运行期错误包括流式引擎加载 `OfflineOnly` 计划、缺失必需列、列类型不匹配、未提交 `put()` 时调用 `step()`、无待提交更新时调用 `commit()` 以及时间倒退等：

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
    console.error("RingState 错误:", err.message); // 包含 E202 行列号与修复提示
  }
}
```
