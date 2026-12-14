"""Independent reconciliation of the deliverables included in the repository."""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def test_reconcile_daily_books_and_attribution():
    ledger = pd.read_csv(ROOT / 'results/sleeves.csv')
    reported = pd.read_csv(ROOT / 'results/returns.csv', index_col='date')
    totals = pd.read_csv(ROOT / 'results/attribution.csv', index_col='strategy')
    assert len(ledger) == 1461 * 2 * 3
    for name, legs in ledger.groupby('strategy'):
        flows = legs.funding + legs.spot_pnl + legs.perp_pnl - legs.fees - legs.slippage - legs.financing
        cash = flows.groupby(legs.date).sum() / 2
        nav = (1 + reported[name]).cumprod()
        np.testing.assert_allclose(cash.cumsum() + 1, nav, atol=1e-10, rtol=0)
        assert abs(totals.loc[name, 'net'] - cash.sum()) < 1e-10


def test_published_grid_reproduces_base():
    cost = pd.read_csv(ROOT / 'results/cost_grid.csv')
    perf = pd.read_csv(ROOT / 'results/performance.csv')
    assert len(cost) == 75
    grid = cost[(cost.fee_multiplier == 1) & (cost.slippage_bp == 1)]
    actual = perf[perf.asset == 'portfolio']
    np.testing.assert_allclose(grid.cagr, actual.cagr)


def test_readme_embeds_all_six_figures():
    import re
    from PIL import Image

    report = (ROOT / 'README.md').read_text(encoding='utf-8')
    plots = re.findall(r'!\[[^\]]+\]\((figures/[^)]+\.png)\)', report)
    assert set(plots) == {f'figures/{name}.png' for name in
                          ('funding', 'persistence', 'growth', 'drawdown', 'sharpe', 'costs')}
    for path in plots:
        with Image.open(ROOT / path) as image:
            assert image.width >= 1400 and image.height >= 380
            image.verify()


def test_subpercent_drawdown_ticks_remain_distinct(monkeypatch):
    from carry import figures
    ticks = []

    def labels(fig, name):
        fig.set_dpi(210)
        fig.canvas.draw()
        ticks.extend(t.get_text() for t in fig.axes[0].get_yticklabels())
        figures.plt.close(fig)

    monkeypatch.setattr(figures, 'save', labels)
    figures.lines(pd.DataFrame({'passive': [0., -.0305]}), 'drawdown', 'Drawdown')
    assert len(ticks) == len(set(ticks))
