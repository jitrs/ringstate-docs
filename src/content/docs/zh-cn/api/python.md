---
title: RingState Python API 参考 - ringstate-py
description: ringstate-py 完整 API 参考：compile、batch、stream、live、Plan、BatchEngine、StreamEngine、LiveEngine 与 RingStateError。
tags:
  - python
  - streaming
---

`ringstate-py` 通过原生扩展绑定暴露接口，支持 Python `>= 3.11` 并提供 3.11–3.14 预编译包，唯一运行时依赖为 `pyarrow>=21.0`。

```python
import ringstate as rs
```

导出的公开符号包括 `compile`、`batch`、`stream`、`live`、`Plan`、`LeanVerification`、`BatchEngine`、`StreamEngine`、`LiveEngine`、`RingStateError`，语言服务接口通过子模块 `ringstate.lsp` 提供。

## 调用注意事项

1. `plan.output_schema` 包含 `entity_col` 与 `time_col` 主键列，且字段按字母序排列；`eval()` / `step()` / `commit()` / `commit_at()` 返回的 `pyarrow.Table` 与 `put()` 返回的 `dict[str, Any]` 均仅包含脚本导出的输出绑定列，不含主键列，且按脚本声明顺序排列。
2. `plan.input_schema` 会裁剪为主键列与脚本实际引用到的列。`eval()` / `step()` / `put()` 在所有输入格式下均遵循统一的 Rust 内核校验规则：未被引用的多余列会被静默忽略；缺失必需列或列类型不匹配会由 Rust 内核抛出 `RingStateError`。`LiveEngine.put()` 同样要求传入主键列与脚本引用的全部列，不支持部分列更新。
3. `LiveEngine.put()` 返回单行原生字典 `dict[str, Any]` 作为单实体实时预览，截面算子输出列此时恒为 `None`；若当前周期没有任何待提交的 `put()` 更新，直接调用 `commit()` 会抛出 `RingStateError`，空周期需改用 `commit_at(ts)`；若存在未提交的 `put()` 更新，调用 `step()` 会抛出 `RingStateError` 且不修改内部状态。
4. Stream / Live 的主键与列类型约束：`time_col` 仅支持 `Int64`、`Int32`、`Date32` 以及无时区或 `UTC` 的 `Timestamp(ms|us|ns)`；`entity_col` 必须为非空 `String` 或 Arrow 字典编码字符串列 `Dictionary` 而非 Python `dict`；`Struct` 列仅支持 `BatchEngine`。

## 编译与工厂函数

### `compile(...) -> Plan`

将包含 `schema { ... }` 与 `key` 声明的 DSL 脚本编译为不可变的静态执行计划 `Plan`，可重复用于构建多个引擎实例：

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

各参数说明如下：

- `script`：包含顶层 `schema { ... }`、`key entity = "..."` 与 `key time = "..."` 声明的 RingState DSL 脚本字符串。若缺失任一声明，抛出包含 `E205` 的 `RingStateError`。
- `fast_math`：默认 `False`，保留 IEEE-754 浮点与 `Decimal` 舍入语义。设为 `True` 时允许编译器启用浮点乘法结合律与分配律改写。
- `opt_iter_limit` / `opt_node_limit`：可选的编译期优化器迭代步数与节点上限。传入正整数时覆盖内置默认值；传入 `None` 或 `0` 时使用默认值。
- `consts`：可选字典，向脚本中通过 `const <NAME>: <Type>` 声明的外部编译期常量传值。键必须为 `str`，非 `str` 键抛 `TypeError`；支持 `bool`、`int`、`float`、有限 `decimal.Decimal`、纯日期 `datetime.date`、无时区 `datetime.time`、`str`，以及同构 `int` / `float` / `str` 列表或元组，空列表可匹配任意 `List[T]`。其中 `datetime.date` 与 `datetime.time` 为带类型标签的值，传入非目标类型报 `E401`；`datetime.datetime` 抛 `TypeError`，带 `tzinfo` 的 `datetime.time` 抛 `ValueError`；`Date` / `Time` / `Datetime` / `Duration` 也接受按物理单位编码的原始 `int`；`Decimal(p, s)` 接受 `Decimal`、`str` 或 `int`，拒绝 `float` 并报 `E401`。

### 快捷工厂函数

以下三个函数等价于先 `compile(...)` 再调用对应引擎的 `.build(plan)`：

```python
rs.batch(script, *, fast_math=False, opt_iter_limit=None, opt_node_limit=None, consts=None) -> BatchEngine
rs.stream(script, *, fast_math=False, opt_iter_limit=None, opt_node_limit=None, consts=None) -> StreamEngine
rs.live(script, *, fast_math=False, opt_iter_limit=None, opt_node_limit=None, consts=None) -> LiveEngine
```

## 公共元数据属性

`Plan`、`BatchEngine`、`StreamEngine` 与 `LiveEngine` 均提供以下只读属性：

| 成员 | 返回类型 | 说明 |
| --- | --- | --- |
| `.input_schema` | `pyarrow.Schema` | 裁剪后的最小必需输入 Schema，包含主键列与脚本引用的列 |
| `.output_schema` | `pyarrow.Schema` | 完整输出 Schema，包含主键列与所有输出绑定列，按字段名字母序排列 |
| `.entity_col` | `str` | 解析后的实体主键列名，例如 `"symbol"` |
| `.time_col` | `str` | 解析后的时间戳主键列名，例如 `"timestamp"` |

## `Plan`

不可变的已编译执行计划，可在同一进程内反复传给 `BatchEngine.build(plan)`、`StreamEngine.build(plan)`、`LiveEngine.build(plan)`。各引擎实例均采用单线程模型且不创建内部全局线程池，需多核并发时可基于同一 `Plan` 并行调度多个独立实例。

| 成员 | 类型 | 说明 |
| --- | --- | --- |
| `plan.is_streaming` | `bool` | 为 `True` 表示计划无前视依赖，可加载到 `StreamEngine` 与 `LiveEngine`；为 `False` 表示仅支持 `BatchEngine` |
| `plan.verify_lean()` | `LeanVerification` | 执行内置自动化 Lean 4 形式化验证，校验编译计划的 DAG 无环性、严格类型与时点严格因果性 |

### 形式化验证：`LeanVerification`

`plan.verify_lean()` 返回不可变数据类 `LeanVerification`：

```python
@dataclass(frozen=True)
class LeanVerification:
    passed: bool
    issues: list[str]
```

- `passed`：为 `True` 表示当前计划通过 Lean 4 形式化验证（DAG 无环、类型完备且满足时点严格因果性）；为 `False` 表示存在未通过项。
- `issues`：验证未通过时的诊断说明列表；验证通过时为空列表 `[]`。

```python
plan = rs.compile(script)
check = plan.verify_lean()
assert check.passed, f"形式化验证未通过: {check.issues}"
```

## `BatchEngine`

面向多实体多时间点历史表的全量批处理引擎，结合批量向量逐行计算阶段与零拷贝列式窗口内核执行。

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

`eval(table)` 一次性计算整张多实体多时间点历史表，返回仅含输出绑定列且按脚本声明顺序排列的 `pyarrow.Table`。`table` 支持 `pyarrow.Table` / `RecordBatch`、`polars.DataFrame`、`pandas.DataFrame`、实现 `__arrow_c_stream__` 的 Arrow PyCapsule 或 `.to_arrow()` 的对象、1D NumPy 结构化数组或列式字典，完整示例见 [数据接入与输入格式](/ringstate-docs/zh-cn/examples/inputs/)。`plan()` 返回与当前引擎共享同一份编译结果的 `Plan` 对象，可直接传给 `StreamEngine.build(...)` 或 `LiveEngine.build(...)` 复用，无需重新编译。

## `StreamEngine`

有状态的 `O(1)` 逐截面增量流引擎，每次推进一个或多个完整时间戳截面。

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

- `build(plan)`：若 `plan.is_streaming` 为 `False`，抛出消息为 `"plan requires offline execution and cannot run in streaming mode"` 的 `RingStateError`。
- `step(ticks_table)`：传入一个或多个按时间递增的完整截面表，更新内部环形缓冲区与累加器状态，返回按脚本声明顺序排列的输出 `pyarrow.Table`。
- `plan()`：返回当前引擎持有的可复用 `Plan` 对象，便于直接传给 `BatchEngine.build(...)` 或 `LiveEngine.build(...)`。

## `LiveEngine`

支持实时单实体更新与按批提交截面的有状态引擎，提供 `step` 历史快进、`put` 单实体修订预览以及 `commit` / `commit_at` 周期闭合提交。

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

- `step(ticks_table)`：按一个或多个完整截面推进状态，语义与 `StreamEngine.step` 相同，常用于启动时历史预热。若当前周期存在尚未 `commit()` 的 `put()` 更新，调用 `step()` 会直接抛出 `RingStateError` 且不修改内部状态。
- `put(row)`：写入或修订单个实体的当前周期快照并返回单行实时预览字典 `dict[str, Any]`（键为脚本导出的输出绑定列，不含主键列，截面算子列此时为 `None`）。常规类型走紧凑二进制单行编解码直出原生标量，`Decimal`、`Int128` 与 `UInt128` 回退至 Arrow IPC（`Struct` 仅 `BatchEngine` 支持）；返回标量映射为：`Date` → `datetime.date`、`Time` → `datetime.time`、`Datetime(ms|us)` → `datetime.datetime`、`Duration(ms|us)` → `datetime.timedelta`、`Datetime(ns)` / `Duration(ns)` → `int`（纳秒，超出 Python 时间范围的极端值同样安全返回原始 `int`）、`Decimal` → `decimal.Decimal`。每次写入须包含主键列与脚本引用的全部列，不支持部分列更新；多余列静默忽略，缺失必需列或类型不匹配抛出 `RingStateError`。同一实体在 `commit()` 前多次 `put()` 仅覆写当前快照，不重复推进窗口计数。支持单行 Arrow / Polars / Pandas 表、实现 `__arrow_c_stream__` 的 PyCapsule 或 `.to_arrow()` 对象、`dict` / `Mapping`、`ctypes.Structure`、Pydantic v1 / v2 `BaseModel`、`@dataclass`、`NamedTuple` 以及 NumPy 结构化记录。
- `commit()`：使用当前周期时间戳正式提交所有实体的待提交更新，未到达的已知实体自动补 `None` 对齐，返回已提交截面的 `pyarrow.Table`。若当前周期无任何 `put()` 数据，会抛出 `RingStateError`。
- `commit_at(ts: int)`：显式指定整数类型的周期闭合时间戳 `ts` 提交当前周期，适合推进无更新到达的空周期。`ts` 不做单位缩放，须与 `time_col` 物理存储单位一致：`Timestamp(ms|us|ns)` 对应毫秒、微秒或纳秒纪元，`Date32` 对应自 `1970-01-01` 起的整数天数。
- `plan()`：返回当前引擎持有的可复用 `Plan` 对象，便于直接传给 `BatchEngine.build(...)` 或 `StreamEngine.build(...)`。
- `num_entities`：返回引擎当前追踪的活跃实体总数。

### 完整运行示例：`step`、`put`、`commit` 与 `commit_at`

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

# 1. 历史预热：多次 step 推进完整截面
live = rs.LiveEngine.build(plan)
s1 = live.step({"timestamp": [1, 1], "symbol": ["A", "B"], "close": [10.0, 20.0]})
s2 = live.step({"timestamp": [2, 2], "symbol": ["A", "B"], "close": [11.0, 19.0]})
assert s2.column_names == ["mom_2", "cs_rank"]

# 2. 同截面多次 put 修订与单实体预览：返回原生 dict，截面列 cs_rank 恒为 None
p1 = live.put({"timestamp": 3, "symbol": "A", "close": 11.5})
p2 = live.put({"timestamp": 3, "symbol": "A", "close": 12.1})
assert p2["cs_rank"] is None
live.put({"timestamp": 3, "symbol": "B", "close": 20.9})
f3 = live.commit()

# 3. 后续周期继续 put + commit，并推进空周期 commit_at(ts)
live.put({"timestamp": 4, "symbol": "A", "close": 13.31})
live.put({"timestamp": 4, "symbol": "B", "close": 22.99})
f4 = live.commit()

# t=5 无任何实体上报时，使用 commit_at(5) 推进空周期
f5 = live.commit_at(5)
assert f5.num_rows == live.num_entities
```

## 语言服务与算子目录：`ringstate.lsp`

`ringstate.lsp` 直接复用编译后的纯 Rust 语言服务内核，可在 Python 进程内执行实时静态分析、上下文补全（含 `$col` 列、167 个内置算子、用户 `fn` 与局部 `let`/`const`）、悬停文档（含 `$col` 列类型与 `fn` 签名）、参数签名提示与算子目录查询，所有 `byte_offset` 参数均为 UTF-8 字节偏移量。完整能力与 AI Agent 闭环工作流见 [内置语言服务（LSP）](/ringstate-docs/zh-cn/dsl/lsp/)。

```python
from ringstate import lsp

def analyze(script: str) -> list[LspDiagnostic]: ...
def complete(script: str, byte_offset: int) -> list[LspCompletionItem]: ...
def hover(script: str, byte_offset: int) -> LspHover | None: ...
def signature_help(script: str, byte_offset: int) -> LspSignatureHelp | None: ...
def list_operators() -> list[LspOperatorDoc]: ...
```

子模块同时导出 6 个只读数据类：

| 类型 | 字段 |
| --- | --- |
| `LspDiagnostic` | `code`、`severity`（`1`=Error / `2`=Warning / `3`=Information / `4`=Hint）、`start_byte`、`end_byte`、`line`、`col`、`message`、`hint` |
| `LspCompletionItem` | `label`、`kind`、`detail`、`documentation`、`insert_text` |
| `LspHover` | `contents_markdown`、`start_byte`、`end_byte` |
| `LspParamInfo` | `label`、`documentation` |
| `LspSignatureHelp` | `label`、`documentation`、`parameters`、`active_parameter` |
| `LspOperatorDoc` | `name`、`aliases`、`category`、`signature`、`summary`、`over_policy`、`streaming`、`parameters` |

命令行入口 `ringstate-lsp` 与 `python -m ringstate.lsp` 提供标准 stdio JSON-RPC 2.0 服务，支持诊断发布、补全、悬停与签名提示能力，不依赖第三方编辑器插件库。

## 异常处理：`RingStateError`

编译期诊断码覆盖 `E100`、`E201`–`E205`、`E301`–`E302` 与 `E401`–`E402`，LSP 离线提示码为 `E501`。所有编译期错误均会抛出 `RingStateError`。常见运行期错误同样抛出 `RingStateError`，包括流式引擎加载 `OfflineOnly` 计划、缺失必需列、列类型不匹配、未提交 `put()` 时调用 `step()`、无待提交更新时调用 `commit()` 以及时间倒退等：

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
    print("编译或构建失败:", exc)
```

`eval()` / `step()` / `put()` 在所有输入格式下均静默忽略脚本未引用的多余列；缺失必需列或列类型不匹配均由 Rust 内核抛出 `RingStateError`。仅当 Python 侧输入容器或 `consts` 传参本身非法时，例如空映射、列长度不一致、非 `str` 常量键、带时区 `datetime.time`、非有限 `Decimal` 或整数越界，才会抛出标准 `ValueError` 或 `TypeError`。
