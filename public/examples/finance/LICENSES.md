# Finance Preset Attributions & Licenses

The 13 finance factor and analytics scripts in `examples/finance/` are adapted to `ringstate` explicit-`.over(...)` syntax from the following upstream sources and published financial literature.

## Alpha360 (`alpha360.txt`) & Alpha158 (`alpha158.txt`)

- **Upstream**: Microsoft Qlib (`Alpha360DL` and `Alpha158DL` in `qlib/contrib/data/loader.py`), <https://github.com/microsoft/qlib>
- **License**: MIT License, Copyright (c) Microsoft Corporation.

```text
MIT License

Copyright (c) Microsoft Corporation.

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Alpha101 (`alpha101.txt`)

- **Upstream**: Zura Kakushadze, *101 Formulaic Alphas*, Appendix A (2016), <https://arxiv.org/abs/1601.00991>
- **Notes**: Mathematical factor definitions transcribed from the published academic paper Appendix A into `ringstate` explicit-`.over(...)` syntax, with fractional window/lag arguments floored to integers and boolean-to-numeric indicator conversions made explicit via `if(..., 1.0, 0.0)`.

## Alpha191 (`alpha191.txt`)

- **Upstream Paper**: Guotai Junan Securities (国泰君安证券), Li Chen & Liu Fubing (2017-06-15), *Multi-Factor Stock Selection System Based on Short-Term Price-Volume Characteristics* (《基于短周期价量特征的多因子选股体系——数量化专题之九十三》), Table 6.
- **Upstream Code Adaptation**: Adapted from `qweave` (`crates/qweave-factors/src/gtja_alpha191.rs`, commit `cb65e739ab9d218ea8f92da1e908851aa4d0e5c6`), <https://github.com/nori735/qweave>
- **License (`qweave`)**: MIT License, Copyright (c) 2026 zer0quant contributors.

```text
MIT License

Copyright (c) 2026 zer0quant contributors.

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## AlphaInspect (`alphainspect.txt`)

- **Upstream**: Inspired by `alphainspect` (<https://github.com/wukan1986/alphainspect>) and standard quantitative factor IC, rank-IC, quantile spread, and turnover evaluation methodology.
- **License**: MIT License (clean-room mathematical formulation in `ringstate` DSL).

## Low-Lag Trendline (`llt.txt`)

- **Upstream Paper**: Guangfa Securities (广发证券), *Low-Lag Trendline Timing Strategy* (《低延迟趋势线与交易性择时》, 2013).
- **Notes**: Second-order IIR low-lag trendline filter and crossover signals transcribed from the published mathematical recurrence into `ringstate` explicit-`.over(...)` syntax.

## Option Chain & Dealer GEX (`optchain.txt`)

- **Upstream Literature**:
  - F. Black & M. Scholes (1973), *The Pricing of Options and Corporate Liabilities*, Journal of Political Economy.
  - R. C. Merton (1973), *Theory of Rational Option Pricing*, Bell Journal of Economics and Management Science.
  - F. Black (1976), *The Pricing of Commodity Contracts*, Journal of Financial Economics.
  - G. Barone-Adesi & R. E. Whaley (1987), *Efficient Analytic Approximation of American Option Values*, Journal of Finance.
  - J. C. Cox, S. A. Ross & M. Rubinstein (1979), *Option Pricing: A Simplified Approach*, Journal of Financial Economics.
  - P. P. Boyle (1986), *Option Valuation Using a Three-Jump Process*, International Options Journal.
- **Notes**: Standard option pricing, Greeks, implied volatility, and dealer Gamma Exposure (GEX) formulas implemented cleanly in `ringstate`.

## Polars TA (`polars_ta.txt`)

- **Upstream**: `polars_ta` (<https://github.com/wukan1986/polars_ta>)
- **License**: MIT License, Copyright (c) wukan1986.
- **Notes**: Representative technical indicator and factor expressions adapted to `ringstate` explicit-`.over(...)` syntax.

## QuantStats (`quantstats.txt`)

- **Upstream**: `QuantStats` (<https://github.com/ranaroussi/quantstats>)
- **License**: Apache License, Version 2.0, Copyright (c) Ran Aroussi.
- **Notes**: Portfolio return, volatility, Sharpe/Sortino/PSR, VaR/CVaR, drawdown, and benchmark-relative OLS metrics adapted to `ringstate` rolling/expanding explicit-`.over(...)` syntax.

## RSRS (`rsrs.txt`)

- **Upstream Paper**: Everbright Securities (光大证券), *Resistance Support Relative Strength (RSRS) Market Timing* (《基于阻力支撑相对强度的市场择时》, 2017).
- **Notes**: Rolling high-on-low OLS slope, $R^2$, standardized RSRS, modified RSRS, and right-skewed RSRS transcribed from the published research report.

## TA-Lib (`talib.txt`)

- **Upstream**: `TA-Lib` (<https://ta-lib.org/>, BSD License) and `polars_ta.ta` (<https://github.com/wukan1986/polars_ta>, MIT License).
- **Notes**: Standard technical analysis indicators (overlap studies, momentum, volatility, volume) expressed in `ringstate` explicit-`.over(...)` syntax.

## High-Frequency Market-Making & Order-Book Microstructure (`lob_hft.txt`)

- **Upstream Repositories & Literature**:
  - `nkaz001/hftbacktest` (<https://github.com/nkaz001/hftbacktest>, MIT License): Order Book Imbalance (OBI), Micro-Price, and reservation-price quote skew examples.
  - `zihaofang96/OFI` (<https://github.com/zihaofang96/OFI>, MIT License) & R. Cont, A. Kukanov, S. Stoikov (2014), *The Price Impact of Order Book Events*, Journal of Financial Econometrics: Multi-level Order Flow Imbalance (MLOFI).
  - `hanxixuana/flowrisk` (<https://github.com/hanxixuana/flowrisk>, MIT License) & D. Easley, M. M. López de Prado, M. O'Hara (2012), *Flow Toxicity and Liquidity in a High-Frequency World*, Review of Financial Studies: Bulk Volume Classification (BVC) and VPIN.
  - A. S. Kyle (1985), *Continuous Auctions and Insider Trading*, Econometrica; R. Roll (1984), *A Simple Implicit Measure of the Effective Bid-Ask Spread in an Efficient Market*, Journal of Finance.
- **Notes**: Clean-room mathematical formulation in `ringstate` explicit-`.over(...)` syntax over 3-level L2 order-book and trade snapshots.

## FI-2010 10-Level Limit Order Book Features (`fi2010_lob.txt`)

- **Upstream Literature**:
  - A. N. Kercheval & Y. Zhang (2015), *Modelling High-Frequency Limit Order Book Dynamics with Support Vector Machines*, Quantitative Finance.
  - A. Ntakaris, M. Magris, J. Kanniainen, M. Gabbouj & A. Iosifidis (2018), *Benchmark Dataset for Mid-Price Forecasting of Limit Order Book Data with Machine Learning Methods*, Journal of Forecasting (FI-2010).
- **Notes**: Per-level spreads/mid-prices, cross-level spans and steps, cumulative depth imbalances, tick derivatives, top-5 OFI, and cross-sectional liquidity ranks expressed in `ringstate` explicit-`.over(...)` syntax over 10-level L2 order-book snapshots.
