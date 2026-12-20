// RingState TypeScript/WASM example: High-frequency L2 order-book & LiveEngine quoting.
import { readFile } from "node:fs/promises";
import { init, compile, LiveEngine } from "ringstate";

await init();

const script = await readFile(
  new URL("../finance/lob_hft.txt", import.meta.url),
  "utf-8",
);

const plan = compile(script);
const live = LiveEngine.build(plan);

function makeTick(t: number, symbol: string, mid: number, bidBias: number) {
  const tick = 0.01;
  return {
    timestamp: BigInt(t),
    symbol,
    bid_px1: mid - 0.5 * tick,
    bid_sz1: 150.0 + bidBias * 40.0,
    bid_px2: mid - 1.5 * tick,
    bid_sz2: 220.0 + bidBias * 25.0,
    bid_px3: mid - 2.5 * tick,
    bid_sz3: 310.0,
    ask_px1: mid + 0.5 * tick,
    ask_sz1: 150.0 - bidBias * 30.0,
    ask_px2: mid + 1.5 * tick,
    ask_sz2: 210.0,
    ask_px3: mid + 2.5 * tick,
    ask_sz3: 300.0,
    trade_px: mid + (bidBias >= 0 ? 0.4 * tick : -0.4 * tick),
    trade_vol: 120.0 + (t % 5) * 20.0,
  };
}

for (let t = 1; t <= 25; t++) {
  live.put(makeTick(t, "BTCUSDT", 68000.0 + t * 0.5, t % 3 ? 1.0 : -0.8));
  live.put(makeTick(t, "ETHUSDT", 3500.0 + t * 0.2, t % 2 ? -0.5 : 0.9));
  live.commit();
}

const preview = live.put(makeTick(26, "BTCUSDT", 68013.2, 2.0));
console.log("BTCUSDT live preview (before commit):");
for (const col of [
  "mid_price",
  "micro_price",
  "obi_l1",
  "mlofi_weighted",
  "vpin_20",
  "reservation_price",
  "quote_skew_bps",
]) {
  const val = preview.getChild(col)?.get(0);
  console.log(`  ${col}: ${Number(val).toFixed(6)}`);
}

live.put(makeTick(26, "ETHUSDT", 3505.4, -0.4));
const committed = live.commit();
console.log(
  "t=26 committed toxicity_rank:",
  Array.from(committed.getChild("toxicity_rank")?.toArray() ?? []),
);

live.free();
plan.free();
