<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/logo-dark.svg">
    <img src="assets/logo.svg" alt="Reuma" height="84">
  </picture>
</p>

<p align="center">
  <b>Tomorrow's electricity demand in Greece, forecast every morning<br>and scored in public against the official forecast.</b>
</p>

<p align="center">
  <a href="https://alexkalamp.github.io/reuma/">Website</a> |
  <a href="https://alexkalamp.github.io/reuma/el/">Ελληνικά</a> |
  <a href="https://alexkalamp.github.io/reuma/method/">How it works</a> |
  <a href="docs/backtest-2025.md">Results</a>
</p>

<p align="center">
  <a href="https://github.com/AlexKalamp/reuma/actions/workflows/tests.yml"><img src="https://github.com/AlexKalamp/reuma/actions/workflows/tests.yml/badge.svg?branch=main" alt="Tests"></a>
  <a href="https://github.com/AlexKalamp/reuma/actions/workflows/morning.yml"><img src="https://github.com/AlexKalamp/reuma/actions/workflows/morning.yml/badge.svg?branch=main" alt="Morning forecast"></a>
</p>

Electricity is hard to store in large amounts, so production has to match use at every moment. Power stations, imports and storage are planned a day ahead, starting from a forecast of demand. Greece already has an official one.

**Reuma asks how close a small, free and open model can get to it, and when it does better or worse.** The name is Greek (ρεύμα) for "electric current".

Live forecasts start with 1 January 2027. That day is left out of the average scores, because the official forecast for it was saved too early. The first day that counts is 2 January, scored on 4 January 2027.

## Results so far

This is a test on past data: 2025 replayed month by month, with each month forecast by a model trained only on earlier days.

| All of 2025 | Average error | Share of demand |
|---|---:|---:|
| **Official forecast** | **146 MW** | **2.6%** |
| Reuma | 158 MW | 2.7% |
| Same as last week | 437 MW | 7.5% |

The official forecast won, by a gap small enough to be luck (Diebold-Mariano test, p = 0.13). Reuma was ahead in May, June, September, October and November, and clearly behind in January and February, months it had never seen in training.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/backtest_by_month_dark.png">
  <img src="docs/figures/backtest_by_month.png" alt="Average error by month in 2025. Reuma and the official forecast stay between 100 and 225 MW. Same as last week ranges from about 175 to 660 MW.">
</picture>

2025 was also used to choose the model, which makes Reuma's number look slightly too good. The stricter test is 2026. It will be run once, and published whatever it says. [Full results](docs/backtest-2025.md)

## How it works

```mermaid
flowchart LR
    A["Morning<br>demand and weather"] --> B["Forecast saved<br>before 11:00"]
    B --> C["Afternoon<br>official forecast saved"]
    C --> D["Evening<br>wind and solar saved,<br>finished days scored"]
    B & C & D --> E["Website<br>updated"]
```

- **Inputs:** a weather forecast for five cities, the calendar with Greek holidays and Orthodox Easter, and recent demand.
- **Model:** the plain average of two models. Ridge regression is simple and handles conditions it has rarely seen. LightGBM, a set of small decision trees, finds combinations that a formula misses. They make different mistakes, and some cancel out.
- **Likely range:** taken from the model's own recent errors at each hour. Real demand should fall inside it about 8 times out of 10.
- **Running it:** GitHub Actions does the daily work and GitHub Pages hosts the site. A free Cloudflare timer starts the jobs again in case GitHub misses one. There is no server and nothing to pay.

## Keeping the score honest

| Rule | How it is enforced |
|---|---|
| No information from the future | Demand after 06:00 and weather runs newer than 12:00 UTC the day before are not allowed. A test checks it, for past data too. |
| Saved forecasts never change | Each one is a file in this repository. A check fails if a saved file is edited or deleted. |
| Missed days stay missed | Nothing is filled in afterwards, and the site shows the gap. |
| Everyone is scored on the same hours | The model, the official forecast and "same as last week". |
| No early winner | The site names one only after 30 scored days, and only if a statistical test agrees. |

## Run it yourself

You need Python 3.12, Node 24 and a free API token from the [ENTSO-E Transparency Platform](https://transparency.entsoe.eu).

```bash
python3.12 -m venv .venv
.venv/bin/pip install -e ".[dev]"
cp .env.example .env                                # then add your token
.venv/bin/pytest
.venv/bin/python -m reuma.cli forecast --rehearsal  # a practice forecast, never scored
```

<details>
<summary>Start the website</summary>

```bash
.venv/bin/python -m reuma.cli site    # prepares the saved records for the site
cd site
npm ci
npm run dev
```

</details>

<details>
<summary>Reproduce the 2025 results</summary>

```bash
.venv/bin/python scripts/fetch_entsoe.py
.venv/bin/python scripts/fetch_weather.py      # about 7 minutes, limited by the free service
.venv/bin/python scripts/score_benchmarks.py
.venv/bin/python scripts/build_inputs.py
.venv/bin/python scripts/compare_models.py
.venv/bin/python scripts/backtest_2025.py
```

</details>

## What is where

| Folder | Contents |
|---|---|
| [`src/reuma`](src/reuma) | Data sources, model inputs, models, scoring and the daily jobs |
| [`site`](site) | The website, in TypeScript with Vite and Chart.js |
| [`data`](data) | Training history, practice runs and, from 31 December 2026, the live record in `data/public` |
| [`scripts`](scripts) | Data checks and the test on past data |
| [`tests`](tests) | Python tests, which never call a live service |
| [`docs`](docs) | [Results](docs/backtest-2025.md) and [data notes](docs/data-notes.md) |
| [`SPEC.md`](SPEC.md) | The full design and the reasons behind it |

## Limits

- The official figures are sometimes corrected later. The 2025 test could only use the corrected versions. Live, the project saves what was visible on the day.
- The model has less than three years of history, so unusual weather is hard for it.
- "Greenest hours" counts wind and solar only, not hydropower, imports or exports.

## Data and licence

- **Electricity:** [ENTSO-E Transparency Platform](https://transparency.entsoe.eu) and [ADMIE](https://www.admie.gr), the Greek grid operator. ADMIE allows its data to be published here because the project is not commercial.
- **Weather:** [Open-Meteo.com](https://open-meteo.com), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), averaged over five cities.
- **Code:** [MIT licence](LICENSE). It does not cover the files in `data`, which stay under their sources' terms. Ask ADMIE before using its data commercially.

A student project, not connected to ENTSO-E or ADMIE.
