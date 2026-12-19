# Industrial IoT & Telemetry Preset Attributions & Licenses

The example scripts in `examples/iot/` are clean-room `ringstate` DSL formulations adapted from the following open-source libraries, public datasets, and statistical quality control standards.

## tsfresh Minimal + Efficient (`tsfresh_efficient.txt`)

- **Upstream**: `tsfresh` — Time Series FeatuRe Extraction on basis of Scalable Hypothesis tests (<https://github.com/blue-yonder/tsfresh>)
- **License**: MIT License, Copyright (c) Blue Yonder GmbH.
- **Notes**: Rolling `w=20` implementations of canonical `tsfresh` Minimal and Efficient feature calculators (`mean`, `std`, `var`, `skew`, `kurt`, `min`, `max`, `median`, quantiles, `idxmax`/`idxmin`, `abs_energy`, `mean_abs_change`, `cid_ce`, linear trend `SLOPE`/`RSQUARE`/`RESI`, `ratio_beyond_2sigma`) plus fleet cross-section ranking.

## C-MAPSS Turbofan RUL (`cmapss_rul.txt`)

- **Upstream References**:
  - NASA Ames Prognostics Center of Excellence — C-MAPSS Turbofan Engine Degradation Simulation Data Set (A. Saxena & K. Goebel, 2008; U.S. Government Public Domain)
  - Microsoft Azure Predictive Maintenance (PdM) feature engineering template (<https://github.com/microsoft/SQL-Server-R-Services-Samples>, MIT License)
- **Notes**: Multi-sensor rolling telemetry, degradation slopes, thermal-speed OLS coupling, expanding baseline drift, composite health index, and fleet cross-section ranking.

## Statistical Process Control — Nelson Rules (`spc_nelson.txt`)

- **Upstream References**:
  - Western Electric Company (1956), *Statistical Quality Control Handbook* (Public Domain / standard statistical literature)
  - L. S. Nelson (1984), *The Shewhart Control Chart—Tests for Special Causes*, Journal of Quality Technology, 16(4), 237–239.
- **Notes**: Rolling control limits and Nelson Rules 1–3 & 5–8 expressed using `CUMSUM_RESET` run-length counters and rolling window counts, plus production-line cross-machine ranking.

## EV Battery Management System (`ev_battery_bms.txt`)

- **Upstream References**:
  - NASA Ames Prognostics Center of Excellence — Li-Ion Battery Aging Data Set (Public Domain)
  - Center for Advanced Life Cycle Engineering (CALCE), University of Maryland — Battery Data Repository
  - `PyBaMM` — Python Battery Mathematical Modelling (<https://github.com/pybamm-team/PyBaMM>, BSD 3-Clause License)
- **Notes**: Coulomb-counting Ah proxy (`CUMSUM`), instantaneous cell power, online internal resistance via rolling OLS (`BETA`/`RSQUARE_XY`), rolling voltage/temperature envelopes, thermal-runaway `SLOPE` alarm, and pack-level cross-cell imbalance ranking.

## IMU Human Activity Recognition & catch22 (`imu_catch22_har.txt`)

- **Upstream References**:
  - UCI Human Activity Recognition Using Smartphones Data Set (D. Anguita et al., 2013)
  - `catch22` — CAnonical Time-series CHaracteristics (<https://github.com/DynamicsAndNeuralSystems/catch22>, MIT License, C. H. Lubba et al., 2019)
- **Notes**: 3-axis acceleration magnitude (`HYPOT`), pitch/roll orientation angles (`ATAN2`), jerk (`DELTA`), rolling RMS and envelopes, lag-1 autocorrelation (`CORR` + `LAG`), gyro zero-crossing rate proxy, and zone-level cross-device activity ranking.
