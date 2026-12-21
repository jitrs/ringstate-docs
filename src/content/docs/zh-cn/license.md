---
title: RingState 授权协议 Apache 2.0 与第三方依赖声明
description: RingState 采用 Apache License 2.0 授权协议，以及核心引擎、Python 与 TypeScript 绑定直接引用的第三方开源项目与协议清单。
tags:
  - overview
---

**RingState 及其官方 SDK `ringstate-py`、`ringstate-ts` 均采用 Apache License 2.0 许可**，全部直接运行时依赖均为宽松开源协议，不含 GPL、LGPL 或 AGPL，可安全用于商业项目与再分发。

## 项目授权协议

RingState 及其官方语言绑定 `ringstate-py` 与 `ringstate-ts` 均采用 **[Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0)** 授权发布。

在遵守 Apache License 2.0 条款的前提下，你可以自由使用、修改、分发或在商业项目中集成 RingState；再分发时需保留原有的版权声明、许可协议副本及相关的第三方声明。

## 直接引用的第三方开源项目

RingState 全部直接运行时依赖均为宽松开源协议，不含 GPL、LGPL 或 AGPL 等强传染性协议，与 Apache License 2.0 兼容。

### 核心引擎直接依赖

| 项目 | 授权协议 | 用途 | 项目主页 |
| --- | --- | --- | --- |
| `chumsky` | MIT | DSL 词法与语法解析 | [codeberg.org/zesterer/chumsky](https://codeberg.org/zesterer/chumsky) |
| `egg` | MIT | 等价图重写与全局公共子表达式消除 | [github.com/egraphs-good/egg](https://github.com/egraphs-good/egg) |
| `nanoda_lib` | Apache-2.0 | 纯 Rust 内置 Lean 4 形式化类型检查内核 | [github.com/ammkrn/nanoda_lib](https://github.com/ammkrn/nanoda_lib) |
| `polars` | MIT | 批处理执行辅助与列式计算支持 | [github.com/pola-rs/polars](https://github.com/pola-rs/polars) |
| `polars-arrow` | MIT AND Apache-2.0 | Arrow 列式内存格式与 IPC 编解码 | [github.com/pola-rs/polars](https://github.com/pola-rs/polars) |
| `polars-compute` | MIT | 底层列式向量化计算内核 | [github.com/pola-rs/polars](https://github.com/pola-rs/polars) |
| `polars-async` | MIT | 执行期强制单线程 | [github.com/pola-rs/polars](https://github.com/pola-rs/polars) |
| `rustc-hash` | Apache-2.0 OR MIT | 编译器与执行期高速哈希表 | [github.com/rust-lang/rustc-hash](https://github.com/rust-lang/rustc-hash) |
| `boltffi` | MIT | 跨语言原生接口与 WebAssembly 绑定生成 | [github.com/boltffi/boltffi](https://github.com/boltffi/boltffi) |
| `getrandom` | MIT OR Apache-2.0 | 跨平台随机熵源适配 | [github.com/rust-random/getrandom](https://github.com/rust-random/getrandom) |
| `uuid` | Apache-2.0 OR MIT | 跨语言边界标识符支持 | [github.com/uuid-rs/uuid](https://github.com/uuid-rs/uuid) |

### Python 绑定直接依赖

| 项目 | 授权协议 | 用途 | 项目主页 |
| --- | --- | --- | --- |
| `pyarrow` | Apache-2.0 | Python 侧列式数据接口与 IPC 传输 | [github.com/apache/arrow](https://github.com/apache/arrow) |

### TypeScript / WebAssembly 绑定直接依赖

| 项目 | 授权协议 | 用途 | 项目主页 |
| --- | --- | --- | --- |
| `apache-arrow` | Apache-2.0 | JavaScript / TypeScript 侧列式数据接口与 IPC 传输 | [github.com/apache/arrow](https://github.com/apache/arrow) |
| `@boltffi/runtime` | MIT | WebAssembly 跨语言调用运行时 | [github.com/boltffi/boltffi](https://github.com/boltffi/boltffi) |

## 致谢与思路借鉴

特别感谢 [wukan1986](https://github.com/wukan1986) 在 `polars_ta` 与 `expr_codegen` 项目中的开源工作与启发。RingState 运行时未直接引用这两个项目，但在 DSL 表达设计、全局公共子表达式消除与阶段化批调度方面借鉴了其工程思路。在此基础上，RingState 构建了固定容量增量状态内核、批处理 / 增量流 / 实时单实体更新多引擎架构、跨语言原生与 WebAssembly 支持，并针对单线程执行做了性能优化：

| 项目 | 授权协议 | 借鉴方向 | 项目主页 |
| --- | --- | --- | --- |
| `polars_ta` | MIT | 时序与截面算子体系设计及多因子表达式语义对标 | [github.com/wukan1986/polars_ta](https://github.com/wukan1986/polars_ta) |
| `expr_codegen` | MIT | 声明式表达式全局 CSE 归并与按分组键阶段化调度思路 | [github.com/wukan1986/expr_codegen](https://github.com/wukan1986/expr_codegen) |
