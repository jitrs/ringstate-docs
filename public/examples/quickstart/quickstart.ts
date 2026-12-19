// RingState TypeScript/WASM quickstart: StreamEngine and LiveEngine.
import { readFile } from "node:fs/promises";
import { init, compile, StreamEngine, LiveEngine } from "ringstate";

await init();

const script = await readFile(new URL("./momentum.txt", import.meta.url), "utf-8");

const plan = compile(script);
console.log("isStreaming:", plan.isStreaming);

// 1. StreamEngine: tick-by-tick evaluation
const ticks = [
  { timestamp: [1n, 1n], symbol: ["AAPL", "MSFT"], close: new Float64Array([100, 200]) },
  { timestamp: [2n, 2n], symbol: ["AAPL", "MSFT"], close: new Float64Array([102, 198]) },
  { timestamp: [3n, 3n], symbol: ["AAPL", "MSFT"], close: new Float64Array([105, 204]) },
];

const streamEng = StreamEngine.build(plan);
for (const tick of ticks) {
  const out = streamEng.step(tick);
  console.log(`Stream t=${tick.timestamp[0]}:`, out.toArray().map((r) => r.toJSON()));
}

// 2. LiveEngine: fast-forward history, single-entity revision preview, then two commits
const liveEng = LiveEngine.build(plan);
liveEng.step([
  { timestamp: 1n, symbol: "AAPL", close: 100 },
  { timestamp: 1n, symbol: "MSFT", close: 200 },
  { timestamp: 2n, symbol: "AAPL", close: 102 },
  { timestamp: 2n, symbol: "MSFT", close: 198 },
  { timestamp: 3n, symbol: "AAPL", close: 105 },
  { timestamp: 3n, symbol: "MSFT", close: 204 },
]);

const preview1 = liveEng.put({ timestamp: 4n, symbol: "AAPL", close: 106 });
const preview2 = liveEng.put({ timestamp: 4n, symbol: "AAPL", close: 107 });
console.log("Live t=4 AAPL preview1:", preview1.toArray().map((r) => r.toJSON()));
console.log("Live t=4 AAPL preview2:", preview2.toArray().map((r) => r.toJSON()));

liveEng.put({ timestamp: 4n, symbol: "MSFT", close: 206 });
const committed4 = liveEng.commit();
console.log("Live t=4 committed:", committed4.toArray().map((r) => r.toJSON()));

// Re-attach key columns to the committed output
const t4Keys = [{ timestamp: 4n, symbol: "AAPL" }, { timestamp: 4n, symbol: "MSFT" }];
const t4WithKeys = committed4.toArray().map((row, i) => ({ ...t4Keys[i], ...row.toJSON() }));
console.log("Live t=4 with keys:", t4WithKeys);

liveEng.put({ timestamp: 5n, symbol: "AAPL", close: 109 });
liveEng.put({ timestamp: 5n, symbol: "MSFT", close: 208 });
const committed5 = liveEng.commit();
console.log("Live t=5 committed:", committed5.toArray().map((r) => r.toJSON()));

liveEng.free();
streamEng.free();
plan.free();
