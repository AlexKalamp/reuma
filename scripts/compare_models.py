"""Try a fixed list of model settings on 2025, retraining every month."""

from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

from reuma.evaluate.backtest import rolling
from reuma.evaluate.metrics import score
from reuma.models import LightGBM, Ridge

CACHE = Path("data/cache")
YEAR = 2025
CANDIDATES = {f"ridge alpha={a}": (Ridge, {"alpha": a}) for a in (0.01, 0.1, 0.3, 1, 3, 10, 100)}
CANDIDATES |= {
    f"lightgbm leaves={leaves} min_rows={rows} {objective}": (
        LightGBM,
        {"leaves": leaves, "min_rows": rows, "objective": objective},
    )
    for leaves in (15, 31, 63)
    for rows in (40, 100)
    for objective in ("regression_l1", "regression")
}


def run(name: str) -> pd.Series:
    make, settings = CANDIDATES[name]
    rows = pd.read_pickle(CACHE / "inputs.pkl")
    return rolling(rows, lambda: make(**settings), YEAR).rename(name)


if __name__ == "__main__":
    with ProcessPoolExecutor(3) as pool:
        forecasts = pd.concat(pool.map(run, CANDIDATES), axis=1)
    forecasts.to_pickle(CACHE / "candidates.pkl")
    benchmarks = pd.read_pickle(CACHE / "benchmarks.pkl").reindex(forecasts.index)
    table = forecasts.join(benchmarks).dropna()
    names = ["official", "last_week", *CANDIDATES]
    result = pd.DataFrame({n: score(table["actual"], table[n]) for n in names}).T
    print(result.round({"MAE": 1, "RMSE": 1, "MAPE": 2, "bias": 1}).to_string())
