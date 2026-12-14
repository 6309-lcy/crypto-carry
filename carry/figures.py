"""Rebuild all numerical results and six paper exhibits."""
import matplotlib
matplotlib.use('Agg')
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
import numpy as np
import pandas as pd
import seaborn as sns

from .data import ROOT
from .stats import drawdown
from .study import run

OUT = ROOT / 'figures'
INK, GREEN, ORANGE = '#213958', '#008573', '#c65727'
STYLE = {'passive': (INK, '-'), 'conditional': (GREEN, '-'), 'regime': (ORANGE, '--'),
         'BTC': (INK, '-'), 'ETH': (GREEN, '-')}


def save(fig, name):
    fig.savefig(OUT / f'{name}.png', dpi=210, facecolor='white')
    plt.close(fig)


def lines(data, name, title, percent=True, height=2.85):
    fig, ax = plt.subplots(figsize=(9.6, height), layout='constrained')
    ax.set_title(title, loc='left', fontsize=12, color=INK, weight='bold', pad=13)
    for key in data:
        color, style = STYLE[key]
        label = key.title() if key.islower() else key
        ax.plot(data.index, data[key], style, color=color, lw=1.7 if key == 'conditional' else 1.35,
                label=label, alpha=.94)
    ax.legend(loc='lower right', bbox_to_anchor=(1, 1.01), ncol=len(data.columns),
              frameon=False, fontsize=10, borderaxespad=0, columnspacing=1.2)
    ax.axhline(0, color='#8294a8', lw=.8, zorder=0)
    ax.grid(axis='y', color='#dbe2e9', lw=.7)
    ax.set_axisbelow(True)
    ax.margins(x=.015, y=.10)
    if percent:
        ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=1 if name == 'drawdown' else 0))
    if isinstance(data.index, pd.DatetimeIndex):
        ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 7]))
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%b %y'))
    else:
        ax.set_xticks([1, 5, 10, 15, 20, 25, 30])
    sns.despine(ax=ax, left=True, bottom=True)
    save(fig, name)


def charts(panels, returns, grid):
    OUT.mkdir(exist_ok=True)
    sns.set_theme(style='white', rc={'xtick.color': INK, 'ytick.color': INK,
                                   'xtick.labelsize': 10, 'ytick.labelsize': 10})
    rates = pd.DataFrame({a: p.rate for a, p in panels.items()})
    lines(rates.rolling(30).mean() * 365, 'funding', 'Annualized funding  /  trailing 30 days')
    acf = pd.DataFrame({a: [r.autocorr(i) for i in range(1, 31)] for a, r in rates.items()},
                       index=range(1, 31))
    lines(acf, 'persistence', 'Funding autocorrelation  /  lag in days', percent=False, height=2.45)
    lines((1 + returns).cumprod() - 1, 'growth', 'Cumulative net return', height=3.55)
    lines(drawdown(returns), 'drawdown', 'Daily drawdown from peak')
    window = returns.rolling(90)
    # Recompute directly for nearly flat windows to avoid residual rolling variance.
    vol = window.apply(lambda x: np.std(x, ddof=1), raw=True)
    lines(np.sqrt(365) * window.mean() / vol.where(vol > 1e-12),
          'sharpe', 'Rolling Sharpe ratio  /  90 days', percent=False)
    fig, ax = plt.subplots(figsize=(9.6, 3.1), layout='constrained')
    table = grid[grid.strategy == 'conditional'].pivot(index='fee_multiplier',
                                                      columns='slippage_bp', values='cagr')
    sns.heatmap(table * 100, cmap=sns.diverging_palette(25, 170, as_cmap=True), center=0,
                linewidths=2, cbar=False, annot=True, fmt='.2f', ax=ax, annot_kws={'fontsize': 11})
    ax.add_patch(plt.Rectangle((1, 2), 1, 1, fill=False, edgecolor=INK, lw=2.6))
    ax.set_title('Conditional carry  /  compound annual return (%)', loc='left',
                 fontsize=12, color=INK, weight='bold', pad=9)
    ax.set_xlabel('Slippage per leg, basis points', fontsize=10)
    ax.set_ylabel('Fee multiplier', fontsize=10)
    ax.tick_params(axis='y', rotation=0)
    save(fig, 'costs')


if __name__ == '__main__':
    charts(*run())
