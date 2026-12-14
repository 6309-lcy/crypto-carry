"""Daily decisions at 00:00 UTC and equal-unit hedges at 01:00 UTC."""
from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class Costs:
    spot_bp: float = 10
    perp_bp: float = 5
    slip_bp: float = 1
    capital: float = .03

    @property
    def hurdle(self):
        # 30-day expected holding horizon. One unit of spot needs two units of capital.
        round_trip = 2 * (self.spot_bp + self.perp_bp + 2 * self.slip_bp) / 10000
        return round_trip / 30 + 2 * self.capital / 365


def daily(data, end='2026-01-01'):
    dates = pd.date_range('2021-01-01', end, freq='D', tz='UTC', name='date')
    events = pd.date_range(dates[0], dates[-1], freq='8h', inclusive='right')
    opens = dates + pd.Timedelta('1h')

    def require(field, index):
        series = data[field].reindex(index)
        if series.isna().any():
            raise ValueError(f'missing {field} at {series[series.isna()].index[0]}')
        return series

    rate = require('rate', events)
    mark = data['mark'].reindex(events)
    proxy = mark.isna()
    mark = mark.fillna(require('perp', events))
    panel = pd.DataFrame(index=dates[:-1])
    for field in ('spot', 'perp'):
        prices = require(field, opens).to_numpy()
        panel[field], panel['end_' + field] = prices[:-1], prices[1:]
    for field, values in {'payment': rate * mark, 'rate': rate, 'proxies': proxy,
                          'proxy_abs': (rate * mark).abs() * proxy}.items():
        panel[field] = values.to_numpy().reshape(-1, 3).sum(axis=1)
    # At the order cutoff, both midnight funding and the midnight spot open are known.
    panel['vol'] = np.log(require('spot', dates)).diff().rolling(30).std() * np.sqrt(365)
    settled = panel.rate.shift(1)
    history = settled.shift(1).rolling(90)
    panel['z'] = (settled - history.mean()) / history.std().replace(0, np.nan)
    return panel


def signals(panel, costs):
    forecast = panel.rate.shift(1).rolling(14).mean()
    on = forecast.gt(costs.hurdle)
    positions = pd.DataFrame({'passive': 1., 'conditional': on.astype(float)}, index=panel.index)
    # Annual expanding-window calibration, frozen throughout each evaluation year.
    thresholds = {}
    for year in panel.index.year.unique()[1:]:
        thresholds[year] = panel.vol[panel.index.year < year].quantile(.75)
    high_vol = panel.vol.gt(panel.index.year.map(thresholds))
    positions['regime'] = on.astype(float) * np.where(high_vol, .5, 1.)
    return positions


def simulate(panel, weights, costs):
    """One independently capitalized sleeve. Dollar flows per unit of initial equity."""
    weights = np.asarray(weights, dtype=float)
    if len(weights) != len(panel) or not np.all((weights >= 0) & (weights <= 1)):
        raise ValueError('one finite weight in [0, 1] required per day')
    equity, held = 1., 0.
    rows = []
    for i, day in enumerate(panel.itertuples()):
        initial = equity
        committed = initial * weights[i]
        units = committed / (2 * day.spot)
        change = abs(units - held)
        exit_units = units if i == len(panel) - 1 else 0.
        spot_turn = change * day.spot + exit_units * day.end_spot
        perp_turn = change * day.perp + exit_units * day.end_perp
        fees = (spot_turn * costs.spot_bp + perp_turn * costs.perp_bp) / 10000
        slippage = (spot_turn + perp_turn) * costs.slip_bp / 10000
        financing = committed * costs.capital / 365
        spot_pnl = units * (day.end_spot - day.spot)
        perp_pnl = units * (day.perp - day.end_perp)
        funding = units * day.payment
        net = funding + spot_pnl + perp_pnl - fees - slippage - financing
        equity += net
        if not np.isfinite(equity) or equity <= 0:
            raise ValueError(f'invalid equity at {day.Index}')
        rows.append((units, committed, spot_turn + perp_turn, funding, spot_pnl, perp_pnl,
                     fees, slippage, financing, net, equity, net / initial))
        held = units
    return pd.DataFrame(rows, index=panel.index, columns=[
        'units', 'committed', 'turnover', 'funding', 'spot_pnl', 'perp_pnl',
        'fees', 'slippage', 'financing', 'net', 'equity', 'return'])
