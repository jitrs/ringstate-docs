# Gaming & LiveOps Telemetry Preset Attributions & Licenses

The example script in `examples/gaming/` is a clean-room `ringstate` DSL formulation based on standard online multiplayer LiveOps skill, retention, and statistical anti-cheat telemetry patterns.

## Matchmaking Skill, Churn & Anti-Cheat (`matchmaking_anticheat.txt`)

- **Upstream References**:
  - Standard Online Multiplayer LiveOps Telemetry & Statistical Anomaly Detection conventions (rolling KDA/win-rate skill proxies, session-duration EMA/slope churn indicators, and peer-cohort headshot-rate z-score anti-cheat detection)
- **Notes**: Computes per-match KDA, rolling 20-match win-rate and KDA volatility (`STD`), `EMA` + `SLOPE` session-duration churn-risk indicators, rolling headshot-rate z-scores, regional cross-player anti-cheat anomaly detection, and skill/smurf flags.
