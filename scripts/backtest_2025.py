"""Backtest results for 2025, the year used to choose the model. These are not final results.

Prints every table in docs/backtest-2025.md and draws its figures into data/cache.
"""

from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from reuma.days import ATHENS
from reuma.evaluate.backtest import rolling
from reuma.evaluate.bands import past_error_band
from reuma.evaluate.metrics import score
from reuma.evaluate.significance import diebold_mariano
from reuma.features import is_holiday
from reuma.models import Blend, LightGBM, Ridge

CACHE = Path("data/cache")
MODELS = {"ridge": Ridge, "lightgbm": LightGBM, "blend": Blend}
NAMES = ["blend", "ridge", "lightgbm", "fallback", "official", "last_week"]
SEASONS = ["winter", "spring", "summer", "autumn"]
WEATHER = ["temperature", "humidity", "cloud", "wind", "heating", "cooling", "temperature_day"]
WEATHER += ["cloud_day", "warmer_than_2d", "warmer_than_7d"]
HOLIDAYS = ["holiday", "before_holiday", "after_holiday", "easter_days", "day_off"]
HOLIDAYS += ["day_off_2d", "day_off_7d"]
GROUPS = {
    "weather": WEATHER,
    "holidays": HOLIDAYS,
    "this morning": ["morning_mean", "morning_change_1d", "morning_change_7d"],
}


def job(task: tuple) -> pd.Series:
    name, model, file, year, first_month, without = task
    rows = pd.read_pickle(CACHE / file).drop(columns=list(without))
    return rolling(rows, MODELS[model], year, first_month).rename(name)


def show(title: str, table: pd.DataFrame, digits: int = 0) -> None:
    print(f"\n## {title}\n{table.round(digits).to_string()}")


def draw(table: pd.DataFrame, errors: pd.DataFrame) -> None:
    lines = {
        "blend": ("Our model", "-"),
        "official": ("Official forecast", "--"),
        "last_week": ("Same as last week", ":"),
    }
    themes = {  # the website's colours, for GitHub's light and dark pages
        "": ("white", "#123440", "#cfdfe3", ("#0086a0", "#b5500a", "#7d929a")),
        "_dark": ("#0d1117", "#e6f1f4", "#2a4753", ("#22a7c4", "#dd7a33", "#8ba2ab")),
    }
    local = table.index.tz_convert(ATHENS)
    months = [date(2025, month, 1).strftime("%b") for month in range(1, 13)]
    views = (
        ("hour", local.hour, range(0, 24, 3), [f"{hour:02d}:00" for hour in range(0, 24, 3)]),
        ("month", local.month, range(1, 13), months),
    )
    for suffix, (page, ink, rule, colours) in themes.items():
        style = {"text.color": ink, "xtick.color": ink, "ytick.color": ink, "font.size": 11}
        for by, groups, ticks, labels in views:
            with plt.rc_context(style):
                fig, ax = plt.subplots(figsize=(8, 4), layout="constrained", facecolor=page)
                ax.set_facecolor(page)
                for (name, (text, line)), colour in zip(lines.items(), colours, strict=True):
                    mean = errors[name].groupby(groups).mean()
                    ax.plot(mean.index, mean, color=colour, ls=line, lw=2.2, label=text)
                ax.set(ylim=(0, None), xticks=ticks, xticklabels=labels)
                title = f"Average error by {by}, MW (test on past data, 2025)"
                ax.set_title(title, loc="left", fontsize=12, weight="bold", pad=34)
                ax.spines[:].set_visible(False)
                ax.tick_params(length=0)
                ax.grid(axis="y", color=rule, lw=0.8)
                place = {"loc": "lower left", "bbox_to_anchor": (-0.01, 1), "ncols": 3}
                ax.legend(frameon=False, **place)
                fig.savefig(CACHE / f"backtest_by_{by}{suffix}.png", dpi=150)
                plt.close(fig)


def main() -> None:
    tasks = [(m, m, "inputs.pkl", 2025, 1, ()) for m in MODELS]
    tasks += [("fallback", "ridge", "inputs_no_morning.pkl", 2025, 1, ())]
    tasks += [("history", "blend", "inputs.pkl", 2024, 9, ())]
    tasks += [(f"no {g}", "blend", "inputs.pkl", 2025, 1, tuple(c)) for g, c in GROUPS.items()]
    with ProcessPoolExecutor(3) as pool:
        done = {series.name: series for series in pool.map(job, tasks)}
    history = done.pop("history")
    benchmarks = pd.read_pickle(CACHE / "benchmarks.pkl")
    band = past_error_band(pd.concat([history, done["blend"]]), benchmarks["actual"])
    table = pd.DataFrame(done).join(benchmarks).join(band).dropna()
    table.to_pickle(CACHE / "backtest_2025.pkl")

    actual = table["actual"]
    scored = pd.DataFrame({n: score(actual, table[n]) for n in [*NAMES, *done] if n in table}).T
    show("All of 2025", scored, 2)
    errors = table[NAMES].sub(actual, axis=0).abs()
    local = table.index.tz_convert(ATHENS)
    dates = pd.Series(local.date, index=table.index)
    show("MAE by month", errors.groupby(local.month).mean())
    show("MAE by hour", errors.groupby(local.hour).mean())
    season = np.array(SEASONS)[local.month % 12 // 3]
    show("MAE by season", errors.groupby(season).mean())
    show("MAE by weekday (0 = Monday)", errors.groupby(local.day_of_week).mean())
    show("MAE by holiday", errors.groupby(dates.map(is_holiday).to_numpy()).mean())

    inputs = pd.read_pickle(CACHE / "inputs.pkl").reindex(table.index)
    warm = inputs["temperature_day"].groupby(dates).first().rank(pct=True)
    kind = pd.cut(warm, [0, 0.1, 0.9, 1], labels=["coldest 10%", "middle", "hottest 10%"])
    show("MAE by temperature", errors.groupby(dates.map(kind).to_numpy()).mean())

    daily = errors.groupby(dates.to_numpy()).mean()
    for name in ("blend", "ridge"):
        for span, days in (("all 2025", daily), ("May-December", daily.iloc[120:])):
            result = diebold_mariano(days[name] - days["official"])
            better = (days[name] < days["official"]).mean()
            print(f"{name} minus official, {span}: {result}, better on {better:.0%} of days")

    peaks = table[[*NAMES, "actual"]].groupby(dates.to_numpy())
    size, hour = peaks.max(), peaks.agg(lambda day: day.idxmax())
    peak = pd.DataFrame(
        {
            "size error, MW": size[NAMES].sub(size["actual"], axis=0).abs().mean(),
            "same hour, %": hour[NAMES].eq(hour["actual"], axis=0).mean() * 100,
        }
    )
    show("Daily peak", peak)

    inside = actual.between(table["low"], table["high"])
    print(f"\nInside the band: {inside.mean():.1%}; width {(table.high - table.low).mean():.0f} MW")
    print(inside.groupby(local.month).mean().round(2).to_dict())
    draw(table, errors)


if __name__ == "__main__":
    main()
