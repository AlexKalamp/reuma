# Reuma

Daily forecast of Greek electricity demand, scored publicly against the official forecast.

**Status:** checking the data. No forecasts yet. The design is in [SPEC.md](SPEC.md) and the data findings are in [docs/data-notes.md](docs/data-notes.md).

## Setup

Needs Python 3.12 and a free [ENTSO-E](https://transparency.entsoe.eu) API token.

```
python3.12 -m venv .venv
.venv/bin/pip install -e ".[dev]"
cp .env.example .env    # then add your token
.venv/bin/pytest
```
