"""Run from the repository root with python -m carry.study."""
from dataclasses import replace

import numpy as np
import pandas as pd

from .data import ASSETS, RESULTS, download
from .model import Costs, daily, signals, simulate
from .stats import bootstrap, persistence, summary

BASE = Costs()
NAMES = ['passive', 'conditional', 'regime']


def combine(sleeves):
    # Each sleeve starts with 50% of NAV. No implicit transfers between assets.
    book = sum(sleeves) / len(sleeves)
    book['return'] = book.net / book.equity.shift(1, fill_value=1.)
    return book


def backtest(panels, positions, name, costs=BASE):
    legs = [simulate(panels[a].loc['2022':], positions[a][name], costs) for a in ASSETS]
    return combine(legs), legs


def decompose(book):
    totals = book.sum()
    return dict(funding=totals.funding, basis=totals.spot_pnl + totals.perp_pnl,
                fees=totals.fees, slippage=totals.slippage, financing=totals.financing,
                net=totals.net, turnover=totals.turnover,
                exposure=(book.committed / book.equity.shift(1, fill_value=1.)).mean())


def sensitivity(panels, weights):
    # Keep the forecast and entry dates fixed to isolate execution effects.
    rows = []
    for name in NAMES:
        for fee in [0, .5, 1, 1.5, 2]:
            for slip in [0, 1, 2, 4, 8]:
                c = Costs(BASE.spot_bp * fee, BASE.perp_bp * fee, slip, BASE.capital)
                book, _ = backtest(panels, weights, name, c)
                rows.append(dict(strategy=name, fee_multiplier=fee, slippage_bp=slip,
                                 cagr=summary(book['return'])['cagr']))
    return pd.DataFrame(rows)


def alternatives(panels, weights):
    rows = []
    for name in NAMES:
        for capital in [0., .03, .06]:
            book, _ = backtest(panels, weights, name, replace(BASE, capital=capital))
            rows.append(dict(strategy=name, scenario=f'capital_{capital:.0%}', **summary(book['return'])))
        for direction in (-1, 1):
            stressed = {a: p.assign(payment=p.payment + direction * .01 * p.proxy_abs)
                        for a, p in panels.items()}
            book, _ = backtest(stressed, weights, name)
            rows.append(dict(strategy=name, scenario=f'proxy_{direction:+d}%', **summary(book['return'])))
        # Ex-post attribution control only. This exposure is unknown in real time.
        fixed = {a: w.assign(control=w[name].mean()) for a, w in weights.items()}
        control, _ = backtest(panels, fixed, 'control')
        rows.append(dict(strategy=name, scenario='matched_exposure', **summary(control['return'])))
    return pd.DataFrame(rows)


def run():
    raw = download()
    panels = {a: daily(d) for a, d in raw.items()}
    gaps = []
    for asset, fields in raw.items():
        t = pd.date_range('2021-01-01 08:00', '2026-01-01', freq='8h', tz='UTC')
        for dt in t.difference(fields['mark'].index):
            gaps.append((asset, dt, fields['perp'][dt], fields['rate'][dt]))
    pd.DataFrame(gaps, columns=['asset', 'settlement', 'perp_open', 'funding_rate']).to_csv(
        RESULTS / 'mark_proxies.csv', index=False)
    weights = {a: signals(p, BASE).loc['2022':] for a, p in panels.items()}
    pd.DataFrame({a: persistence(p) for a, p in panels.items()}).T.to_csv(
        RESULTS / 'persistence.csv', index_label='asset')
    metrics, attribution, periods, ledgers, knobs = [], [], [], [], []
    returns = pd.DataFrame(index=weights['BTC'].index)
    for asset, panel in panels.items():
        for year in range(2022, 2026):
            prior = panel[panel.index.year < year]
            knobs.append(dict(asset=asset, year=year, prior_days=len(prior),
                              vol_threshold=prior.vol.quantile(.75), hurdle_bp=BASE.hurdle * 1e4))
    pd.DataFrame(knobs).to_csv(RESULTS / 'calibration.csv', index=False)
    for name in NAMES:
        book, legs = backtest(panels, weights, name)
        returns[name] = book['return']
        for asset, ledger in zip(ASSETS, legs):
            ledgers.append(ledger.assign(asset=asset, strategy=name, weight=weights[asset][name]))
            metrics.append(dict(strategy=name, asset=asset, **summary(ledger['return'])))
        metrics.append(dict(strategy=name, asset='portfolio', **summary(book['return'])))
        attribution.append(dict(strategy=name, **decompose(book)))
        windows = {str(y): book.loc[str(y)] for y in range(2022, 2026)}
        windows['FTX_Nov22'] = book.loc['2022-11']
        for window, subset in windows.items():
            periods.append(dict(strategy=name, window=window, days=len(subset),
                                **summary(subset['return']), active_days=int((subset.committed > 0).sum())))
    pd.concat(ledgers).to_csv(RESULTS / 'sleeves.csv', float_format='%.12g')
    returns.to_csv(RESULTS / 'returns.csv')
    metrics = pd.DataFrame(metrics)
    metrics.to_csv(RESULTS / 'performance.csv', index=False)
    pd.DataFrame(attribution).to_csv(RESULTS / 'attribution.csv', index=False)
    pd.DataFrame(periods).to_csv(RESULTS / 'windows.csv', index=False)
    pd.concat([bootstrap(returns, n).assign(block_days=n) for n in [7, 30, 90]]).to_csv(
        RESULTS / 'intervals.csv', index_label='series')
    alternatives(panels, weights).to_csv(RESULTS / 'scenarios.csv', index=False)
    grid = sensitivity(panels, weights)
    grid.to_csv(RESULTS / 'cost_grid.csv', index=False)
    print(metrics.to_string(index=False))
    return panels, returns, grid


if __name__ == '__main__':
    run()
