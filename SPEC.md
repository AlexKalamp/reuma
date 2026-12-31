# Reuma: Greek Electricity Demand Forecaster

Design spec, first agreed on 2026-12-24. Updated on 2026-12-28 after the data check.

"Reuma" (ρεύμα) is Greek for "electric current". Items marked **[call]** are design choices that can still change. Items marked **[verify]** must be checked against live docs or data before code depends on them.

## 1. Intent

A public website that forecasts tomorrow's hourly electricity demand in Greece, every day, and keeps an honest score against the grid operator's official forecast.

It is a CV project for an Electrical & Computer Engineering student. It has to show working software, sound forecasting method, and an English technical report with real error numbers.

**The research question:** how close can a small, free, open model get to the official day-ahead demand forecast for Greece, and when does it do better or worse?

## 2. Goals, non-goals, anti-goals

**Goals**
- One forecast per day for the next Greek calendar day, hour by hour, with an uncertainty band.
- Each forecast saved publicly before the day it describes, then scored once real demand is known.
- Three-way comparison: our model, the official forecast, and "same as last week".
- A reproducible backtest and technical report.
- Free to run and host. No server to keep awake.

**Non-goals for v1**
- Price forecasting, intraday updates, or forecasts beyond tomorrow.
- Our own wind and solar model. We use the official wind and solar forecast.
- Accounts, notifications, or native mobile apps.
- Deep-learning models. They can come later if the simple models leave clear room for improvement.

**Anti-goals (failure even if it "works")**
- Using information in a backtest that was not available at forecast time.
- Filling in a missed live forecast afterwards. A missed day stays visibly missing.
- Mixing backtest results with live results.
- Claiming to beat the official forecast without a fair comparison and a statistical test.

## 3. What the user sees

One responsive page with three sections, plus a Method page. Both are in English and Greek, at separate addresses (Greek added 2026-12-28).

```
REUMA                                   Method | Report | GitHub
Tomorrow, Fri 25 Dec      Forecast made 08:40 Athens time

  MW |          ___                 ____
     |     ____/   \____       ____/    \__     -- our forecast
     |____/             \_____/            \    ░░ likely range
     +------------------------------------      .. official
      00     06     12     18     24

  Peak: 19:00, x,xxx MW      Wind + solar: about xx% of demand
  Greenest hours: 11:00-15:00

SCOREBOARD            last 30 days | all live days
  Our model           MAE  xxx MW    x.x %
  Official forecast   MAE  xxx MW    x.x %
  Same as last week   MAE  xxx MW    x.x %
  Days scored: nn     Missed: n     Late: n

PAST DAYS   [ date picker ]  forecast vs official vs actual
```

- **Greenest hours** means the 3-hour or longer window with the highest expected wind + solar share of demand. The label says "wind + solar", because hydro, imports and exports are not included.
- **Best time to use power:** the visitor picks a number of hours and sees the run with the highest wind + solar share. It says greener, not cheaper. Hours that have begun are not offered. (Added 2026-12-30.)
- **Why the day looks like this:** forecast temperature, holidays and average demand next to the same weekday a week earlier. It describes what differs and does not claim to split the forecast into causes. (Added 2026-12-30.)
- **How weather drives demand,** on the Method page: one dot per day, up to the end of 2025. 2026 is added only after its final test. (Added 2026-12-30.)
- The wind + solar share appears only after the official forecast for it is published. Until then the page says "available this evening".
- Every chart has a text summary, and colours are not the only way to tell lines apart.
- If the newest forecast is stale, a banner says so. The page never presents an old forecast as tomorrow's.

## 4. Data

| Data | Source | Use |
|---|---|---|
| Actual total load | ENTSO-E 6.1.A | Training, scoring |
| Official day-ahead load forecast | ENTSO-E 6.1.B | Benchmark |
| Official wind and solar forecast | ENTSO-E 14.1.D | Renewable share |
| Forecast temperature, humidity, cloud, wind | Open-Meteo | Model inputs |
| Public holidays, including Orthodox Easter | Python `holidays` package | Model inputs |

**Rules**
- The ENTSO-E token is free but must be requested by email. It lives in a local `.env` and a GitHub Actions secret, and never in code, logs or the website.
- There is no backup source for demand: ADMIE's files measure something different and arrive a day late. If this morning's demand is missing or incomplete, use a simpler model that does not need it, and label that forecast as the fallback.
- ENTSO-E's official load forecast is CC BY 4.0. ADMIE allows us to publish actual demand, the wind and solar forecast and its own files as long as the project is not commercial. Credit both sources.
- Open-Meteo's free tier is for non-commercial use and its data needs CC BY 4.0 attribution.
- **[verify]** time resolution. Average 15-minute values to hourly MW.
- Store times in UTC. A "day" is a calendar day in Europe/Athens, so clock-change days have 23 or 25 hours, and both must be tested.
- Never silently fill gaps. Short gaps of up to 2 hours may be interpolated in model inputs and are flagged. Gaps in actual demand are never filled for scoring.
- **[verify]** what area the Greek load figure covers over time. New island interconnections, Crete's in particular, may cause a step change in demand. Check for it and choose the training start date accordingly.

**Weather locations [call]:** Athens, Thessaloniki, Patras, Larissa and Heraklion, combined with fixed population-based weights. Record the weights and their source.

## 5. The fairness rule

This is the most important part of the design.

EU rules require the official load forecast no later than two hours before the day-ahead market closes. With a 12:00 Brussels closing time **[verify for Greece]**, that is 10:00 Brussels, or **11:00 Athens**.

- **Deadline:** our forecast for day D+1 must be saved by 11:00 Athens time on day D.
- **Demand inputs:** use only hours up to 06:00 Athens time on day D. Same-time-yesterday is therefore unavailable for most target hours. Use values from 48 hours and 7 days before, plus this morning's known hours.
- **Weather inputs:** always use the ECMWF run started at 12:00 UTC on day D-1, live and in the backtest. It is public by that evening, and Open-Meteo's Single Runs API has it for every day from 14 March 2024. (Decided 2026-12-24; reasons in `docs/data-notes.md`.)
- **Do not** backtest with observed weather or stitched "historical forecast" data: both contain information from after the deadline. The Previous Runs API's one-day offset also breaks the rule for later hours of the day, because it was issued 24 hours before each hour, not before our deadline.
- **Official forecast snapshot:** save the version visible during the afternoon job, with its fetch time. Never save it before 11:00 Athens on the day before, or the wind and solar forecast before 19:00: a run delayed past midnight would otherwise save an early version. (Added 2026-12-31.) The official forecast can be updated later, so backtests may contain a revised version. The report must state this limit.

An automated test must fail if any model input is timestamped after its permitted cutoff.

## 6. Models

All models produce hourly MW for the target day.

1. **Same as last week:** demand at the same local hour 7 days earlier. This is the minimum to beat.
2. **Ridge regression:** simple and explainable. A version without this morning's demand is the fallback when that data is missing.
3. **LightGBM:** boosted decision trees. Suits tabular data and runs quickly on a free job.
4. **Blend, version 1 of the live model:** the plain average of ridge and LightGBM. Chosen on 2025, where it had the smallest error of our models (approved 2026-12-28; [results](docs/backtest-2025.md)). Its settings are frozen.

**Inputs:** hour, weekday, month, holiday, day before/after holiday, days from Orthodox Easter, demand 48 h and 168 h earlier, recent daily averages, this morning's demand compared with last week, temperature, heating and cooling degrees, humidity, cloud and wind.

**Uncertainty band:** 10th to 90th percentile of the model's own errors at that hour over the previous 90 days. Report how often actual demand falls inside it. The target is about 80%.

**Choosing the live model:** pick on validation data only, then freeze it with a version number. Retrain monthly on newer data with the same settings. Any change of method gets a new version, shown on the site.

## 7. How it runs

```
GitHub Actions (public repo)
  morning    data -> features -> forecast -> save -> deploy site
  afternoon  save the official load forecast snapshot -> deploy site
  evening    (after 19:00 Athens) get wind + solar forecast -> score finished days -> deploy
  monthly    retrain -> check -> new model version
                     |
                     v
        static website on GitHub Pages (reads JSON files)
```

**Scheduling**
- Scheduled GitHub jobs can start late or be skipped, sometimes by hours on new repositories. Schedule the morning job at 07:17, 08:17, 09:17 and 10:17 Athens time. The first success saves the forecast, and later runs see it and exit.
- A forecast saved after 11:00 Athens but before the target day starts is marked **late**. It is shown, but left out of headline scores.
- A day whose official forecast was saved before 11:00 Athens is scored without the official forecast and left out of the averages, because an early version is often revised. This applies to 1 January 2027. (Decided on 2026-12-31, before any score was known.)
- A forecast that does not exist when the target day starts is **missed**, permanently.
- A free Cloudflare Worker (`timer/worker.mjs`) also starts each job at a later minute, in case GitHub's schedule is late or skipped. Whichever run comes first saves the record. (Added 2026-12-28, before launch, because a missed day cannot be recovered.)
- GitHub disables scheduled workflows after 60 days without repository activity. Daily data commits should prevent this, but alert on failure anyway.
- Deploy within the same workflow that commits the data, because commits made with the default workflow token do not start other workflows.

**Forecast records are append-only.** Each contains the target day, creation time, model version, input cutoff, weather run used, hourly values and band. Existing records must not be edited, and a test enforces this. Git history gives a public timestamp. It is good evidence, not absolute proof.

**Scoring:** score a day two days after it ends, to allow for early corrections, and save the actual values used.

## 8. Project layout [call]

```
reuma/
  src/reuma/
    sources/      ENTSO-E and Open-Meteo clients
    features/     pure functions that enforce the cutoff
    models/       baseline, ridge, LightGBM
    evaluate/     metrics, backtest, scoring
    cli.py        forecast | snapshot | score | train | backtest
  tests/          pytest with recorded responses, no live calls
  data/public/    forecasts, scores, site JSON
  site/           Vite + TypeScript + Chart.js
  report/         report source and generated figures
  .github/workflows/
```

Python 3.12, pandas, scikit-learn, LightGBM, pytest and ruff. Pin dependencies. Do not commit large raw datasets.

## 9. Evaluation and report

**Backtest**
- Rolling: train only on the past, forecast the next day, move forward.
- Because suitable archived weather starts in March 2024, weather-based models have about 2 years 9 months of history. Start training with March to December 2024. Choose features, settings and the model on **all of 2025**, month by month: train on everything before a month, forecast that month, move on. Every season then counts. **All of 2026 is the final test, looked at once,** and only after the year has ended and its last days are scoreable.
- As the test moves through 2026, monthly retraining may use earlier test months. Settings stay fixed.

**Measures:** MAE, RMSE, MAPE and bias, plus error in the size and hour of the daily peak. Break down by hour, season, weekday, holiday and very hot or cold days.

**Comparison:** score all three on exactly the same hours. Use a Diebold-Mariano test, allowing for correlated errors, before saying one is better.

**Extra experiment:** remove weather, holiday and recent-demand inputs one group at a time to show what each contributes.

**Report sections:** abstract, introduction, Greek power system, related work, data, fairness rule, models, backtest results, live results, limitations, conclusion, references. Figures and tables are generated by code. Compare with published studies only where the forecast horizon matches.

## 10. Quality bar

- Tests cover cutoff enforcement, clock changes, holidays, gaps, metrics, repeated runs, and late and missed days.
- If a source fails, the job fails loudly. It does not invent data or publish a partial day.
- README covers purpose, live link, screenshot, latest scores, local setup and how to reproduce the report.

## 11. Milestones

1. **Data check:** download Greek history, plot it, and answer every **[verify]** item. Stop and review.
2. **Backtest:** fairness rule, baseline, ridge, LightGBM and official comparison.
3. **Daily job:** begin saving live forecasts as early as possible, even before the site is finished, since track record takes time.
4. **Website:** forecast, scoreboard, past days and Method page.
5. **Report:** backtest first, live results added after at least 30 scored days.

**v1 is done when** the site has updated itself for 30 days, the scoreboard is reproducible from the repository, and the report is published.

## 12. Approaches considered

| Approach | Trade-off | Decision |
|---|---|---|
| **A. Daily job + static site** | Fast and free, builds a public record, updates only a few times a day | **Chosen** |
| B. Live Python server | More interactive, but sleeps on free hosting and adds little to a daily forecast | Not chosen |
| C. Notebook and report only | Quickest, but no app to show | Not chosen |
