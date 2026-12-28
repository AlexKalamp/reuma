# Backtest on 2025

**These are not final results.** 2025 was used to choose the settings and the model, which makes these scores look slightly too good. The final test is 2026, looked at once, and it has not been opened.

Each month was forecast by models trained only on earlier days, starting from 23 March 2024. Inputs respect the cutoff in [SPEC.md](../SPEC.md) section 5. All rows use the same 8,759 hours. Reproduce with `scripts/compare_models.py` and `scripts/backtest_2025.py`.

## Overall

| | MAE, MW | RMSE, MW | MAPE | Bias, MW |
|---|---|---|---|---|
| **Official forecast** | **146** | 197 | 2.55% | +30 |
| Blend: average of ridge and LightGBM | 158 | 220 | 2.70% | +3 |
| Ridge regression | 165 | 226 | 2.81% | -4 |
| Fallback: ridge without this morning's demand | 176 | 237 | 3.02% | -15 |
| LightGBM | 191 | 264 | 3.28% | +10 |
| Same as last week | 437 | 596 | 7.47% | +2 |

The official forecast won 2025. The blend's average error is 12 MW larger. A Diebold-Mariano test on daily errors (7 lags) gives p = 0.13, so that gap could be chance. Ridge alone is worse than the official forecast by more than chance explains (p = 0.01).

## When we win and lose

![Average error by month](figures/backtest_by_month.png)

![Average error by hour](figures/backtest_by_hour.png)

- **We lose badly in January and February** (188 and 217 MW, against 121 and 132). The training data started on 23 March 2024, so the models had never seen those months. LightGBM suffers most.
- **We win in May, June, September, October and November.** From May to December the blend is 5 MW better on average, which is well within chance (p = 0.54). That period was picked after seeing the results, so it is a description, not evidence.
- **We lose in July and August, and in the afternoon and evening** (15:00-20:00).
- **Coldest 10% of days:** 243 against 134 MW. **Hottest 10%:** 207 against 176. **Holidays:** 214 against 187.
- **Daily peak:** its size is off by 191 MW on average, against 177. The hour is right on 53% of days, against 48%.

## What each input contributes

| Blend without | MAE, MW | Change |
|---|---|---|
| (nothing removed) | 158 | |
| Weather | 213 | +55 |
| Holidays and days off | 189 | +31 |
| This morning's demand | 164 | +6 |

## Uncertainty band

The band adds the 10th to 90th percentile of the blend's own errors at that hour over the previous 90 days. Actual demand fell inside it 78.1% of the time (target: about 80%), with an average width of 487 MW. It is too narrow when conditions change: 62-68% in January, February, July and December.

## Settings tried

- Ridge: seven penalty strengths from 0.01 to 100. The best was 1, inside the range.
- LightGBM: 12 combinations of tree size, minimum rows and error measure. They ranged only from 191 to 202 MW, so tuning matters little here.
- Blend: equal weights, as a plain choice. A 70/30 mix scored 155 MW, but that weight would have been picked using the answers, so it is not used.

## Limits

- Weather runs before 12 November 2024 were recreated later with a newer weather model.
- Demand and the official forecast are the values stored now, and may have been revised since.
- Demand contains a few suspicious hours, kept as published. See [data notes](data-notes.md).
