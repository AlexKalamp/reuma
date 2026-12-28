import numpy as np
import pandas as pd
import pytest

from reuma.evaluate.significance import diebold_mariano


def test_worked_example_without_lags():
    # mean 2, variance (dividing by n) 2, n = 5: statistic = 2 / sqrt(2 / 5),
    # times the small-sample correction sqrt((5 + 1 - 2) / 5) for a horizon of one
    result = diebold_mariano(pd.Series([0.0, 1, 2, 3, 4]), lags=0)
    assert result["statistic"] == pytest.approx(2 / np.sqrt(2 / 5) * np.sqrt(4 / 5))
    assert result["mean"] == 2


def test_worked_example_with_one_lag():
    # values around the mean: -2 -1 0 1 2; first autocovariance = (2 + 0 + 0 + 2) / 5 = 0.8
    # Bartlett weight 1/2, so long-run variance = 2 + 2 * 0.5 * 0.8 = 2.8
    result = diebold_mariano(pd.Series([0.0, 1, 2, 3, 4]), lags=1)
    correction = np.sqrt((5 + 1 - 4 + 2 * 1 / 5) / 5)
    assert result["statistic"] == pytest.approx(2 / np.sqrt(2.8 / 5) * correction)


def test_no_difference_is_not_significant_and_order_flips_the_sign():
    noise = pd.Series(np.random.default_rng(0).normal(0, 1, 400))
    noise -= noise.mean() - 0.01
    assert diebold_mariano(noise)["p"] > 0.5
    assert diebold_mariano(noise)["statistic"] == pytest.approx(
        -diebold_mariano(-noise)["statistic"]
    )


def test_missing_days_are_refused():
    with pytest.raises(ValueError):
        diebold_mariano(pd.Series([1.0, np.nan, 2.0]))
