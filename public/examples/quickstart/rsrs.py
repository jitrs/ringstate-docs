"""RingState Python example: RSRS rolling regression preset."""

import ringstate as rs

script = """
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
"""

plan = rs.compile(script)
engine = rs.StreamEngine.build(plan)

out = None
for t in range(1, 25):
    out = engine.step({
        "timestamp": [t, t],
        "symbol": ["AAPL", "MSFT"],
        "high": [100.0 + t * 0.8 + (t % 3) * 0.2, 200.0 + t * 1.1 + (t % 4) * 0.3],
        "low": [98.0 + t * 0.5, 197.0 + t * 0.9],
    })

assert out is not None
print("columns:", out.schema.names)
print("t=24:", out.to_pydict())
