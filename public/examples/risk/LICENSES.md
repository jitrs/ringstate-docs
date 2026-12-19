# Risk & Recommendation Preset Attributions & Licenses

The example scripts in `examples/risk/` are clean-room `ringstate` DSL formulations inspired by the following open-source feature engineering projects and public benchmark datasets.

## Fraud Velocity (`fraud_velocity.txt`)

- **Upstream References**:
  - OpenMLDB Real-Time Anti-Fraud Feature Engineering (<https://github.com/4paradigm/OpenMLDB>, Apache License 2.0)
  - Feast Feature Store Real-Time Fraud Detection patterns (<https://github.com/feast-dev/feast>, Apache License 2.0)
  - IEEE-CIS Fraud Detection benchmark feature definitions (Kaggle / Vesta)
- **Notes**: Multi-window card velocity aggregates, inter-arrival deltas, international spend ratios, merchant cross-section z-scores/ranks, and composite risk scoring implemented in `ringstate` explicit-`.over(...)` syntax.

## Recommendation & Ad CTR (`recsys_ctr.txt`)

- **Upstream References**:
  - Feast Real-Time Recommendation / Ranking Feature patterns (<https://github.com/feast-dev/feast>, Apache License 2.0)
  - DeepCTR (<https://github.com/shenweichen/DeepCTR>, Apache License 2.0)
  - Criteo / Avazu click-through rate prediction feature engineering conventions
- **Notes**: Multi-window Laplace-smoothed CTR, EMA & linear-decay engagement, dwell-time trend slopes, conversion rates, and category cross-section popularity ranking implemented in `ringstate` explicit-`.over(...)` syntax.

## Online A/B Sequential Testing & SRM (`ab_sequential_test.txt`)

- **Upstream References**:
  - GrowthBook (<https://github.com/growthbook/growthbook>, MIT License)
  - Eppo (<https://github.com/Eppo-exp>, Apache License 2.0 / MIT)
  - Statsig experimentation statistical engine conventions (two-proportion Z-test, normal two-sided p-value via `ERF`, and chi-square Sample Ratio Mismatch check)
- **Notes**: Rolling 20-interval control/treatment conversion rates, absolute/relative lift, pooled standard error, two-proportion Z-statistic, two-sided p-value via `ERF`, SRM chi-square check, winner/guardrail flags, and product-area cross-experiment ranking.

## Consumer Credit Cohort Risk (`credit_cohort_risk.txt`)

- **Upstream References**:
  - Home Credit Default Risk & LendingClub loan-tape public benchmark feature conventions (Public Domain / standard retail credit-risk surveillance)
- **Notes**: Revolving utilization dynamics (`w=6, 12`), consecutive delinquency streaks via `CUMSUM_RESET`, linear-decay payment-to-balance ratio (`DECAY_LINEAR`), balance trajectory `SLOPE`, severe delinquency flags, and grade-cohort cross-account risk ranking.
