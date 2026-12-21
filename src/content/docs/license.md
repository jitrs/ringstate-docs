---
title: RingState License (Apache 2.0) & Third-Party Notices
description: Apache License 2.0 terms for RingState, plus third-party open-source projects and licenses directly used by the core engine and the Python and TypeScript bindings.
tags:
  - overview
---

**RingState and its official SDKs (`ringstate-py`, `ringstate-ts`) are licensed under Apache License 2.0.** All direct runtime dependencies use permissive open-source licenses with no GPL, LGPL, or AGPL packages, making RingState safe for commercial use and redistribution.

## Project License

RingState and its official language bindings, `ringstate-py` and `ringstate-ts`, are released under the **[Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0)**.

Under the Apache License 2.0, you may use, modify, distribute, or integrate RingState into commercial software. Redistributed copies must retain the original copyright notices, a copy of the license, and relevant third-party notices.

## Direct Third-Party Dependencies

All direct runtime dependencies use permissive licenses compatible with Apache License 2.0—no GPL, LGPL, or AGPL dependencies are included.

### Core Engine Direct Dependencies

| Project | License | Purpose | Homepage |
| --- | --- | --- | --- |
| `chumsky` | MIT | DSL lexing and parsing | [codeberg.org/zesterer/chumsky](https://codeberg.org/zesterer/chumsky) |
| `egg` | MIT | Equivalence-graph rewriting and global common subexpression elimination | [github.com/egraphs-good/egg](https://github.com/egraphs-good/egg) |
| `nanoda_lib` | Apache-2.0 | Pure-Rust built-in Lean 4 formal type-checking kernel | [github.com/ammkrn/nanoda_lib](https://github.com/ammkrn/nanoda_lib) |
| `polars` | MIT | Batch execution support and columnar utilities | [github.com/pola-rs/polars](https://github.com/pola-rs/polars) |
| `polars-arrow` | MIT AND Apache-2.0 | Arrow columnar memory format and IPC encoding/decoding | [github.com/pola-rs/polars](https://github.com/pola-rs/polars) |
| `polars-compute` | MIT | Vectorized columnar compute kernels | [github.com/pola-rs/polars](https://github.com/pola-rs/polars) |
| `polars-async` | MIT | Enforces single-threaded execution at runtime | [github.com/pola-rs/polars](https://github.com/pola-rs/polars) |
| `rustc-hash` | Apache-2.0 OR MIT | Fast hashing in compiler and runtime tables | [github.com/rust-lang/rustc-hash](https://github.com/rust-lang/rustc-hash) |
| `boltffi` | MIT | Native FFI and WebAssembly binding generation | [github.com/boltffi/boltffi](https://github.com/boltffi/boltffi) |
| `getrandom` | MIT OR Apache-2.0 | Cross-platform entropy source adapter | [github.com/rust-random/getrandom](https://github.com/rust-random/getrandom) |
| `uuid` | Apache-2.0 OR MIT | Identifier support across FFI boundaries | [github.com/uuid-rs/uuid](https://github.com/uuid-rs/uuid) |

### Python Binding Direct Dependencies

| Project | License | Purpose | Homepage |
| --- | --- | --- | --- |
| `pyarrow` | Apache-2.0 | Python columnar data interface and IPC transport | [github.com/apache/arrow](https://github.com/apache/arrow) |

### TypeScript / WebAssembly Binding Direct Dependencies

| Project | License | Purpose | Homepage |
| --- | --- | --- | --- |
| `apache-arrow` | Apache-2.0 | JavaScript / TypeScript columnar data interface and IPC transport | [github.com/apache/arrow](https://github.com/apache/arrow) |
| `@boltffi/runtime` | MIT | WebAssembly cross-language call runtime | [github.com/boltffi/boltffi](https://github.com/boltffi/boltffi) |

## Acknowledgements & Design Inspiration

Special thanks to [wukan1986](https://github.com/wukan1986) for the open-source work on `polars_ta` and `expr_codegen`. RingState does not depend on either project at runtime, but draws engineering inspiration from their DSL design, global common subexpression elimination, and staged batch scheduling. Building on those ideas, RingState adds fixed-capacity incremental ring kernels, unified batch / streaming / live single-entity engines, native and WebAssembly bindings, and single-threaded performance tuning:

| Project | License | Inspiration | Homepage |
| --- | --- | --- | --- |
| `polars_ta` | MIT | Time-series and cross-sectional operator design and multi-factor semantic parity benchmarks | [github.com/wukan1986/polars_ta](https://github.com/wukan1986/polars_ta) |
| `expr_codegen` | MIT | Global CSE merging of declarative expressions and partition-key staged scheduling | [github.com/wukan1986/expr_codegen](https://github.com/wukan1986/expr_codegen) |
