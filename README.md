# Reuma

Daily forecast of Greek electricity demand, scored publicly against the official forecast.

**Website:** [English](https://alexkalamp.github.io/reuma/) | [Ελληνικά](https://alexkalamp.github.io/reuma/el/)

**Status:** daily forecasts start with 1 January 2027. Each one is saved in `data/public` before the day it describes.

On 2025, the year used to choose the model, the official forecast had an average error of 146 MW, our best model 158 MW, and "same as last week" 437 MW. The final test on 2026 has not been run. [Backtest results](docs/backtest-2025.md)

- [SPEC.md](SPEC.md): design and rules
- [docs/data-notes.md](docs/data-notes.md): what we found in the data

## Setup

Needs Python 3.12 and a free [ENTSO-E](https://transparency.entsoe.eu) API token.

```
python3.12 -m venv .venv
.venv/bin/pip install -e ".[dev]"
cp .env.example .env    # then add your token
.venv/bin/pytest
```

## Reproduce the backtest

```
.venv/bin/python scripts/fetch_entsoe.py
.venv/bin/python scripts/fetch_weather.py      # about 7 minutes, limited by the free service
.venv/bin/python scripts/score_benchmarks.py
.venv/bin/python scripts/build_inputs.py
.venv/bin/python scripts/compare_models.py
.venv/bin/python scripts/backtest_2025.py
```

## Daily jobs

```
.venv/bin/python -m reuma.cli forecast --rehearsal
```

Commands: `forecast`, `snapshot`, `wind-solar` and `score`. With `--rehearsal` they write to `data/rehearsal`, which is never scored. Without it they write to `data/public`, where a saved file can never be changed.

## Website

```
.venv/bin/python -m reuma.cli site    # writes site/public/data from data/public
cd site && npm ci && npm run dev
```

## Data sources

ENTSO-E Transparency Platform and ADMIE (electricity), Open-Meteo.com (weather, CC BY 4.0). This project is not commercial.
