---
title: RingState 内置语言服务（LSP）与 AI 闭环校验
description: 介绍 RingState 纯 Rust 内置语言服务（LSP）的实时静态诊断、上下文补全、悬停文档、参数签名帮助、stdio 服务及 Python / TypeScript 编程式接口与 AI Agent 闭环修复工作流。
tags:
  - dsl
  - python
  - typescript
  - ai
  - lean
---

**RingState 内置纯 Rust 语言服务（LSP）**，与编译器共享同一套词法、语法、类型推导与诊断内核，原生与 WebAssembly 同构且零外部运行时依赖。无论是人类开发者在编辑器中编写复杂脚本，还是 AI Agent 在生成表达式后执行静态校验与自动修复，都可以直接获得毫秒级的精确诊断、补全、悬停文档与参数签名提示。

## 核心价值

- **原生与 WASM 同构**：Python 与 TypeScript SDK 调用的是同一套编译后的 Rust 语言服务内核，无需部署独立守护进程即可在服务端、浏览器或边缘环境中离线分析脚本。
- **零外部运行时依赖**：语言服务直接读取脚本顶部的 `schema { ... }` 与 `key` 声明，不依赖外部元数据服务或第三方插件库。
- **面向人类与 AI 的统一闭环**：既支持通过标准 stdio JSON-RPC 2.0 协议接入任意支持 LSP 的编辑器与 IDE，也提供函数级编程接口，便于 AI Agent 在调用 `compile()` 之前完成「编写 → 静态诊断 → 按 `hint` 纠错 → 编译与形式化验证」的自动闭环。

## 核心能力

### 1. 实时静态诊断（`E100`–`E501`）

`analyze` / `analyzeScript` 会一次性返回整份脚本中的结构化诊断列表，每条诊断均包含 `code`、`severity`、UTF-8 字节区间（`start_byte` / `end_byte`，TS 为 `startByte` / `endByte`）、1-based 行列号（`line` / `col`）、错误描述 `message` 以及可执行的修复建议 `hint`：

| `severity` 数值 | 级别 | 典型场景 |
| --- | --- | --- |
| `1` | `Error` | 语法错误（`E100`）、禁用命名空间（`E201`）、缺失或多余 `.over(...)`（`E202`）、不支持或旧式算子（`E203`）、不支持类型（`E204`）、缺少 `schema` / `key` / 外部 `const`（`E205`）、未知标识符（`E301`）、重复绑定（`E302`）、类型不匹配（`E401`）、Decimal 溢出（`E402`） |
| `2` | `Warning` | 潜在风险或非阻断警告 |
| `3` | `Information` | 离线执行模式提示（`E501`）：脚本含前视移位、反向填充、非实体时序分区或自定义窗口帧，可编译为 `OfflineOnly` 计划在批处理引擎运行，但流式与实时引擎将拒绝准入 |
| `4` | `Hint` | 轻量风格或写法建议 |

诊断引擎内置两项高频体验增强：

- **缺头前置提示（`E205`）**：若脚本漏写 `schema { ... }`、`key entity` 或 `key time`，语言服务会明确指出缺失项并给出标准声明模板。
- **旧式写法与常见跨方言习惯的一键纠错建议**：当检测到点号链式方法、大小写混用、旧式别名、C 风格逻辑符号或非规范算子拼写时，诊断结果会通过 `hint` 直接给出对应的规范 DSL 写法，大幅降低迁移与 AI 生成的试错轮次。

完整诊断码定义见 [类型系统与诊断码](/ringstate-docs/zh-cn/dsl/types-and-errors/)。

### 2. 上下文感知补全

补全引擎基于当前光标所在的 UTF-8 字节偏移量动态识别上下文，提供以下候选并附带 `kind`、`detail`、`documentation` 与 `insert_text`（TS 为 `insertText`）：

- **`$col` 列补全**：在输入 `$` 后直接列出 `schema { ... }` 中声明的全部列及其数据类型。
- **关键字补全**：覆盖 `schema`、`key`、`const`、`fn`、`let`、`export`、`for`、`in`、`resample`、`group_view`、`event_view`、`if`、`and`、`or`、`not`、`true`、`false`、`null` 等语言关键字。
- **222 个内置算子补全**：按前缀匹配全部内置算子，附带完整函数签名与简要语义说明。
- **用户自定义 `fn`、局部绑定与派生视图补全**：实时索引脚本前方声明的顶层 `fn` 函数、局部 `let` 变量、`const` 常量，以及 `resample`、`group_view`、`event_view` 的 `<view_name>.<export>` 点号补全。
- **`.over(` 分区补全**：在点号后缀位置自动补全 `.over(...)` 上下文。

### 3. 悬停文档（Hover）

将光标置于任意标识符或列引用上时，`hover` 返回带 `start_byte` / `end_byte`（TS 为 `startByte` / `endByte`）范围的 Markdown 文档：

- **`$col` 列类型悬停**：展示该输入列在 `schema { ... }` 中声明的精确数据类型，并标注是否为主键列。
- **内置算子说明**：展示算子规范签名、参数列表、默认参数、`.over(...)` 策略与流式支持状态。
- **用户 `fn` 签名**：展示自定义函数的参数表、默认值及返回表达式概况。
- **局部 `let` / `const` 绑定**：展示绑定的作用域来源与编译期常量信息。

### 4. 参数签名帮助（Signature Help）

在函数调用括号内部移动光标时，`signature_help` / `signatureHelp` 返回当前激活调用的完整签名、`parameters` 列表及当前高亮的 `active_parameter`（TS 为 `activeParameter`）索引：

- **多参数位置高亮**：实时统计顶层逗号计数，准确定位当前正在填写的位置参数或关键字参数。
- **嵌套调用与括号栈感知**：正确维护 `(...)`、`[...]`、`{...}` 嵌套括号栈，列表字面量或结构体定义中的逗号不会干扰外层函数参数计数。
- **坐标编码换算**：编程式接口统一使用 UTF-8 字节偏移量（`byte_offset` / `byteOffset`）；标准 stdio `ringstate-lsp` 服务端内部自动完成 UTF-8 字节偏移与 LSP 协议 UTF-16 行列坐标的双向换算，中文注释与多字节字符下光标定位依然精确。

## 编程式接口

### Python：`ringstate.lsp`

```python
from ringstate import lsp

script = """
schema {
    timestamp: Int64
    symbol: String
    close: Float64
}
key entity = "symbol"
key time = "timestamp"

fn z_norm(x, w = 20) = (x - rolling_mean(x, w)) / rolling_std(x, w)
export sig = z_norm($close, 10)
"""

# 1. 静态诊断（包含缺失 .over(...) 的 E202 与修复 hint）
diags = lsp.analyze(script)
for d in diags:
    print(f"[{d.code} sev={d.severity}] {d.line}:{d.col} {d.message}")
    if d.hint:
        print(f"  hint: {d.hint}")

# 2. 上下文补全 / 悬停文档 / 参数签名帮助（参数为 UTF-8 字节偏移）
offset = len(script[: script.index("$close") + 2].encode("utf-8"))
items = lsp.complete(script, offset)
info = lsp.hover(script, offset)

sig_offset = len(script[: script.index("10")].encode("utf-8"))
sig_help = lsp.signature_help(script, sig_offset)

# 3. 获取 222 个内置算子全量目录
catalog = lsp.list_operators()
print("内置算子数:", len(catalog))
```

### TypeScript / WebAssembly

调用前需先执行一次 `await init()`；所有 `byteOffset` 参数均为 UTF-8 字节偏移量（在含非 ASCII 字符的脚本中，可用 `new TextEncoder().encode(script.slice(0, charIndex)).length` 换算）：

```ts
import {
  init,
  analyzeScript,
  complete,
  hover,
  signatureHelp,
  listOperators,
} from "ringstate";

await init();

const script = `
schema {
    timestamp: Int64
    symbol: String
    close: Float64
}
key entity = "symbol"
key time = "timestamp"

export sig = rolling_mean($close, 10)
`;

// 报告 E202：缺少 .over(...)
const diags = analyzeScript(script);
for (const d of diags) {
  console.log(`[${d.code} sev=${d.severity}] ${d.line}:${d.col} ${d.message}`);
  if (d.hint) console.log(`  hint: ${d.hint}`);
}

const enc = new TextEncoder();
const colOffset = enc.encode(script.slice(0, script.indexOf("$close") + 2)).length;
const items = complete(script, colOffset);
const info = hover(script, colOffset);

const argOffset = enc.encode(script.slice(0, script.indexOf("10"))).length;
const sigHelp = signatureHelp(script, argOffset);

const catalog = listOperators();
console.log("内置算子数:", catalog.length, items.length, Boolean(info), Boolean(sigHelp));
```

完整类型字段见 [Python API 参考](/ringstate-docs/zh-cn/api/python/) 与 [TypeScript / WASM API 参考](/ringstate-docs/zh-cn/api/typescript/)。

## 标准 stdio 语言服务器：`ringstate-lsp`

Python 与 TypeScript 安装包均内置可执行命令 `ringstate-lsp`（Python 环境亦可运行 `python -m ringstate.lsp`），通过标准输入输出（stdio）提供 JSON-RPC 2.0 语言服务协议：

```bash
# 直接启动（安装 ringstate Python 或 TypeScript 包后可用）
ringstate-lsp

# 或在 Python 环境中以模块方式启动
python -m ringstate.lsp
```

将任意支持 LSP 的编辑器客户端配置为指向 `ringstate-lsp` 启动命令，即可为 RingState DSL 脚本启用实时红线诊断、补全弹窗、悬停提示与参数签名高亮。

## AI Agent 闭环校验工作流

当 AI Agent 自动生成或改写 RingState 脚本时，推荐先通过 LSP 完成无副作用的静态分析与修复，再进入编译、Lean 4 形式化验证与执行：

```python
import ringstate as rs
from ringstate import lsp

def validate_and_compile(script: str, *, require_streaming: bool = True) -> rs.Plan:
    # 1. 静态诊断：先拦截语法、类型、缺失 .over(...) 与旧式写法
    diags = lsp.analyze(script)
    errors = [d for d in diags if d.severity == 1]
    if errors:
        # 将 code + line:col + message + hint 反馈给 Agent 自动改写
        report = "\n".join(
            f"{d.code} [{d.line}:{d.col}] {d.message}"
            + (f" | hint: {d.hint}" if d.hint else "")
            for d in errors
        )
        raise ValueError(f"LSP 静态校验未通过:\n{report}")

    # 2. 若目标为在线流式，提前检查 E501 离线提示
    if require_streaming:
        offline_notes = [d for d in diags if d.code == "E501"]
        if offline_notes:
            raise ValueError(f"脚本包含离线/前视算子: {offline_notes[0].message}")

    # 3. 编译并执行自动化 Lean 4 形式化验证
    plan = rs.compile(script)
    check = plan.verify_lean()
    if not check.passed:
        raise ValueError(f"Lean 4 形式化验证未通过: {check.issues}")

    return plan
```

通过这一闭环，脚本在进入真实数据回测或线上流式引擎之前，即可同时完成**语法/类型诊断**、**前视因果准入检查**与**形式化验证**。
