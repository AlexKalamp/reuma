"""Is the difference between two forecasts larger than luck would explain?"""

import numpy as np
import pandas as pd
from scipy import stats


def diebold_mariano(difference: pd.Series, lags: int = 7) -> dict[str, float]:
    """Diebold-Mariano test on daily differences in average error (first minus second).

    A negative statistic means the first forecast is better. Errors on nearby days are alike, so
    the variance includes `lags` days of autocovariance with Bartlett weights (Newey-West).
    Harvey, Leybourne and Newbold's correction and a t distribution are used for small samples.
    """
    values = difference.to_numpy(dtype=float)
    n = len(values)
    if np.isnan(values).any() or n <= lags + 1:
        raise ValueError("needs complete daily values, more of them than lags")
    centred = values - values.mean()
    variance = centred @ centred / n
    for lag in range(1, lags + 1):
        variance += 2 * (1 - lag / (lags + 1)) * (centred[lag:] @ centred[:-lag]) / n
    horizon = lags + 1
    correction = np.sqrt((n + 1 - 2 * horizon + horizon * (horizon - 1) / n) / n)
    statistic = values.mean() / np.sqrt(variance / n) * correction
    return {
        "mean": float(values.mean()),
        "statistic": float(statistic),
        "p": float(2 * stats.t.sf(abs(statistic), df=n - 1)),
    }
