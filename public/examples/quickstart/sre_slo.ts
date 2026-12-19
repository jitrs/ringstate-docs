// RingState TypeScript/WASM example: SRE multi-window SLO burn-rate alerting.
import { readFile } from "node:fs/promises";
import { init, stream } from "ringstate";

await init();

const script = await readFile(
  new URL("../observability/sre_slo_burnrate.txt", import.meta.url),
  "utf-8",
);

const eng = stream(script);
let lastOut;
for (let t = 1; t <= 10; t++) {
  lastOut = eng.step({
    ts: new BigInt64Array([BigInt(t), BigInt(t)]),
    service_id: ["checkout", "search"],
    tier: ["critical", "critical"],
    requests: new Float64Array([1000.0, 2000.0]),
    errors: new Float64Array([t >= 6 ? 30.0 : 1.0, 2.0]),
    slo_target: new Float64Array([0.999, 0.999]),
  });
}

console.log("burn_rate_5m:", lastOut!.getChild("burn_rate_5m")?.toArray());
console.log("alert_fast_page:", lastOut!.getChild("alert_fast_page")?.toArray());
console.log("tier_burn60_rank:", lastOut!.getChild("tier_burn60_rank")?.toArray());
eng.free();
