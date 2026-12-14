# When does crypto funding pay?

**BTC and ETH perpetual futures · Binance · 2021–2025**

[Trading rules](#trading-rules) · [Costs](#where-the-funding-went) · [Risk](#how-much-depended-on-2024) · [Uncertainty](#how-reliable-is-the-estimate) · [Reproduce the study](#reproduce-the-study)

A trader who bought spot and shorted the same number of coins in perpetual futures collected **13.93 USDT in funding per 100 USDT of starting equity** over four years. After trading costs, changes in the spot–futures spread and a 3% annual charge on committed capital, the trade **lost 0.92 USDT**.

Waiting for funding to clear an estimated cost threshold earned **2.55% cumulatively**, with 2.30% earned in 2024 alone. The assumption that matters most is what else the trader could have earned on the capital. At a zero capital charge, holding continuously won.

![Cumulative net returns of passive, conditional and volatility-adjusted carry from 2022 through 2025](figures/growth.png)

*The two timing rules overlap for most of the sample. The study uses 2021 to initialize the signals and evaluates 1,461 holding days from 2022 through 2025. All results are historical simulations.*

| Strategy | Total return | Compound annual return | Annual volatility | Sharpe | Max drawdown | Average capital deployed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Passive | −0.92% | −0.23% | 0.33% | −0.70 | −3.05% | 100.00% |
| Conditional | **2.55%** | **0.63%** | 0.24% | 2.60 | −0.35% | 19.44% |
| Regime | 2.42% | 0.60% | 0.24% | 2.49 | −0.35% | 19.18% |

[Portfolio and asset results](results/performance.csv) · [Daily returns](results/returns.csv) · [Account ledgers](results/sleeves.csv)

## Does high funding persist?

Perpetual futures have no expiry. Periodic payments between long and short traders help anchor the contract price to the spot market. When funding is positive, longs pay shorts. Negative rates reverse the payment. A timing rule can help if high rates last long enough to repay the cost of opening and closing both positions.

![Thirty-day average funding rates on BTC and ETH, annualized on futures notional](figures/funding.png)

*The chart multiplies the trailing 30-day mean daily rate by 365. It measures gross funding on futures notional. The portfolio also commits capital to spot and collateral.*

![BTC and ETH daily funding autocorrelation at lags of one to thirty days](figures/persistence.png)

*The plot uses all five years. During 2022–2025, the one-day correlations were 0.83 for BTC and 0.73 for ETH.*

For a forward check, compare the latest settled daily rate with the preceding 90 days. A high reading exceeds the historical mean by more than two standard deviations. The table measures **the following day's funding**, in basis points (1 bp = 0.01%).

| Asset | High readings | Mean after high reading | Mean after other readings | Full-sample ADF statistic |
| --- | ---: | ---: | ---: | ---: |
| BTC | 45 | 8.53 bp | 1.78 bp | −4.39 |
| ETH | 49 | 7.48 bp | 1.65 bp | −5.08 |

High readings cluster, so 45 observations can represent far fewer than 45 independent opportunities. The augmented Dickey–Fuller (ADF) tests reject a unit root for both series at *p* < 0.001. They use an intercept and select up to 21 lags by the Akaike information criterion. Funding can still change across market regimes. [View the estimates](results/persistence.csv).

## Trading rules

Each asset starts with half the portfolio's equity and compounds independently. When an account deploys capital, half buys spot and half backs an equal-quantity short in the linear USDT perpetual. Unallocated cash earns zero excess return.

| Rule | Decision for each asset |
| --- | --- |
| Passive | Maintain the hedge every day. |
| Conditional | Enter or remain invested when the trailing 14-day mean daily funding rate exceeds **2.777 bp**. Otherwise close the hedge. |
| Regime | Apply the conditional rule and halve the position when 30-day annualized spot volatility exceeds its historical 75th percentile. Refit the cutoff each January using only preceding years. |

The assumed fees are 10 bp for spot and 5 bp for the perpetual, plus 1 bp of slippage on each leg, each way. A round trip costs approximately 34 bp of spot notional. Spreading that over a 30-day forecast horizon and charging 3% annually on twice the spot notional gives `34 / 30 + 2 × 300 / 365 = 2.777 bp` per day. Positions can close sooner. The 90-day score above is a separate diagnostic.

**A holding day in UTC**

| Time | What the model does |
| --- | --- |
| 00:00 | Observe the latest funding settlement and midnight spot price. Compute volatility from spot log returns and the signal from completed funding days. |
| 01:00 | Use the hourly opens to rebalance both legs. Charge trading costs on the change in coin quantity. |
| 08:00, 16:00, next 00:00 | Collect or pay the three funding settlements on the position already held. |
| Next 01:00 | Mark both legs, deduct the capital charge and rebalance. Close both legs at the final open on 1 January 2026. |

For account equity `E`, allocation `w` and spot price `S`, the quantity on each leg is `q = w × E / (2 × S)`. The price component of profit is `q × (change in spot − change in perpetual)`. Add `q × sum(mark price × funding rate)` across settlements and deduct fees, slippage and capital costs. Portfolio returns use the combined account equity, allowing weights to drift.

[Simulation code](carry/model.py) · [Annual calibration](results/calibration.csv) · [Experiment definitions](carry/study.py)

## Where the funding went

The table follows 100 USDT of starting equity through the four-year simulation. Costs are positive deductions. Rounding can affect the last digit.

| Strategy | Funding | Spread P&L | Fees | Slippage | Capital charge | Net P&L |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Passive | 13.93 | −0.13 | 2.51 | 0.33 | 11.87 | **−0.92** |
| Conditional | 6.72 | +0.17 | 1.74 | 0.23 | 2.36 | **+2.55** |
| Regime | 6.59 | +0.16 | 1.77 | 0.24 | 2.33 | **+2.42** |

The conditional strategy collected less than half the passive strategy's funding. It saved 9.50 USDT in capital charges. A constant position sized to each asset's realized average conditional allocation lost 0.04% annually. That retrospective comparison uses future information to match exposure and serves only to assess timing.

### The ranking changes with the cost of capital

| Annual charge on deployed equity | Passive CAGR | Conditional CAGR | Regime CAGR |
| --- | ---: | ---: | ---: |
| 0% | **2.81%** | 1.22% | 1.18% |
| 3% | −0.23% | **0.63%** | 0.60% |
| 6% | −3.18% | **0.05%** | 0.02% |

CAGR is the compound annual growth rate. These scenarios hold the original trading signals fixed so that only the cost changes. A desk's collateral yield and funding terms determine the appropriate charge.

![Conditional compound annual return across 25 combinations of fees and slippage, with the base case outlined](figures/costs.png)

*At baseline fees, raising slippage from 1 to 8 bp per leg reduces conditional CAGR from 0.63% to 0.23%. Doubling fees at 8 bp slippage turns it negative at −0.20%.*

[Cash-flow attribution](results/attribution.csv) · [75 execution scenarios](results/cost_grid.csv) · [Capital, exposure and mark-price checks](results/scenarios.csv)

## How much depended on 2024?

Compounding the conditional strategy's daily returns **outside 2024 leaves a total gain of 0.25%** across the remaining three years. This calculation removes one year's returns from the observed path while retaining the original signals and account weights.

| Period | Passive | Conditional | Regime | Days with any conditional position |
| --- | ---: | ---: | ---: | ---: |
| 2022 | −2.69% | −0.06% | −0.06% | 11 |
| 2023 | +0.47% | +0.51% | +0.51% | 93 |
| 2024 | +2.61% | +2.30% | +2.17% | 191 |
| 2025 | −1.23% | −0.20% | −0.20% | 15 |

Conditional carry entered BTC nine times and ETH eight times. The volatility rule cut BTC exposure on only 15 days and left ETH unchanged. The small number of interventions limits what this sample can tell us about volatility management.

![Daily portfolio drawdowns relative to the highest equity reached so far](figures/drawdown.png)

*During the FTX collapse in November 2022, passive carry lost 0.43% and both timing rules stayed flat. The [stress window](results/windows.csv) uses Binance prices and excludes custody losses at a failed exchange.*

![Annualized Sharpe ratios computed over trailing 90-day windows](figures/sharpe.png)

*Gaps indicate insufficient history or zero variation in the window. The annualized Sharpe divides mean daily net return by its sample standard deviation and multiplies by √365. Idle days count. The model already deducts the capital charge and assumes zero additional risk-free return.*

## How reliable is the estimate?

The conditional strategy's **2.60 Sharpe** reflects low measured daily volatility. To quantify uncertainty, the study draws 5,000 circular block bootstrap paths of 1,461 days each. Each draw uses identical dates across strategies so the difference compares the same market conditions. Longer blocks preserve longer runs of related observations.

| 95% interval for annualized arithmetic mean | 7-day blocks | 30-day blocks | 90-day blocks |
| --- | ---: | ---: | ---: |
| Passive | −0.79% to +0.34% | −1.14% to +0.81% | −1.46% to +1.21% |
| Conditional | +0.21% to +1.11% | +0.02% to +1.43% | **−0.10% to +1.63%** |
| Regime | +0.18% to +1.06% | +0.01% to +1.37% | −0.10% to +1.55% |
| Conditional less passive, percentage points | +0.51 to +1.23 | +0.32 to +1.43 | +0.19 to +1.59 |

The paired advantage over passive carry remains positive across these intervals. The 90-day interval for conditional carry itself includes zero. The evidence for choosing between the rules is stronger than the evidence for a positive standalone return under the baseline assumptions. [Estimates](results/intervals.csv) · [Statistical methods](carry/stats.py)

### What the backtest cannot measure

Hourly opens approximate simultaneous execution. Daily marks can miss intraday margin calls, forced liquidation and temporary exposure while only one leg fills. The simulation excludes order-book impact, exchange failure, stablecoin depegs, taxes and transfer delays. It covers two surviving assets on one venue. A useful follow-up would freeze the rules and replay executable quotes and margin balances over an untouched period.

## Reproduce the study

Run from the repository root with Python 3.14 in PowerShell. All plots and numerical results are included.

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m carry.figures
.\.venv\Scripts\python -m pytest -q
```

`python -m carry.figures` rebuilds the analysis and all six plots. `python -m carry.study` rebuilds only the numerical results. The [bootstrap](carry/stats.py) uses seed 712. The [tests](tests/) check signal timing, settlement alignment, transaction costs, portfolio reconciliation and the figures embedded here.

<details>
<summary>Data sources, missing marks and file conventions</summary>

The [loader](carry/data.py) retrieves 488 monthly ZIPs from [Binance Vision](https://data.binance.vision/) and verifies each against the [SHA-256 manifest](results/archives.csv). The first run needs internet access. Later runs reuse the local `data/` cache. The inputs are BTCUSDT and ETHUSDT spot, USD-margined perpetual and mark-price hourly opens plus realized funding. January 2026 supplies the final settlement and closing prices.

The loader handles the 2025 [spot timestamp change](https://github.com/binance/binance-public-data), aligns small funding delays to the eight-hour grid and rejects duplicates and missing required prices or rates. All 10,956 asset-level settlements are present. Contemporaneous perpetual opens replace [30 missing mark prices](results/mark_proxies.csv), 15 during evaluation. Moving every substituted payment adversely by 1% changes passive cumulative return by less than 0.03 bp. Both timing rules were flat for those payments.

Output dates identify the start of each holding day. Returns and rates are decimal fractions unless a field ends in `_bp`. Each individual account starts at one unit of equity. Undefined ratios are blank. The [plotting code](carry/figures.py) reads the same simulation used to produce the tables. Update the figures quoted in this report if you change the model.

</details>
