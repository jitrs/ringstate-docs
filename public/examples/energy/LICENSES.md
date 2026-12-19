# Energy & Renewables Preset Attributions & Licenses

The example scripts in `examples/energy/` are clean-room `ringstate` DSL formulations inspired by standard renewable-energy performance modeling libraries.

## Solar PV Inverter Monitor (`solar_pv_monitor.txt`)

- **Upstream**: `pvlib-python` (<https://github.com/pvlib/pvlib-python>), Sandia National Laboratories & pvlib contributors
- **License**: BSD 3-Clause License.
- **Standards**: IEC 61724-1 Photovoltaic System Performance Monitoring (Performance Ratio & temperature-corrected performance ratio).
- **Notes**: Computes STC Performance Ratio, temperature-adjusted efficiency, rolling 24-interval irradiance variability, power-vs-irradiance OLS coupling (`BETA`/`RSQUARE_XY`), degradation slope, plant-level cross-inverter peer deviation, and underperforming string alerts.

## Wind Turbine Power Curve & Yaw Diagnostics (`wind_power_curve.txt`)

- **Upstream**: NREL `OpenOA` — Open Operational Assessment (<https://github.com/NREL/OpenOA>), National Renewable Energy Laboratory
- **License**: BSD 3-Clause License.
- **Standards**: IEC 61400-12-1 Wind Turbine Power Performance Measurements.
- **Notes**: Computes swept-area power coefficient ($C_p$), capacity factor, rolling turbulence intensity, yaw cosine/sine alignment (`COS`/`SIN`) and cubic power loss, rolling power-wind `CORR`, and wind-farm peer curtailment ranking.
