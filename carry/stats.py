"""Return statistics, using 365 trading days and daily portfolio marks."""
import numpy as np
import pandas as pd
from statsmodels.tsa.stattools import adfuller


def drawdown(returns):
    nav = (1 + returns).cumprod()
    return nav / nav.cummax().clip(lower=1.) - 1


def summary(returns):
    growth = (1 + returns).prod()
    return dict(total=growth - 1, cagr=growth ** (365 / len(returns)) - 1,
                mean_ann=365 * returns.mean(), volatility=returns.std() * np.sqrt(365),
                sharpe=np.sqrt(365) * returns.mean() / returns.std() if returns.std() else np.nan,
                max_drawdown=drawdown(returns).min(), worst_day=returns.min())


def bootstrap(returns, block, draws=5000, seed=712):
    """Circular moving blocks, with identical resampled dates across strategies."""
    n = len(returns)
    paired = returns.drop(columns='passive').sub(returns.passive, axis=0).add_suffix('-passive')
    data = pd.concat([returns, paired], axis=1)
    rng = np.random.default_rng(seed)
    starts = rng.integers(n, size=(draws, (n + block - 1) // block))
    samples = []
    for batch in np.array_split(starts, 50):
        idx = (batch[:, :, None] + np.arange(block)).reshape(len(batch), -1)[:, :n] % n
        samples.append(data.to_numpy()[idx].mean(axis=1) * 365)
    ci = np.quantile(np.vstack(samples), [.025, .975], axis=0)
    return pd.DataFrame(ci.T, columns=['lower', 'upper'], index=data.columns)


def persistence(panel):
    rates = panel.rate
    adf, p, lags = adfuller(rates, maxlag=21, autolag='AIC')[:3]
    oos = panel.loc['2022':]
    high = oos.z > 2
    return dict(adf=adf, p_value=p, lags=lags, acf1=rates.autocorr(),
                oos_acf1=oos.rate.autocorr(), high_n=high.sum(),
                after_high_bp=oos.rate[high].mean() * 1e4,
                otherwise_bp=oos.rate[~high].mean() * 1e4)
