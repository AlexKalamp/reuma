"""How accurate are the official forecast and "same as last week"? Data before 2026 only.

Both are scored on exactly the same hours. Figures go to data/cache.
"""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from check_entsoe import read

from reuma.days import ATHENS
from reuma.evaluate.metrics import FINAL_TEST_YEAR, same_as_last_week, score
from reuma.quality import to_hourly

FIGURES = Path("data/cache")
BLUE, ORANGE, INK = "#1f5fa8", "#c2541b", "#333333"
NAMES = {"official": "Official forecast", "last_week": "Same as last week"}
SEASONS = {12: "winter", 1: "winter", 2: "winter", 3: "spring", 4: "spring", 5: "spring"}
SEASONS |= {6: "summer", 7: "summer", 8: "summer", 9: "autumn", 10: "autumn", 11: "autumn"}


def load_table() -> pd.DataFrame:
    demand = to_hourly(read("load"))
    demand = demand[demand.index.tz_convert(ATHENS).year < FINAL_TEST_YEAR]
    official = to_hourly(read("load_forecast")).reindex(demand.index)
    return pd.DataFrame(
        {"actual": demand, "official": official, "last_week": same_as_last_week(demand)}
    )


def scores(table: pd.DataFrame, by) -> pd.DataFrame:
    rows = {
        (key, name): score(group["actual"], group[name])
        for key, group in table.groupby(by)
        for name in NAMES
    }
    return pd.DataFrame(rows).T.round({"MAE": 0, "RMSE": 0, "MAPE": 2, "bias": 0, "hours": 0})


def style(ax, title: str) -> None:
    ax.set_title(title, loc="left", fontsize=11)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", alpha=0.3)


def draw(table: pd.DataFrame, scored: pd.DataFrame) -> None:
    local = scored.index.tz_convert(ATHENS)
    fig, ax = plt.subplots(figsize=(8, 4.2), layout="constrained")
    for name, colour, line in (("official", BLUE, "-"), ("last_week", ORANGE, "--")):
        error = (scored[name] - scored["actual"]).abs().groupby(local.hour).mean()
        ax.plot(error.index, error, color=colour, ls=line, lw=2, label=NAMES[name])
    ax.set(xlabel="Hour of day, Athens time", ylabel="Average error, MW", ylim=(0, None))
    ax.set_xticks(range(0, 24, 3))
    ax.legend(frameon=False)
    style(ax, "Average error by hour, 2023-2025")
    fig.savefig(FIGURES / "benchmark_error_by_hour.png", dpi=150)

    fig, ax = plt.subplots(figsize=(8, 4.2), layout="constrained")
    local = table.index.tz_convert(ATHENS)
    monthly = table["actual"].groupby([local.year, local.month]).mean().unstack(0)
    for year, colour, line in ((2023, "#9a9a9a", ":"), (2024, ORANGE, "--"), (2025, BLUE, "-")):
        ax.plot(monthly.index, monthly[year], color=colour, ls=line, lw=2, label=str(year))
    ax.set(xlabel="Month", ylabel="Average demand, MW", ylim=(0, None), xticks=range(1, 13))
    ax.legend(frameon=False)
    style(ax, "Average Greek demand by month")
    fig.savefig(FIGURES / "demand_by_month.png", dpi=150)


def main() -> None:
    table = load_table()
    scored = table.dropna()
    print(f"{len(scored)} of {len(table)} hours scored; left out:")
    print(table.isna().sum().to_string())
    local = scored.index.tz_convert(ATHENS)
    print(scores(scored, lambda _: "all").to_string())
    groups = {
        "year": local.year,
        "season": local.month.map(SEASONS),
        "weekday": local.day_of_week,
        "quarter": local.tz_localize(None).to_period("Q").astype(str),
        "hour": local.hour,
    }
    for label, by in groups.items():
        print(f"\nby {label}\n{scores(scored, by).to_string()}")
    FIGURES.mkdir(parents=True, exist_ok=True)
    draw(table, scored)


if __name__ == "__main__":
    main()
