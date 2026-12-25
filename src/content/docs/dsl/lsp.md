---
title: RingState Built-in Language Service (LSP) & AI Validation Loop
description: Pure-Rust built-in Language Service (LSP) for RingState DSL — real-time static diagnostics, context-aware completion, hover documentation, signature help, stdio server, programmatic Python / TypeScript APIs, and AI agent closed-loop repair workflows.
tags:
  - dsl
  - python
  - typescript
  - ai
  - lean
---

**RingState ships with a pure-Rust built-in Language Service (LSP)** that shares the exact same lexer, parser, type checker, and diagnostic kernel as the compiler. It runs identically on native targets and WebAssembly with zero external runtime dependencies—serving both human developers in editors/IDEs and AI agents running closed-loop validation and auto-repair before compilation.

## Core Value

- **Native & WebAssembly Parity**: Python and TypeScript SDKs invoke the exact same compiled Rust language-service core, enabling offline script analysis on servers, browsers, and edge runtimes without deploying a separate daemon.
- **Zero External Runtime Dependencies**: The language service reads top-level `schema { ... }` and `key` declarations directly from the script, requiring no external metadata catalog or third-party editor plugin libraries.
- **Unified Human & AI Validation Loop**: Expose standard stdio JSON-RPC 2.0 to any LSP-compatible editor/IDE, or call the programmatic functions directly so AI agents can run **write → static diagnostics → fix via `hint` → compile & formal verification** in a single closed loop.

## Capabilities

### 1. Real-Time Static Diagnostics (`E100`–`E501`)

`analyze` / `analyzeScript` returns a structured list of diagnostics for the entire script. Each entry carries `code`, `severity`, UTF-8 byte offsets (`start_byte` / `end_byte`, TS: `startByte` / `endByte`), 1-based `line` / `col`, `message`, and an actionable `hint`:

| `severity` | Level | Typical Cases |
| --- | --- | --- |
| `1` | `Error` | Syntax errors (`E100`), forbidden namespaces (`E201`), missing or redundant `.over(...)` (`E202`), unsupported or legacy operators (`E203`), unsupported types (`E204`), missing `schema` / `key` / external `const` (`E205`), unknown identifiers (`E301`), duplicate bindings (`E302`), type mismatches (`E401`), Decimal overflow (`E402`) |
| `2` | `Warning` | Non-blocking warnings |
| `3` | `Information` | Offline execution notice (`E501`): the script uses lookahead shifts, backfill/interpolation, non-entity time partitions, or custom window frames; it still compiles as `OfflineOnly` for batch execution, while streaming and live engines reject admission |
| `4` | `Hint` | Lightweight style or authoring suggestions |

Two built-in conveniences accelerate authoring and automated repair:

- **Missing-Header Guidance (`E205`)**: Scripts omitting `schema { ... }`, `key entity`, or `key time` receive targeted diagnostics with ready-to-use declaration templates.
- **One-Shot Migration Hints for Legacy & Cross-Dialect Habits**: When method-chained calls, mixed-case operator names, legacy aliases, C-style logical symbols, or non-canonical spellings are detected, the diagnostic `hint` proposes the exact canonical DSL form to eliminate trial-and-error rounds.

See [Types & Diagnostics](/ringstate-docs/dsl/types-and-errors/) for the full diagnostic code reference.

### 2. Context-Aware Completion

Given a UTF-8 byte offset, completion returns context-sensitive candidates with `kind`, `detail`, `documentation`, and `insert_text` (TS: `insertText`):

- **`$col` Schema Columns**: Typing `$` lists every column declared in `schema { ... }` along with its data type.
- **Keywords**: Covers `schema`, `key`, `const`, `fn`, `let`, `export`, `for`, `in`, `resample`, `group_view`, `event_view`, `if`, `and`, `or`, `not`, `true`, `false`, and `null`.
- **All 222 Built-in Operators**: Prefix-matched with canonical signatures and summaries.
- **User-Defined `fn`, Local Bindings & Derived Views**: Indexes top-level `fn` definitions, local `let` variables, `const` declarations, and `<view_name>.<export>` dot-completion for `resample`, `group_view`, and `event_view` blocks.
- **`.over(` Suffix**: Suggests `.over(...)` at dot-suffix positions.

### 3. Hover Documentation

Placing the cursor on an identifier or column reference returns Markdown documentation with its byte span (`start_byte` / `end_byte`, TS: `startByte` / `endByte`):

- **`$col` Column Types**: Displays the exact type declared in `schema { ... }` and indicates whether the column is an entity or time key.
- **Built-in Operators**: Shows canonical signature, parameter list, defaults, `.over(...)` policy, and streaming support.
- **User `fn` Signatures**: Displays parameter names, defaults, and return expression summary.
- **Local `let` / `const` Bindings**: Shows binding scope and compile-time constant metadata.

### 4. Parameter Signature Help

Inside a function call's parentheses, `signature_help` / `signatureHelp` returns the active call signature, `parameters`, and highlighted `active_parameter` (TS: `activeParameter`) index:

- **Multi-Parameter Highlighting**: Tracks top-level commas to identify the active positional or keyword argument.
- **Nested Call & Bracket Awareness**: Maintains `(...)`, `[...]`, and `{...}` stacks so commas inside nested calls, list literals, or struct definitions never skew outer parameter indices.
- **UTF-8 / UTF-16 Offset Handling**: Programmatic APIs accept UTF-8 byte offsets (`byte_offset` / `byteOffset`), while the stdio `ringstate-lsp` server automatically converts between UTF-8 byte offsets and LSP UTF-16 line/character positions for accurate multi-byte cursor tracking.

## Programmatic APIs

### Python (`ringstate.lsp`)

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

# 1. Static diagnostics (reports E202 for missing .over(...) with a fix hint)
diags = lsp.analyze(script)
for d in diags:
    print(f"[{d.code} sev={d.severity}] {d.line}:{d.col} {d.message}")
    if d.hint:
        print(f"  hint: {d.hint}")

# 2. Completion / hover / signature help (UTF-8 byte offsets)
offset = len(script[: script.index("$close") + 2].encode("utf-8"))
items = lsp.complete(script, offset)
info = lsp.hover(script, offset)

sig_offset = len(script[: script.index("10")].encode("utf-8"))
sig_help = lsp.signature_help(script, sig_offset)

# 3. Full catalog of all 222 built-in operators
catalog = lsp.list_operators()
print("Built-in operators:", len(catalog))
```

### TypeScript / WebAssembly

Call `await init()` once before invoking any language-service function. All `byteOffset` arguments use UTF-8 byte offsets (`new TextEncoder().encode(script.slice(0, charIndex)).length`):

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

// Reports E202: missing .over(...)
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
console.log("Built-in operators:", catalog.length, items.length, Boolean(info), Boolean(sigHelp));
```

See [Python API](/ringstate-docs/api/python/) and [TypeScript / WASM API](/ringstate-docs/api/typescript/) for full type definitions.

## Standard stdio Server (`ringstate-lsp`)

Both Python and TypeScript packages ship the `ringstate-lsp` executable (Python also supports `python -m ringstate.lsp`), speaking standard JSON-RPC 2.0 over stdio:

```bash
# Start directly after installing the Python or TypeScript package
ringstate-lsp

# Or launch via Python module
python -m ringstate.lsp
```

Point any LSP-capable editor client at `ringstate-lsp` to enable live diagnostics, completion popups, hover documentation, and parameter signature help for RingState scripts.

## AI Agent Closed-Loop Validation Workflow

When an AI agent drafts or refactors RingState DSL scripts, run LSP analysis before compilation and automated Lean 4 formal verification:

```python
import ringstate as rs
from ringstate import lsp

def validate_and_compile(script: str, *, require_streaming: bool = True) -> rs.Plan:
    # 1. Static diagnostics: catch syntax, types, missing .over(...), and legacy idioms
    diags = lsp.analyze(script)
    errors = [d for d in diags if d.severity == 1]
    if errors:
        # Feed code + line:col + message + hint back to the agent for automatic rewriting
        report = "\n".join(
            f"{d.code} [{d.line}:{d.col}] {d.message}"
            + (f" | hint: {d.hint}" if d.hint else "")
            for d in errors
        )
        raise ValueError(f"LSP static validation failed:\n{report}")

    # 2. Enforce streaming admissibility early via E501
    if require_streaming:
        offline_notes = [d for d in diags if d.code == "E501"]
        if offline_notes:
            raise ValueError(f"Script requires offline execution: {offline_notes[0].message}")

    # 3. Compile and run automated Lean 4 formal verification
    plan = rs.compile(script)
    check = plan.verify_lean()
    if not check.passed:
        raise ValueError(f"Lean 4 formal verification failed: {check.issues}")

    return plan
```

With this loop, scripts complete **syntax/type diagnostics**, **point-in-time causality admission checks**, and **formal verification** before ever touching real backtest data or a live streaming engine.
