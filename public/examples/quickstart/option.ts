// RingState TypeScript/WASM example: option pricing, Greeks, and implied volatility.
import { init, stream } from "ringstate";

await init();

const script = `
schema {
    timestamp: Int64
    contract: String
    spot: Float64
    strike: Float64
    tau: Float64
    rate: Float64
    div: Float64
    sigma: Float64
}

key entity = "contract"
key time = "timestamp"

let c_bsm = OPT_PRICE(true, $spot, $strike, $tau, $rate, $div, $sigma, model="bsm")
let p_baw = OPT_PRICE(false, $spot, $strike, $tau, $rate, $div, $sigma, model="baw", exercise="american")

export call_bsm   = c_bsm
export put_baw    = p_baw
export call_delta = OPT_DELTA(true, $spot, $strike, $tau, $rate, $div, $sigma, model="bsm")
export call_gamma = OPT_GAMMA(true, $spot, $strike, $tau, $rate, $div, $sigma, model="bsm")
export call_vega  = OPT_VEGA(true, $spot, $strike, $tau, $rate, $div, $sigma, model="bsm")
export call_iv    = OPT_IV(true, c_bsm, $spot, $strike, $tau, $rate, $div, model="bsm")
`;

const eng = stream(script);
const out = eng.step({
  timestamp: new BigInt64Array([1n, 1n]),
  contract: ["C100", "C105"],
  spot: new Float64Array([100.0, 100.0]),
  strike: new Float64Array([100.0, 105.0]),
  tau: new Float64Array([30.0 / 365.0, 30.0 / 365.0]),
  rate: new Float64Array([0.025, 0.025]),
  div: new Float64Array([0.015, 0.015]),
  sigma: new Float64Array([0.25, 0.25]),
});

console.log("Option outputs:", out.toArray().map((r) => r.toJSON()));
eng.free();
