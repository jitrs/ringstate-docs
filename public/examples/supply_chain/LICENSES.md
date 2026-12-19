# Supply Chain & Logistics Preset Attributions & Licenses

The example scripts in `examples/supply_chain/` are clean-room `ringstate` DSL formulations based on classical operations research inventory control theory, fleet SLA monitoring, and open-source supply chain libraries.

## Inventory Control & Bullwhip Effect (`inventory_bullwhip.txt`)

- **Upstream References**:
  - `stockpyl` (<https://github.com/LarrySnyder/stockpyl>, MIT License, Copyright (c) Lawrence V. Snyder)
  - H. L. Lee, V. Padmanabhan & S. Whang (1997), *Information Distortion in a Supply Chain: The Bullwhip Effect*, Management Science, 43(4), 546–558.
  - E. A. Silver, D. F. Pyke & D. J. Thomas, *Inventory and Production Management in Supply Chains* (classical safety stock, reorder point, and days-of-supply formulations).
- **Notes**: Computes EMA demand forecast, rolling MAD/RMSE forecast errors, dynamic safety stock, Reorder Point (ROP), Days of Supply (DOS), stockout alert, Bullwhip Ratio (`Var(orders) / Var(demand)`), and warehouse cross-SKU stock imbalance ranking.

## Cold-Chain Fleet Telematics & Delivery SLA (`fleet_coldchain_sla.txt`)

- **Upstream References**:
  - Standard Operations Research & Cold-Chain Logistics SLA Monitoring conventions (on-time delivery rate, thermal excursion streak tracking, and fleet fuel efficiency)
- **Notes**: Computes 14-day rolling delay mean/max and drift (`SLOPE`), on-time delivery rate, cold-chain temperature excursion excess & consecutive streak (`CUMSUM_RESET`), rolling fuel efficiency, SLA breach alerts, and carrier cross-vehicle SLA ranking.
