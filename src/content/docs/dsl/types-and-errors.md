---
title: RingState Type System, Streaming Admission & Diagnostics
description: RingState's converged type system, compile-time promotion and FFI boundary rules, explicit non-goals, E100–E402 compile diagnostics, E501 LSP hint, and OfflineOnly admission rules.
tags:
  - dsl
  - lean
---

**RingState enforces a converged type system and streaming admission checks at compile time.** It accepts only zero-copy Arrow-compatible scalar and flat column types, and catches undeclared columns, invalid types, unsupported idioms, and offline/lookahead dependencies via `E100–E402` diagnostics and the LSP `Information` hint `E501` (`severity = 3`) before producing a `Plan`. See [Built-in Language Service (LSP)](/ringstate-docs/dsl/lsp/) for live diagnostics and editor integration.

## 1. Converged Type System

Every RingState computation preserves input row count and emits new columns for each timestamp cross-section or input record. To support zero-copy Arrow memory layout, static memory planning, and bit-exact batch/stream parity, the engine accepts a converged set of scalar and flat column types:

| Type family | Allowed types | Supported operations |
| --- | --- | --- |
| Signed integers | `Int8`, `Int16`, `Int32`, `Int64`, `Int128` | Arithmetic, bitwise `&` / `\|` / `^` / `~`, comparisons, rolling windows, ranking, row-preserving group aggregates, casts |
| Unsigned integers | `UInt8`, `UInt16`, `UInt32`, `UInt64`, `UInt128` | Same as above; unary negation `-x` fails at compile time with `E401` |
| Floating point | `Float32`, `Float64` | Full math, stats, rolling, regression, option pricing, and cross-sectional operators |
| Fixed-point decimal | `Decimal(p, s)` with `1 <= p <= 38` and `s <= p` | Exact arithmetic, comparisons, row-preserving group aggregates; transcendental functions promote to `Float64` |
| Boolean | `Bool` | Three-valued Kleene logic (`and` / `or` / `not`, XOR via `!=`), conditionals `if(...)`, `row_any` / `row_all` |
| Date & time | `Date`, `Time`, naive or `UTC` `Datetime("ms"\|"us"\|"ns")`, `Duration("ms"\|"us"\|"ns")` | Comparisons, shifts, cumulative extrema and forward fill, date/duration arithmetic, `dt_*` extraction, `range` frame bounds and sort keys; `key time` accepts only `Int64`, `Int32`, `Date`, and naive or `UTC` `Datetime("ms"\|"us"\|"ns")` (passing `Time` or `Duration` triggers `E205`) |
| Read-only text / categorical | `String`, `Categorical` | Read-only only: `.over` grouping keys (`key entity` accepts `String` or `Categorical`), `==` / `!=`, sorting, `lag`, `ffill` / `bfill` / `first` / `last` / `n_unique` / `count` / `is_in` / `if` / `coalesce` |
| Flat struct | Flat `Struct([...])` | Pass-through, `if`, `lag`, `is_null` / `is_not_null`, `coalesce`; disallowed as grouping keys, sort keys, or numeric inputs; `BatchEngine` only |

### Compile-Time Promotion and FFI Boundary Rules

- Mixed numeric types (such as `Int64 + Float64`) or mixed time units (such as `Datetime("ms")` with `Duration("us")`) insert explicit `Cast` nodes at compile time to widen to a common dtype. Runtime kernels always execute over homogeneous arrays.
- `cast(x, Type)` defaults to `strict=true` (`Checked` mode, returning an error on overflow). Pass `strict=false` to return `null` on overflow.
- Date arithmetic follows fixed rules: `Date - Date` returns `Duration("ms")`; `Date ± Duration` uses `i128` floor division toward negative infinity to avoid remainder ambiguity on negative dates.
- Cross-language FFI schema constraints:
  - `Time` columns accept `Time64(ns)` only (no second, millisecond, or microsecond precision).
  - `Timestamp` columns accept `ms`, `us`, or `ns` units only (no `Second`).
  - `Decimal(p, s)` must satisfy `1 <= p <= 38` and `s <= p`.

## 2. Rejected Types and Syntax

The compiler rejects these constructs with structured diagnostic codes and fix hints:

- Nested, binary, and opaque types: `List`, `Array`, `Binary`, `Map`, `Object`, `Extension`, nested `Struct`, and non-`UTC` timezone-aware `Datetime` return `E204`. Both `schema { ... }` and all engines accept naive or `UTC` timestamps written as `Datetime("ms"|"us"|"ns")` or `Datetime("ms"|"us"|"ns", "UTC")`; any other timezone returns `E204`.
- Non-compute namespaces: `.str`, `.list`, `.arr`, `.bin`, `.map`, `.ext`, and `.meta` return `E201`.
- Unsupported syntax, dynamic UDFs, and SQL: Polars/dot-method syntax, uppercase/legacy aliases, `sql_expr`, `map_elements`, `map_batches`, `rolling_map`, and timezone/calendar-offset methods return `E203` with an exact canonical syntax hint; `&&`, `||`, `!`, and chained comparisons (`a < b < c`) return `E100`; integer bitwise operators (`&`, `|`, `^`, `~`) on `Bool` return `E401`.
- Row-changing relational and reshape operators: `join`, `filter`, row-collapsing `group_by().agg()`, `pivot`, `melt`, `explode`, and `unique`. Handle these in upstream preprocessing; use `.over(...)` whenever you need group statistics broadcast onto every row without changing row count.

## 3. Compile-Time Diagnostic Reference

Every compile error includes a `line:col` location and a `hint` suggestion. Both Python and TypeScript raise these as `RingStateError`:

```text
E202 [line 4:10]: rolling_mean(...) requires an explicit .over(...) partition specification
  hint: add .over("symbol") for time-series windows or .over("timestamp") for cross-sectional windows
```

| Code | Category | Common cause | How to fix |
| --- | --- | --- | --- |
| `E100` | Syntax error | Unclosed parentheses or braces, C-style `&&` / `\|\|` / `!`, chained comparison `a < b < c`, malformed `for` / `fn` syntax (including `fn` using reserved names `formula` / `schema` / `key`, non-`let`/`const` statements in a `fn` block, direct/mutual recursion, or exceeding `MAX_FN_DEPTH = 32` / `MAX_FN_EXPANSIONS = 10,000`), external `const` using `{var}` template name or placed inside `for`, misspelled keyword argument, `min_samples > window`, or window/shift out of bounds (including `rolling_pivot_*` with `right + 1 > 16,777,216`) | Check the reported line/col, use `and` / `or` / `not`, check `for` / `fn` placement and expansion limits, external `const` placement, argument names, and window bound constraints |
| `E201` | Disallowed namespace | Calling `.str.*`, `.list.*`, `.arr.*`, `.bin.*`, `.map.*`, `.ext.*`, or `.meta.*` | `String` / `Categorical` columns are read-only keys; clean text or unnest lists before passing data to RingState |
| `E202` | Missing explicit `.over(...)` | Omitting `.over(...)` on a rolling, shift, cumulative, expanding, rank, group-aggregate, or composite sugar operator (such as `cross_under`, `rolling_rising`, `rolling_falling`, `rolling_pivot_high`, `rolling_pivot_low`); attaching `.over(...)` to an expression with no window ops; or passing an unattached window expression as a `fn` argument | Add `.over("symbol")` for time-series ops, or `.over("timestamp")` / `.over(["timestamp", "sector"])` for cross-sectional ops; bind window arguments to `fn` via `let` or attach `.over(...)` explicitly |
| `E203` | Unsupported / removed operator or method | Using unsupported dot-method or legacy/uppercase syntax, forward-calling a user `fn` before its definition, calling `sql_expr`, `map_elements`, `map_batches`, `rolling_map`, passing `adjust=true` / `ignore_nulls=false` to EWM, or passing a custom `frame=` to `rolling_pivot_high` / `rolling_pivot_low` | Follow the diagnostic `hint` to the canonical lowercase `snake_case` function name; move `fn` declarations above call sites; remove custom `frame=` on `rolling_pivot_*`—see [Operators](/ringstate-docs/dsl/operators/) |
| `E204` | Unsupported data type | Input schema or `cast()` uses `List`, `Array`, `Binary`, `Map`, `Object`, `Extension`, nested `Struct`, or non-`UTC` timezone-aware `Datetime`, or an external `const` uses `Int128` / `UInt128` / `Struct` / `List[Bool]` | `schema { ... }`, `BatchEngine`, `StreamEngine`, and `LiveEngine` accept only naive or `"UTC"` `Datetime("ms"\|"us"\|"ns")`; drop non-`UTC` timezones, flatten nested columns, or use a supported external const type before compiling |
| `E205` | Missing schema, keys, or external const | Missing `schema { ... }`, empty `schema {}`, missing `key entity` / `key time`, empty key name, identical entity and time keys, invalid key dtype (e.g., `Time` / `Duration` for `key time`, or non-`String` / `Categorical` for `key entity`), or missing required external `const` | Declare a non-empty top-level `schema { ... }` with valid keys and pass all declared external `const` values to `compile()` |
| `E301` | Unknown identifier | Bare identifier not previously bound by `let`, `const`, or `export` (e.g., writing `close` instead of `$close`), implicitly capturing an outer `let` or `for` variable inside a `fn` body, key column missing from schema, undeclared or internal-override external `const` name, or undeclared list name in `is_in` / `for` | Prefix input columns with `$` (e.g., `$close`); pass outer variables needed by `fn` as formal parameters; check column/const spelling and casing, and avoid overriding internal `const X = ...` |
| `E302` | Duplicate binding | Duplicate output name, `let` / `const` / external `const` / `fn` in the same scope, user `fn` colliding with a built-in operator or shadowing a formal parameter / local binding, duplicate `schema { ... }` block, or duplicate column in `schema` | Rename the conflicting binding or `fn`, merge into one `schema { ... }` block without duplicate columns, or check `for` loop `{var}` expansion names |
| `E401` | Type mismatch | Numeric arithmetic on `String`, bitwise `&` / `\|` / `^` / `~` on `Bool`, passing a non-orderable type to `rolling_rising` / `rolling_falling`, incompatible `if` branch types, wrong argument dtype, external `const` type/range/tagged-temporal mismatch, or using a `List[T]` external const as a scalar | Use `and` / `or` / `not` (`!=` for Bool XOR), check input column and external const types, and add an explicit `cast(x, Float64)` where needed |
| `E402` | Decimal overflow | Compile-time constant, external `Decimal(p, s)` const, or operation exceeds 38 digits of precision or scale bounds | Adjust precision/scale or cast to `Float64` where appropriate |
| `E501` | Offline execution hint | LSP detects lookahead shifts, backward fills, non-entity time-series partitions, or custom window frames (`severity = 3`, i.e., `Information`) | Does not block compilation; the script still compiles as an `OfflineOnly` plan for `BatchEngine`. Rewrite as causal streaming logic to load into `StreamEngine` / `LiveEngine` |

## 4. `OfflineOnly` Conditions and Streaming Admission

`compile()` succeeds on scripts containing offline or lookahead operations and marks the resulting `Plan` as `OfflineOnly` (`plan.is_streaming == False`). Any of these five conditions triggers `OfflineOnly`:

1. Lookahead shifts: `lag(x, n)` with `n < 0`.
2. Backward fills and interpolation: `bfill(x)` or `interpolate(x)`.
3. Non-entity time-series partitions: a rolling, shift, or cumulative operator whose `.over(...)` partition key is not the declared `key entity`.
4. Time-key-free cross-sections: a cross-sectional `rank` or broadcast group aggregate whose `.over(...)` partition does not include the declared `key time`.
5. Explicit sorting or custom window frames: `.over(...)` with `order_by=` or a custom `frame=` (`rows(...)`, `range(...)`, or `groups(...)`).

Passing an `OfflineOnly` plan to `StreamEngine.build(plan)` or `LiveEngine.build(plan)`, or compiling directly with `stream()` / `live()`, raises `RingStateError`:

```text
plan requires offline execution and cannot run in streaming mode
```

Check `plan.is_streaming` (or `plan.isStreaming` in TypeScript) first. Remove the offline or lookahead dependency using the five rules above to run in streaming mode, or switch to `BatchEngine`.
