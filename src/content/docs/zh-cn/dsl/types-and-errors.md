---
title: RingState 类型系统、离线准入与编译诊断码
description: 介绍 RingState 的收敛类型系统、编译期类型提升与 FFI 边界规则、明确非目标、E100–E402 编译诊断码、E501 LSP 离线提示码以及 OfflineOnly 触发条件清单。
tags:
  - dsl
---

**RingState 在编译期强制执行收敛类型系统与流式准入检查**：仅接受零拷贝 Arrow 兼容的标量与扁平列类型，并在生成 `Plan` 阶段通过 `E100–E402` 诊断码与 LSP `Information` 提示 `E501`（`severity = 3`）提前拦截未声明列、非法类型、已移除的 v1 语法与离线/前视依赖。更多实时诊断与编辑器集成能力见 [内置语言服务（LSP）](/ringstate-docs/zh-cn/dsl/lsp/)。

## 1. 收敛类型系统

RingState 所有计算均保持输入与输出行数一致，按每个时间截面或每条输入记录生成新派生列。为保证零拷贝 Arrow 内存布局、静态内存规划与批流逐位一致，引擎接受一组收敛的标量与扁平列类型：

| 类型家族 | 允许的具体类型 | 支持的操作 |
| --- | --- | --- |
| 有符号整数 | `Int8`, `Int16`, `Int32`, `Int64`, `Int128` | 算术、位运算 `&` / `\|` / `^` / `~`、比较、滚动、排序、不改变行数的分组统计、类型转换 |
| 无符号整数 | `UInt8`, `UInt16`, `UInt32`, `UInt64`, `UInt128` | 同上；一元取负 `-x` 在编译期触发 `E401` |
| 浮点数 | `Float32`, `Float64` | 完整数学、统计、滚动、回归、期权、截面算子 |
| 高精度定点数 | `Decimal(p, s)`，其中 `1 <= p <= 38` 且 `s <= p` | 精确算术、比较、不改变行数的分组统计；超越函数自动提升为 `Float64` |
| 布尔 | `Bool` | 三值 Kleene 逻辑 `and` / `or` / `not`（异或用 `!=`）、条件分支 `if(...)`、`row_any` / `row_all` |
| 时间与日期 | `Date`, `Time`, Naive 无时区或 `UTC` `Datetime("ms"\|"us"\|"ns")`, `Duration("ms"\|"us"\|"ns")` | 比较、移位、累积极值与前向填充、日期与时长加减、`dt_*` 提取、`range` 帧边界与排序键；`key time` 仅允许 `Int64`、`Int32`、`Date` 以及 Naive 或 `UTC` 的 `Datetime("ms"\|"us"\|"ns")`，传入 `Time` 或 `Duration` 触发 `E205` |
| 只读文本 / 分类 | `String`, `Categorical` | 仅只读：`.over` 分组键（`key entity` 接受 `String` 或 `Categorical`）、`==` / `!=` 等值比较、排序、`lag`、`ffill` / `bfill` / `first` / `last` / `n_unique` / `count` / `is_in` / `if` / `coalesce` |
| 扁平结构体 | 扁平 `Struct([...])` | 列透传、`if`、`lag`、`is_null` / `is_not_null`、`coalesce`；不可作为分组键、排序键或数值输入，仅 `BatchEngine` 支持 |

### 编译期类型提升与 FFI 边界规则

- 混合数值类型如 `Int64 + Float64`，或不同时间单位如 `Datetime("ms")` 与 `Duration("us")`，会在编译期插入显式 `Cast` 节点统一到更精细或更宽的类型，运行期内核始终在同构数组上执行。
- `cast(x, Type)` 默认 `strict=true`，采用 `Checked` 严格模式，发生溢出时报错；传入 `strict=false` 在溢出时返回 `null`。
- 日期算术遵循固定规则：`Date - Date` 返回 `Duration("ms")`；`Date ± Duration` 采用 `i128` 向负无穷方向取整的除法，避免负数日期的余数歧义。
- 跨语言 FFI Schema 边界约束：
  - `Time` 列仅接受 `Time64(ns)`，不接受秒、毫秒或微秒时间精度。
  - `Timestamp` 列仅接受 `ms`、`us`、`ns` 三种时间单位，不接受 `Second`。
  - `Decimal(p, s)` 须满足 `1 <= p <= 38` 且 `s <= p`。

## 2. 明确拒绝的类型与语法

以下特性在编译期会被拦截，并返回结构化诊断码与修复提示：

- 嵌套、二进制与不透明类型：`List`、`Array`、`Binary`、`Map`、`Object`、`Extension`，嵌套 `Struct`，以及非 `UTC` 时区的 `Datetime`，触发诊断码 `E204`。DSL 的 `schema { ... }` 与各引擎均接受 Naive 无时区或 `UTC` 时间戳；`schema` 中写为 `Datetime("ms"|"us"|"ns")` 或 `Datetime("ms"|"us"|"ns", "UTC")`，传入其他时区会返回 `E204`。
- 非计算命名空间：`.str`、`.list`、`.arr`、`.bin`、`.map`、`.ext`、`.meta`，触发诊断码 `E201`。
- 已移除的 v1 语法、动态 UDF 与 SQL：Polars/点号方法写法、大写/旧版别名、`sql_expr`、`map_elements`、`map_batches`、`rolling_map` 以及时区/变长日历偏移方法触发 `E203` 并附精确的 v2 迁移提示；C 风格 `&&`、`||`、`!` 与链式比较 `a < b < c` 触发 `E100`；对 `Bool` 使用整数位运算符 `&`、`|`、`^`、`~` 触发 `E401`。
- 会改变行数的关系与重塑算子：多表关联 `join`、按条件过滤行 `filter`、将多行合并为单行的分组汇总 `group_by().agg()`，以及透视 `pivot`、宽表转长表 `melt`、列表拆行 `explode`、去重 `unique`。这类操作属于上游预处理职责；若需在保持行数不变的前提下按分组计算并回填每行，请直接使用原生支持的 `.over(...)`。

## 3. 编译期诊断码排查指南

所有编译错误均携带 `line:col` 行列位置与 `hint` 修复建议，在 Python 与 TypeScript 中统一以 `RingStateError` 抛出：

```text
E202 [line 4:10]: rolling_mean(...) requires an explicit .over(...) partition specification
  hint: add .over("symbol") for time-series windows or .over("timestamp") for cross-sectional windows
```

| 诊断码 | 类别 | 常见原因 | 排查与修复方法 |
| --- | --- | --- | --- |
| `E100` | 语法错误 | 括号或花括号未闭合、C 风格 `&&` / `\|\|` / `!`、链式比较 `a < b < c`、`for` / `fn` 语法错误（含 `fn` 使用保留名 `formula` / `schema` / `key`、代码块出现非 `let`/`const` 语句、直接/间接递归或超过 `MAX_FN_DEPTH = 32` / `MAX_FN_EXPANSIONS = 10,000` 上限）、外部 `const` 使用 `{var}` 模板名或位于非顶层、关键字参数拼写有误、`min_samples > window`、窗口/移位越界（含 `rolling_pivot_*` 的 `right + 1 > 16,777,216`） | 按行列号检查表达式，改用 `and` / `or` / `not`，检查 `for` / `fn` 声明位置与展开深度上限、外部 `const` 声明位置、参数名及窗口边界约束 |
| `E201` | 禁用命名空间 | 调用了 `.str.*`、`.list.*`、`.arr.*`、`.bin.*`、`.map.*`、`.ext.*`、`.meta.*` | `String` / `Categorical` 仅作只读键；文本清洗或列表展开应在送入 RingState 前用外部预处理完成 |
| `E202` | 缺少显式 `.over(...)` | 对滚动、移位、累积、扩展、排序、组内统计回填或复合糖（如 `cross_under`、`rolling_rising`、`rolling_falling`、`rolling_pivot_high`、`rolling_pivot_low`）遗漏了 `.over(...)`；或将 `.over(...)` 附着在不含窗口算子的表达式上；或在 `fn` 实参中传入未绑定 `.over(...)` 的窗口表达式 | 时序算子应显式补充 `.over("symbol")`，截面算子应补充 `.over("timestamp")` 或 `.over(["timestamp", "sector"])`；传给 `fn` 的窗口实参请先用 `let` 绑定或显式附着 `.over(...)` |
| `E203` | 不支持 / 已移除的算子或方法 | 使用已移除的 v1 点号方法或旧版/大写算子名，在定义之前前向调用用户 `fn`，调用 `sql_expr`、`map_elements`、`map_batches`、`rolling_map`，对 EWM 传入 `adjust=true` / `ignore_nulls=false`，或对 `rolling_pivot_high` / `rolling_pivot_low` 传入自定义 `frame=` | 按诊断 `hint` 改为规范 DSL v2 小写 `snake_case` 函数名；将 `fn` 声明移至调用之前；移除 `rolling_pivot_*` 上的自定义 `frame=`，参见 [全量算子参考](/ringstate-docs/zh-cn/dsl/operators/) |
| `E204` | 不支持的数据类型 | 输入 Schema、`cast()` 包含 `List`、`Array`、`Binary`、`Map`、`Object`、`Extension`、嵌套 `Struct` 或非 `UTC` 时区的 `Datetime`，或外部 `const` 声明为 `Int128` / `UInt128` / `Struct` / `List[Bool]` 等不支持类型 | DSL `schema { ... }` 与 `BatchEngine` / `StreamEngine` / `LiveEngine` 均仅接受 Naive 无时区或 `"UTC"` 的 `Datetime("ms"\|"us"\|"ns")`；移除非 `UTC` 时区、展开嵌套列或改用支持的外部常量类型后再编译 |
| `E205` | Schema、主键或外部常量缺失 | 脚本未声明 `schema { ... }`、`schema {}` 为空，未配置 `key entity` / `key time`、键名为空、实体键与时间键同名、主键列类型不合法（例如 `key time` 使用了 `Time` / `Duration`，或 `key entity` 非 `String` / `Categorical`），或未传入脚本声明的必填外部 `const` | 需在脚本顶部声明非空 `schema { ... }` 与合法主键，并在 `compile()` 时补齐所有声明的外部 `const` 值 |
| `E301` | 未知标识符 | 引用了未在前方用 `let` / `const` / `export` 定义的裸标识符（例如输入列 `close` 漏写 `$` 前缀）、`fn` 函数体内隐式捕获了外部 `let` 或 `for` 变量、主键列不在输入 Schema 中、传入了未声明或内部固定 `const` 名，或 `is_in` / `for` 引用了未声明列表名 | 输入列应改用 `$close`；将 `fn` 依赖的外部变量改为形参传入；检查列名、外部常量名拼写与大小写，确认未尝试覆盖带 `=` 的内部 `const` |
| `E302` | 重复绑定 | 同一作用域内重复定义了同名输出列、`let` / `const` / 外部 `const` / `fn`、自定义 `fn` 与内置算子重名或形参/局部绑定重名遮蔽，或脚本内出现重复的 `schema { ... }` 块与同名字段 | 需重命名冲突的绑定或 `fn`、合并为单个 `schema { ... }` 块并去除重复列名，或检查 `for` 循环中 `{var}` 模板是否展开出重名列 |
| `E401` | 类型不匹配 | 例如对 `String` 做数值算术、对 `Bool` 使用 `&` / `\|` / `^` / `~`、`rolling_rising` / `rolling_falling` 传入不可排序类型、`if` 分支类型无法统一、函数参数类型不符、外部 `const` 类型/范围/带标签时间不匹配，或将 `List[T]` 外部常量当作标量使用 | 布尔运算改用 `and` / `or` / `not`（异或用 `!=`），检查输入列与外部常量类型，必要时插入显式 `cast(x, Float64)` |
| `E402` | Decimal 溢出 | 编译期常量、外部 `Decimal(p, s)` 常量或运算精度/标度超过 38 位或越界 | 需调整精度与标度，或在合适位置转换为 `Float64` |
| `E501` | 离线执行提示 | LSP 分析检测到前视移位、反向填充、非实体时序分区或自定义窗口帧（`severity = 3`，即 `Information`） | 不阻断编译，脚本可成功编译为 `OfflineOnly` 计划供 `BatchEngine` 执行；若需加载到 `StreamEngine` / `LiveEngine`，请改写为因果流式表达式 |

## 4. `OfflineOnly` 触发条件与流式模式准入

`compile()` 可以成功编译包含离线操作或前视依赖的脚本，并将产出的 `Plan` 标记为 `OfflineOnly`，此时 `plan.is_streaming == False`。以下任一条件出现时，计划即被判定为 `OfflineOnly`：

1. 前视移位：`lag(x, n)` 中偏移量 `n < 0`。
2. 反向填充与插值：使用 `bfill(x)` 或 `interpolate(x)`。
3. 非实体分区的时序状态算子：滚动窗口、移位或累积算子的 `.over(...)` 分区键不是 `key entity` 声明的实体键。
4. 不含时间键的截面算子：截面 `rank` 或组内统计回填的 `.over(...)` 分区键未包含 `key time` 声明的时间键。
5. 显式排序或自定义窗口帧：`.over(...)` 中使用了 `order_by=` 或自定义 `frame=`，包括 `rows(...)`、`range(...)` 与 `groups(...)`。

若将 `OfflineOnly` 计划传给 `StreamEngine.build(plan)`、`LiveEngine.build(plan)`，或直接通过 `stream()` / `live()` 编译，流式引擎构建阶段会抛出运行期 `RingStateError`：

```text
plan requires offline execution and cannot run in streaming mode
```

遇到该错误时，应先通过 `plan.is_streaming` 或 TypeScript 的 `plan.isStreaming` 确认脚本准入状态，对照上述 5 条规则消除离线或前视依赖后改为因果写法，或改用 `BatchEngine` 执行。
