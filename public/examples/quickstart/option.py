"""RingState Python example: option pricing, Greeks, and implied volatility."""

import ringstate as rs

script = """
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

let c_bsm = opt_price(true, $spot, $strike, $tau, $rate, $div, $sigma, model="bsm")
let p_baw = opt_price(false, $spot, $strike, $tau, $rate, $div, $sigma, model="baw", exercise="american")

export call_bsm   = c_bsm
export put_baw    = p_baw
export call_delta = opt_delta(true, $spot, $strike, $tau, $rate, $div, $sigma, model="bsm")
export call_gamma = opt_gamma(true, $spot, $strike, $tau, $rate, $div, $sigma, model="bsm")
export call_vega  = opt_vega(true, $spot, $strike, $tau, $rate, $div, $sigma, model="bsm")
export call_iv    = opt_iv(true, c_bsm, $spot, $strike, $tau, $rate, $div, model="bsm")
"""

eng = rs.stream(script)
out = eng.step({
    "timestamp": [1, 1],
    "contract": ["C100", "C105"],
    "spot": [100.0, 100.0],
    "strike": [100.0, 105.0],
    "tau": [30.0 / 365.0, 30.0 / 365.0],
    "rate": [0.025, 0.025],
    "div": [0.015, 0.015],
    "sigma": [0.25, 0.25],
})
print("Option outputs:", out.to_pydict())
