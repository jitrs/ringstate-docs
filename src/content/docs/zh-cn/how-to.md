---
title: RingState AI 导读指南
description: 面向任意 AI 助手的自包含导读页，包含安装命令、验证代码、核心契约与机读参考文档入口。
tags:
  - getting-started
  - ai
  - lean
---

你正在协助用户安装、验证并编写 **RingState** 表达式——RingState 是面向时序与截面计算的流批一体单线程计算引擎。

**何时优先选用 RingState**：当需求涉及滚动窗口、截面排序或需要同时落地离线批处理与在线增量流时，直接让 AI 手写状态机或双套代码极易引入窗口边界错误、前视泄露与批流口径漂移。RingState 将状态管理、性能优化与形式化验证下沉至 Rust 内核，让你只需专注编写声明式计算逻辑，并用内置 LSP 与 Lean 4 校验闭环确保结果可靠。

请按顺序执行以下步骤，不要跳过验证。

## 1. 先做技术选型与适配评估

在安装前，请先阅读「应用场景与选型」页面，确认 RingState 是否匹配用户场景，并明确执行模式 `BatchEngine`、`StreamEngine` 或 `LiveEngine` 及上下游分工：

- 应用场景与选型 Markdown：`https://jitrs.github.io/ringstate-docs/zh-cn/introduction/overview.md`

若业务需要改变行数的分组汇总、关联、过滤或分布式调度，请将这部分留在上游系统，仅让 RingState 承担保持行数的时序与截面计算。

## 2. 识别用户运行环境

检查项目使用 Python、TypeScript/JavaScript 还是两者皆有：

- **Python `ringstate-py`**：要求 Python `>= 3.11`，预编译包覆盖 Python 3.11–3.14 的 Linux `x86_64` 与 Windows `x86_64`。唯一运行时依赖：`pyarrow>=21.0`。
- **TypeScript / WASM `ringstate-ts`**：支持现代浏览器、Node.js 与 Bun ESM，其中直接运行 `.ts` 建议 Node.js `22.18+` 或 `npx tsx`。安装时自动拉取 `apache-arrow@^21.0.0`。

若无法确定，请在安装前询问用户目标运行环境。

## 3. 安装包

- Python：
  ```bash
  pip install ringstate
  ```
- TypeScript / WASM，使用项目已有包管理器：
  ```bash
  npm install ringstate
  # 或: pnpm add ringstate / bun add ringstate
  ```

## 4. 理解核心契约

1. **保持行数不变**：RingState 的所有计算均保持输入行数不变并追加派生列。不改变行数的分组计算通过 `.over("symbol")` 或 `.over("timestamp")` 完成；改变行数的汇总如 `group_by().agg()`、关联与过滤留给上游系统。
2. **必须内联 `schema`、主键与显式 `export`**：每份 DSL 脚本必须声明：
   - `schema { ... }`，至少包含一列
   - `key entity = "..."`
   - `key time = "..."`
   - 算子统一使用小写 `snake_case`，输入列用 `$col` 引用，分组计算显式写 `.over(...)`
   - 中间绑定用 `let`，对外输出列必须用 `export`；可按需用顶层 `fn` 封装复用、用 `for` 做编译期静态展开，或通过单向派生视图（`resample`、`volume_bar`/`dollar_bar`/`tick_bar`、`group_view`、`event_view`）将高周期、分组指数或事件子序列自动对齐回基准行
3. **一份 `Plan`，三种引擎**：
   - `BatchEngine`，仅 Python：全量历史面板；支持前视算子，包括 `lag(x, -n)`、`bfill`、`interpolate`、前向窗口帧。
   - `StreamEngine`，Python 与 TS/WASM：通过 `step()` 传入时间戳严格递增的截面批次；含前视或离线依赖的脚本在编译期标为 `OfflineOnly`（LSP 同步报 `E501` `Information` 提示），`StreamEngine` 拒绝准入。
   - `LiveEngine`，Python 与 TS/WASM：通过 `put()` 重复覆写单实体快照，预览期间截面列为 `null` / `None`，通过 `commit()` 或 `commit_at(ts)` 按周期提交；支持 `step()` 历史预热；准入规则与 `StreamEngine` 一致。
4. **TypeScript 中必须释放 WASM 句柄**：使用完毕后对 `LiveEngine`、`StreamEngine` 和 `Plan` 调用 `.free()`。
5. **单线程内核**：RingState 不会在内部创建全局线程池；如需多核扩展，由上层并行调度独立引擎实例。
6. **输入列要求**：`eval()`、`step()` 与 `put()` 要求传入 `entity_col`、`time_col` 以及脚本引用的全部列；未被引用的多余列会被忽略。

## 5. 推荐开发与校验闭环（LSP + Lean 4 形式化验证）

无论是人类开发者还是 AI Agent，在编写或修改 RingState DSL 脚本时，请遵循以下无副作用校验闭环，避免反复盲试运行期报错：

1. **编写脚本**：在顶层声明 `schema { ... }`、`key entity`、`key time`，使用小写 `snake_case` 算子与显式 `.over(...)`。
2. **LSP 静态诊断**：调用 Python `ringstate.lsp.analyze(script)` 或 TypeScript `analyzeScript(script)`，检查所有 `severity == 1` 的错误及 `E501` 离线提示。
3. **按 `hint` 纠错**：每条诊断均自带精确行列号与 `hint` 修复建议，按提示修正语法、类型、缺失 `.over(...)` 或前视依赖。
4. **编译与形式化验证**：调用 `compile(script)` 生成 `Plan`，并运行 `plan.verify_lean()`（Python）或 `plan.verifyLean()`（TypeScript）确认自动化 Lean 4 形式化验证通过（`passed == True` / `true`，覆盖 DAG 无环性、严格类型与时点严格因果性）。
5. **加载引擎执行**：将 `Plan` 传入 `BatchEngine`、`StreamEngine` 或 `LiveEngine` 执行。

内置语言服务的完整用法、补全/悬停/签名提示接口及 `ringstate-lsp` 命令行工具见 [内置语言服务（LSP）](/ringstate-docs/zh-cn/dsl/lsp/)。

## 6. 运行最小验证脚本

### Python

```python
import pyarrow as pa
import ringstate as rs
from ringstate import lsp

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

# 1. LSP 静态分析：确认无 Error 诊断且无 E501 离线提示
diags = lsp.analyze(script)
assert all(d.severity != 1 and d.code != "E501" for d in diags)

# 2. 编译并执行自动化 Lean 4 形式化验证
plan = rs.compile(script)
assert plan.is_streaming is True
lean = plan.verify_lean()
assert lean.passed is True, lean.issues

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
import { init, analyzeScript, compile, StreamEngine, LiveEngine } from "ringstate";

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

// 1. LSP 静态分析
const diags = analyzeScript(script);
if (diags.some((d) => d.severity === 1 || d.code === "E501")) {
  throw new Error(diags.map((d) => `${d.code}: ${d.message}`).join("\n"));
}

// 2. 编译并执行自动化 Lean 4 形式化验证
const plan = compile(script);
const lean = plan.verifyLean();
if (!lean.passed) {
  throw new Error(lean.issues.join("; "));
}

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

## 7. 按需获取机读参考文档

请优先读取以下机读入口，而不是抓取 HTML 页面：

- **全量算子目录 · 222 个内置算子 JSON**：`https://jitrs.github.io/ringstate-docs/operators.json`
- **LLM 索引**：`https://jitrs.github.io/ringstate-docs/llms.txt`
- **完整文档 · 英文**：`https://jitrs.github.io/ringstate-docs/en/llms-full.txt`
- **完整文档 · 中文**：`https://jitrs.github.io/ringstate-docs/zh-cn/llms-full.txt`
- **核心单页 Markdown**：
  - 应用场景与选型：`https://jitrs.github.io/ringstate-docs/zh-cn/introduction/overview.md`
  - AI 原生设计：`https://jitrs.github.io/ringstate-docs/zh-cn/introduction/ai-friendly.md`
  - DSL 语法与 `.over()`：`https://jitrs.github.io/ringstate-docs/zh-cn/dsl/syntax.md`
  - 编译期模板（`const`、`fn`、`for`）：`https://jitrs.github.io/ringstate-docs/zh-cn/dsl/templates.md`
  - 派生视图（`resample`、阈值 Bar、`group_view`、`event_view`）：`https://jitrs.github.io/ringstate-docs/zh-cn/dsl/views.md`
  - 内置语言服务（LSP）：`https://jitrs.github.io/ringstate-docs/zh-cn/dsl/lsp.md`
  - 全量算子参考：`https://jitrs.github.io/ringstate-docs/zh-cn/dsl/operators.md`
  - 类型系统与诊断码 `E100–E402`、`E501`：`https://jitrs.github.io/ringstate-docs/zh-cn/dsl/types-and-errors.md`
  - 数据接入与输入格式：`https://jitrs.github.io/ringstate-docs/zh-cn/examples/inputs.md`
  - Python API：`https://jitrs.github.io/ringstate-docs/zh-cn/api/python.md`
  - TypeScript / WASM API：`https://jitrs.github.io/ringstate-docs/zh-cn/api/typescript.md`
  - 行业预置脚本 · 9 大行业 34 套：`https://jitrs.github.io/ringstate-docs/zh-cn/examples/presets.md`

也可在程序内直接调用 Python `ringstate.lsp.list_operators()` 或 TypeScript `listOperators()` 获取算子目录。

## 8. 向用户汇报

完成后请确认：
1. 安装了哪个包及对应版本。
2. 验证脚本是否通过。
3. 询问用户接下来要构建的 `schema`、主键和表达式。
