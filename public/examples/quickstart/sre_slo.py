"""RingState Python example: SRE multi-window SLO burn-rate alerting."""

from pathlib import Path

import ringstate as rs

script = (
    Path(__file__).resolve().parent.parent / "observability" / "sre_slo_burnrate.txt"
).read_text(encoding="utf-8")

eng = rs.stream(script)
out = None
for t in range(1, 11):
    out = eng.step({
        "ts": [t, t],
        "service_id": ["checkout", "search"],
        "tier": ["critical", "critical"],
        "requests": [1000.0, 2000.0],
        "errors": [30.0 if t >= 6 else 1.0, 2.0],
        "slo_target": [0.999, 0.999],
    })

assert out is not None
print("burn_rate_5m:", out["burn_rate_5m"].to_pylist())
print("alert_fast_page:", out["alert_fast_page"].to_pylist())
print("tier_burn60_rank:", out["tier_burn60_rank"].to_pylist())
