"""RingState Python quickstart: BatchEngine, StreamEngine, and LiveEngine."""

from pathlib import Path
import pyarrow as pa
import pyarrow.compute as pc
import ringstate as rs

script = Path(__file__).with_name("momentum.txt").read_text(encoding="utf-8")

plan = rs.compile(script)
print("is_streaming:", plan.is_streaming)
print("output_schema:", plan.output_schema.names)

history = pa.table(
    {
        "timestamp": [1, 1, 2, 2, 3, 3],
        "symbol": ["AAPL", "MSFT", "AAPL", "MSFT", "AAPL", "MSFT"],
        "close": [100.0, 200.0, 102.0, 198.0, 105.0, 204.0],
    },
)

# 1. BatchEngine
batch_eng = rs.BatchEngine.build(plan)
batch_out = batch_eng.eval(history)
print("Batch:", batch_out.to_pydict())

# Re-attach key columns to the output table
key_cols = history.select(["timestamp", "symbol"])
batch_with_keys = pa.Table.from_arrays(
    [*key_cols.columns, *batch_out.columns],
    names=[*key_cols.schema.names, *batch_out.schema.names],
)
print("Batch with keys:", batch_with_keys.schema.names)

# 2. StreamEngine: tick-by-tick parity with BatchEngine
stream_eng = rs.StreamEngine.build(plan)
stream_parts = [
    stream_eng.step(history.filter(pc.equal(history["timestamp"], ts)))
    for ts in [1, 2, 3]
]
stream_out = pa.concat_tables(stream_parts)
assert batch_out.equals(stream_out)

# 3. LiveEngine: fast-forward history, single-entity revision preview, then two commits
live_eng = rs.LiveEngine.build(plan)
live_eng.step(history)

preview1 = live_eng.put({"timestamp": 4, "symbol": "AAPL", "close": 106.0})
preview2 = live_eng.put({"timestamp": 4, "symbol": "AAPL", "close": 107.0})
print("Live t=4 AAPL preview1:", preview1.to_pydict())
print("Live t=4 AAPL preview2:", preview2.to_pydict())

live_eng.put({"timestamp": 4, "symbol": "MSFT", "close": 206.0})
committed4 = live_eng.commit()
print("Live t=4 committed:", committed4.to_pydict())

live_eng.put({"timestamp": 5, "symbol": "AAPL", "close": 109.0})
live_eng.put({"timestamp": 5, "symbol": "MSFT", "close": 208.0})
committed5 = live_eng.commit()
print("Live t=5 committed:", committed5.to_pydict())
