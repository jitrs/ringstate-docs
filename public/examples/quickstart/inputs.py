"""RingState Python zero-dependency tabular and single-row input examples."""

import ctypes
from dataclasses import dataclass
from typing import NamedTuple
import pyarrow as pa
import ringstate as rs

script = """
schema {
    timestamp: Int64
    symbol: String
    close: Float64
}

key entity = "symbol"
key time = "timestamp"

export ma = rolling_mean($close, 2).over("symbol")
"""

eng = rs.stream(script)

# 1. PyArrow Table
t1 = pa.table({"timestamp": [1, 1], "symbol": ["A", "B"], "close": [10.0, 20.0]})
eng.step(t1)

# 2. PyArrow RecordBatch
rb2 = pa.table({"timestamp": [2, 2], "symbol": ["A", "B"], "close": [12.0, 22.0]}).to_batches()[0]
eng.step(rb2)

# 3. Arrow PyCapsule (__arrow_c_stream__)
class CapsuleStream:
    def __init__(self, table: pa.Table) -> None:
        self._table = table

    def __arrow_c_stream__(self, requested_schema=None):
        return self._table.__arrow_c_stream__(requested_schema=requested_schema)

t3 = pa.table({"timestamp": [3, 3], "symbol": ["A", "B"], "close": [14.0, 24.0]})
eng.step(CapsuleStream(t3))

# 4. Columnar dict
out4 = eng.step({"timestamp": [4, 4], "symbol": ["A", "B"], "close": [16.0, 26.0]})
print("Stream t=4:", out4.to_pydict())

# 5. LiveEngine.put single-row objects (dict, dataclass, NamedTuple, ctypes.Structure)
live = rs.live(script)

@dataclass
class TickDC:
    timestamp: int
    symbol: str
    close: float

class TickNT(NamedTuple):
    timestamp: int
    symbol: str
    close: float

class CTick(ctypes.Structure):
    _fields_ = [("timestamp", ctypes.c_int64), ("symbol", ctypes.c_char * 8), ("close", ctypes.c_double)]

live.put({"timestamp": 1, "symbol": "A", "close": 10.0})
live.put(TickDC(1, "B", 20.0))
print("Live t=1:", live.commit().to_pydict())

live.put(TickNT(2, "A", 14.0))
live.put(CTick(2, b"B", 24.0))
print("Live t=2:", live.commit().to_pydict())
