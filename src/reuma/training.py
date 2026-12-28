"""Input rows for many past days, each built exactly as it would have been on that morning."""

from collections.abc import Mapping
from datetime import date

import pandas as pd

from reuma.features import InputGap, day_table


def build_rows(
    demand: pd.Series,
    weather: Mapping[date, pd.DataFrame],
    first: date,
    last: date,
    *,
    morning: bool = True,
) -> tuple[pd.DataFrame, list[str]]:
    """Inputs plus `target` and `actual`, and the reasons for any day left out."""
    tables, skipped = [], []
    for stamp in pd.date_range(first, last):
        target = stamp.date()
        try:
            table = day_table(target, demand, weather, morning=morning)
        except InputGap as problem:
            skipped.append(str(problem))
            continue
        table.attrs = {}
        table["target"] = target
        tables.append(table)
    rows = pd.concat(tables)
    rows["actual"] = demand.reindex(rows.index)
    return rows, skipped
