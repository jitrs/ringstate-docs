"""RingState Python example: High-frequency L2 order-book & LiveEngine quoting."""

from pathlib import Path

import ringstate as rs

script = (
    Path(__file__).resolve().parent.parent / "finance" / "lob_hft.txt"
).read_text(encoding="utf-8")

plan = rs.compile(script)
live = rs.LiveEngine.build(plan)


def make_tick(t: int, symbol: str, mid: float, bid_bias: float) -> dict[str, object]:
    tick = 0.01
    return {
        "timestamp": t,
        "symbol": symbol,
        "bid_px1": mid - 0.5 * tick,
        "bid_sz1": 150.0 + bid_bias * 40.0,
        "bid_px2": mid - 1.5 * tick,
        "bid_sz2": 220.0 + bid_bias * 25.0,
        "bid_px3": mid - 2.5 * tick,
        "bid_sz3": 310.0,
        "ask_px1": mid + 0.5 * tick,
        "ask_sz1": 150.0 - bid_bias * 30.0,
        "ask_px2": mid + 1.5 * tick,
        "ask_sz2": 210.0,
        "ask_px3": mid + 2.5 * tick,
        "ask_sz3": 300.0,
        "trade_px": mid + (0.4 * tick if bid_bias >= 0 else -0.4 * tick),
        "trade_vol": 120.0 + (t % 5) * 20.0,
    }


# Warm up 25 ticks across two symbols using put() + commit().
for t in range(1, 26):
    live.put(make_tick(t, "BTCUSDT", 68000.0 + t * 0.5, 1.0 if t % 3 else -0.8))
    live.put(make_tick(t, "ETHUSDT", 3500.0 + t * 0.2, -0.5 if t % 2 else 0.9))
    live.commit()

# Single-symbol live order-book update: preview reservation price before commit().
preview = live.put(make_tick(26, "BTCUSDT", 68013.2, 2.0))
print("BTCUSDT live preview (before commit):")
for col in ("mid_price", "micro_price", "obi_l1", "mlofi_weighted", "vpin_20", "reservation_price", "quote_skew_bps"):
    print(f"  {col}: {preview[col].to_pylist()[0]:.6f}")

live.put(make_tick(26, "ETHUSDT", 3505.4, -0.4))
committed = live.commit()
print("t=26 committed toxicity_rank:", committed["toxicity_rank"].to_pylist())
