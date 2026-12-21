// RingState TypeScript/WASM zero-dependency tabular and single-row input examples.
import { tableFromArrays, tableToIPC } from "apache-arrow";
import { init, stream, live } from "ringstate";

await init();

const script = `
schema {
    timestamp: Int64
    symbol: String
    close: Float64
}

key entity = "symbol"
key time = "timestamp"

export ma = rolling_mean($close, 2).over("symbol")
`;

const streamEng = stream(script);

// 1. Apache Arrow Table
const t1 = tableFromArrays({
  timestamp: new BigInt64Array([1n, 1n]),
  symbol: ["A", "B"],
  close: new Float64Array([10.0, 20.0]),
});
streamEng.step(t1);

// 2. Apache Arrow RecordBatch
const t2 = tableFromArrays({
  timestamp: new BigInt64Array([2n, 2n]),
  symbol: ["A", "B"],
  close: new Float64Array([11.0, 21.0]),
});
streamEng.step(t2.batches[0]);

// 3. Raw Arrow IPC Stream Uint8Array
const t3 = tableFromArrays({
  timestamp: new BigInt64Array([3n, 3n]),
  symbol: ["A", "B"],
  close: new Float64Array([12.0, 22.0]),
});
streamEng.step(tableToIPC(t3, "stream"));

// 4. Columnar object with TypedArray
streamEng.step({
  timestamp: new BigInt64Array([4n, 4n]),
  symbol: ["A", "B"],
  close: new Float64Array([13.0, 23.0]),
});

// 5. Array of row objects
const rows = [
  { timestamp: 5n, symbol: "A", close: 14.0 },
  { timestamp: 5n, symbol: "B", close: 24.0 },
];
const out5 = streamEng.step(rows);
console.log("Stream t=5:", out5.toArray().map((r) => r.toJSON()));

// LiveEngine.put single-row inputs: plain object, Map, Arrow StructRow, toJSON() class
const liveEng = live(script);

// 1. Plain object
liveEng.put({ timestamp: 1n, symbol: "AAPL", close: 100.0 });

// 2. Map<string, unknown>
liveEng.put(
  new Map<string, unknown>([
    ["timestamp", 1n],
    ["symbol", "MSFT"],
    ["close", 200.0],
  ]),
);

// 3. Arrow StructRow
const singleTbl = tableFromArrays({
  timestamp: new BigInt64Array([1n]),
  symbol: ["AAPL"],
  close: new Float64Array([101.5]),
});
const structRow = singleTbl.get(0)!;
liveEng.put(structRow);

// 4. Class instance implementing toJSON()
class TickEvent {
  ts: bigint;
  sym: string;
  px: number;
  constructor(ts: bigint, sym: string, px: number) {
    this.ts = ts;
    this.sym = sym;
    this.px = px;
  }
  toJSON() {
    return { timestamp: this.ts, symbol: this.sym, close: this.px };
  }
}
liveEng.put(new TickEvent(1n, "MSFT", 202.0));

console.log("Live t=1:", liveEng.commit().toArray().map((r) => r.toJSON()));

liveEng.free();
streamEng.free();
