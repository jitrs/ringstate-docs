# Weather & Air Quality Preset Attributions & Licenses

The example scripts in `examples/weather/` are clean-room `ringstate` DSL formulations based on standard meteorological, psychrometric, and environmental-monitoring equations.

## Surface Weather Station (`weather_station.txt`)

- **Upstream References**:
  - `MetPy` (<https://github.com/Unidata/MetPy>, BSD 3-Clause License, UCAR/Unidata)
  - NOAA / National Weather Service Heat Index (Rothfusz regression equation, Public Domain)
  - Environment Canada / NOAA Joint Action Group Wind Chill Temperature Index (Public Domain)
  - World Meteorological Organization (WMO) Magnus-Tetens saturation vapor pressure / dew point formulation & barometric tendency conventions
- **Notes**: Computes Magnus dew point, domain-guarded Heat Index and Wind Chill, 3h/24h barometric pressure tendencies, 24h precipitation sums, peak wind gusts, storm risk index, and regional cross-station anomaly ranking.

## Air Quality Index & Fire Weather (`aqi_fire_weather.txt`)

- **Upstream References**:
  - U.S. Environmental Protection Agency (EPA) Technical Assistance Document for the Reporting of Daily Air Quality — Air Quality Index (AQI) PM2.5 piecewise linear breakpoints (U.S. Government Public Domain)
  - M. A. Fosberg (1978), *Weather in Wildland Fire Management: The Fire Weather Index*, USDA Forest Service (U.S. Government Public Domain)
  - Tetens saturation vapor pressure & Vapor Pressure Deficit (VPD) standard psychrometric formulation
- **Notes**: Computes 8h O3 & 24h PM2.5 rolling means, piecewise US EPA PM2.5 AQI, saturation vapor pressure (`EXP`) & VPD, Fosberg Fire Weather proxy, 24h peak AQI & fire-danger alerts, and air-basin cross-site hotspot ranking.
