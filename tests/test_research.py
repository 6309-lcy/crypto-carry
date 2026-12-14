import numpy as np
import pandas as pd
import pytest


def sample(n=2):
    return pd.DataFrame(dict(spot=100., perp=100., end_spot=100., end_perp=100.,
                             payment=0., rate=0., vol=0.2, z=0.),
                        index=pd.date_range('2022-01-01', periods=n, tz='UTC'))


def test_equal_units_and_signed_flows():
    from carry.model import simulate, Costs
    df = sample(1)
    df.loc[:, ['end_spot', 'end_perp', 'payment']] = [115., 117., -0.2]
    out = simulate(df, [1.], Costs(0, 0, 0, 0))
    assert out.spot_pnl.iat[0] == pytest.approx(.075)
    assert out.perp_pnl.iat[0] == pytest.approx(-.085)
    assert out.funding.iat[0] == pytest.approx(-.001)
    assert out.equity.iat[0] == pytest.approx(.989)


def test_both_legs_open_close_and_capital_charge():
    from carry.model import simulate, Costs
    out = simulate(sample(1), [1.], Costs(10, 5, 1, .0365))
    assert out.fees.sum() == pytest.approx(.0015)
    assert out.slippage.sum() == pytest.approx(.0002)
    assert out.financing.sum() == pytest.approx(.0001)
    assert out.net.sum() == pytest.approx(-.0018)


def test_idle_day_and_exit():
    from carry.model import simulate, Costs
    df = sample(3)
    df['payment'] = [0., 10., 10.]
    out = simulate(df, [1., 0., 0.], Costs(10, 0, 0, 0))
    np.testing.assert_allclose(out.net, [-.0005, -.0005, 0])


def test_signal_uses_prior_days_and_lagged_volatility():
    from carry.model import signals, Costs
    df = sample(400)
    df['rate'] = .0003
    df.iloc[366, df.columns.get_loc('vol')] = 1.
    before = signals(df, Costs())
    df.loc[df.index[365]:, 'rate'] = -.01
    after = signals(df, Costs())
    pd.testing.assert_frame_equal(before.iloc[:366], after.iloc[:366])
    assert after.conditional.iloc[366] == 0
    assert before.regime.iloc[366] == 0.5
    assert before.regime.iloc[365] == 1


def test_daily_settlements_and_missing_marks():
    from carry.model import daily
    hours = pd.date_range('2021-01-01', periods=26, freq='h', tz='UTC')
    data = {key: pd.Series(100., index=hours) for key in ['spot', 'perp', 'mark']}
    data['rate'] = pd.Series([.25, .01, -.02, .04], index=hours[::8])
    data['mark'] = data['mark'].drop(hours[8])
    data['mark'].loc[hours[16]] = 110
    day = daily(data, '2021-01-02').iloc[0]
    assert day.payment == pytest.approx(2.8)
    assert day.proxies == 1
    assert day.rate == pytest.approx(.03)
    data['rate'] = data['rate'].drop(hours[16])
    with pytest.raises(ValueError, match='rate'):
        daily(data, '2021-01-02')


def test_first_day_loss_counts_as_drawdown():
    from carry.stats import drawdown
    np.testing.assert_allclose(drawdown(pd.Series([-.1, .1])), [-.1, -.01])


def test_block_intervals_and_paired_differences():
    from carry.stats import bootstrap
    x = np.arange(40) / 1e5
    intervals = bootstrap(pd.DataFrame({'passive': x, 'other': x + .0001}), 7)
    np.testing.assert_allclose(intervals.loc['other-passive'], [.0365, .0365], atol=1e-10)


def test_sleeve_aggregation_keeps_drift_and_ties_out():
    from carry.study import combine
    btc = pd.DataFrame({'equity': [1.2, 1.08], 'net': [.2, -.12], 'return': [.2, -.1]})
    eth = pd.DataFrame({'equity': [1., 1.], 'net': [0., 0.], 'return': [0., 0.]})
    portfolio = combine([btc, eth])
    np.testing.assert_allclose(portfolio['return'], [.1, -.06 / 1.1])
    assert portfolio.net.sum() == pytest.approx(.04)


def test_annual_calibration_never_sees_future_volatility():
    from carry.model import signals, Costs
    df = sample(730)
    df['rate'] = .001
    df.loc['2023':, 'vol'] = 2.
    assert (signals(df, Costs()).loc['2023':, 'regime'] == .5).all()


def test_zero_risk_window_has_no_sharpe():
    from carry.stats import summary
    assert np.isnan(summary(pd.Series([0.] * 40))['sharpe'])
