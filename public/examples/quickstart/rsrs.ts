// RingState TypeScript/WASM example: RSRS rolling regression preset.
import { init, compile, StreamEngine } from "ringstate";

await init();

const script = `
schema {
    timestamp: Int64
    symbol: String
    high: Float64
    low: Float64
}

key entity = "symbol"
key time = "timestamp"

let beta     = rolling_beta($high, $low, 18).over("symbol")
let r2       = rolling_rsquare_xy($high, $low, 18).over("symbol")
let std_beta = rolling_zscore(beta, 60).over("symbol")

export rsrs_beta       = beta
export rsrs_r2         = r2
export rsrs_std        = std_beta
export rsrs_mod        = std_beta * r2
export rsrs_right_skew = std_beta * r2 * beta
`;

const plan = compile(script);
const engine = StreamEngine.build(plan);

let lastOut;
for (let t = 1; t <= 24; t++) {
  lastOut = engine.step({
    timestamp: new BigInt64Array([BigInt(t), BigInt(t)]),
    symbol: ["AAPL", "MSFT"],
    high: new Float64Array([100.0 + t * 0.8 + (t % 3) * 0.2, 200.0 + t * 1.1 + (t % 4) * 0.3]),
    low: new Float64Array([98.0 + t * 0.5, 197.0 + t * 0.9]),
  });
}

console.log("t=24:", lastOut!.toArray().map((r) => r.toJSON()));

engine.free();
plan.free();
