import numpy as np
import pandas as pd
import pytest

from reuma.models import Blend, LightGBM, Ridge


@pytest.fixture(scope="module")
def data():
    index = pd.date_range("2024-06-01", periods=24 * 120, freq="h", tz="UTC")
    rng = np.random.default_rng(1)
    inputs = pd.DataFrame(
        {
            "hour": index.hour,
            "weekday": index.day_of_week,
            "month": index.month,
            "temperature": rng.normal(20, 5, len(index)),
            "hour_mean_week": 5000.0 + 50 * index.hour,
        },
        index=index,
    )
    return inputs, inputs["hour_mean_week"] + 20 * inputs["temperature"]


@pytest.mark.parametrize("make", [Ridge, lambda: LightGBM(trees=200), Blend])
def test_models_learn_a_simple_pattern_and_repeat_exactly(data, make):
    inputs, actual = data
    train, test = inputs.iloc[:-240], inputs.iloc[-240:]
    first = make().fit(train, actual.iloc[:-240]).predict(test)
    again = make().fit(train, actual.iloc[:-240]).predict(test)
    assert (first - actual.iloc[-240:]).abs().mean() < 25  # doing nothing would leave about 100
    pd.testing.assert_series_equal(first, again)
    assert first.index.equals(test.index)
