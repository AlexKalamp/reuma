# Data notes

Answers to the **[verify]** items in [SPEC.md](../SPEC.md), with sources. Checked on 24 to 31 December 2026.

**Status:** done.

The ECMWF upgrade date, the May 2025 Crete date and the Labour Day decision were confirmed from search extracts of the linked pages, not by opening them.

## Decisions

- **2026** gets automated checks only (gaps, duplicates, resolution) until the final test. No charts of values, no accuracy numbers. 2026 forecast files were not used in any calculation below.
- **Weather run:** always the 12 UTC run from the day before the forecast is made. This replaces an earlier choice of 18 UTC, whose archive starts five months later. The cost is about 0.06 °C in tomorrow's temperature.

## Summary

| Item in SPEC.md | Answer | Status |
|---|---|---|
| Market closing time in Greece | 13:00 Athens, so the 11:00 Athens deadline is right | Confirmed |
| Re-use terms, official load forecast | On ENTSO-E's free re-use list (CC BY 4.0) | Confirmed |
| Re-use terms, actual load, and wind and solar forecast | Not on ENTSO-E's list; ADMIE gave permission in reply to our request | By email, 28 December 2026 |
| ADMIE as backup for demand | Not usable: different definition, and published a day late | Confirmed |
| ADMIE as source for the official forecast | Not the same forecast: differs from ENTSO-E's by 147 MW on average | Confirmed |
| Weather archive | 12 UTC runs complete from 14 March 2024; 18 UTC only from 6 August 2024 | Confirmed |
| Time resolution | Demand and its forecast: hourly, then 15 minutes from 13 November 2025. Wind and solar: from 9 October 2025 | Confirmed |
| Area covered, Crete | No large step. A shift of up to about 130 MW in 2025 is possible | Checked; not fully explained |
| This morning's demand by 11:00 | Yes on three mornings, 29 to 31 December: demand to 06:00 was public by 08:00 | Confirmed; the job checks it daily |
| Official forecasts before their deadline | Published early and then revised, so they are saved only after 11:00 and 19:00 | Confirmed |

## Market closing time and deadline

- HEnEx Decision 101 (11 June 2024) puts the day-ahead closing time at 12:00 CET, 13:00 EET. [HEnEx timetable](https://www.enexgroup.gr/documents/20126/144557/20240611_Decision_10_TRS_ENG.pdf)
- Regulation (EU) 543/2013, article 6(2)(b), requires the load forecast no later than two hours before that, and updates "when significant changes occur". So the deadline is 11:00 Athens. [EUR-Lex](https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:32013R0543)
- Article 6(2)(a) requires actual load within one hour of each period. If Greece complies, demand up to 06:00 is public by about 07:00. On 28 December 2026 at 17:51, demand was public up to 17:15. On 29 and 30 December at 08:00, it was public up to 07:30 (`scripts/check_morning_hours.py`). On 31 December the 07:48 job had everything up to 06:00.
- **Early versions of the official forecasts change.** A delayed run saved the load forecast for 1 January 2027 at 01:28 on 31 December. By 13:30 it had changed by up to 265 MW, and by 90 MW on average. The wind forecast saved at 01:29 had changed by up to 470 MW.
- ENTSO-E's definitions set 18:00 Brussels (19:00 Athens) as the deadline for the wind and solar forecast, so the evening job must run after 19:00 Athens. [Detailed data descriptions](https://eepublicdownloads.entsoe.eu/clean-documents/mc-documents/transparency-platform/MOP/DetailedDescriptionDocument.pdf)

## Re-use terms

- **ENTSO-E's current list, 18 October 2023, read directly** (downloaded from the [legal page](https://transparencyplatform.zendesk.com/hc/en-us/articles/40921911218961-Legal-Terms-and-Conditions)). Items on it are CC BY 4.0: credit the source and say if the data was changed.
  - **On the list:** day-ahead forecast of total load (6.1.b, item 1).
  - **Not on the list:** actual total load (6.1.a) and the wind and solar forecast (14.1.d).
- **What that means:** data off the list is not automatically forbidden, but it is not cleared. The [2018 terms](https://eepublicdownloads.entsoe.eu/clean-documents/mc-documents/transparency-platform/ENTSOE_Transparency_Terms_Conditions.pdf) say to seek the owner's agreement where re-use could harm their rights. The current terms have not been read. For Greek data the owner to ask is ADMIE, the grid operator.
- **ADMIE:** no re-use licence found on its site, so permission was requested. See below.
- **Open-Meteo:** CC BY 4.0, free for non-commercial use.

**ADMIE's permission:** given by email, received by 28 December 2026. It covers actual load, the wind and solar forecast, and ADMIE's forecast files. The only condition is that the app is not commercial. The reply is kept privately, not in this repository.

## Weather archive

Open-Meteo Single Runs API, model `ecmwf_ifs` (9 km). [Documentation](https://open-meteo.com/en/docs/single-runs-api)

Every day from 14 March 2024 to 23 December 2026 (1,015 days), checked for all four variables with `scripts/check_weather_runs.py`. One city was checked every day; all five were checked on three sample runs.

| Run | Days available | First | Problems after that |
|---|---|---|---|
| 00 UTC | 1,015 | 14 March 2024 | None |
| 12 UTC | 1,015 | 14 March 2024 | None |
| 18 UTC | 869 | 6 August 2024 | 10 June 2026 is incomplete |

**When runs become public:** the 12 UTC run on 24 December 2026 was available 6 h 33 min after its start. Open-Meteo says 4-6 hours is typical. One observation is not enough.

**Cost of an older run:** mean absolute difference from the 00 UTC run of the target day, for the weighted national average. 49 days, September 2024 to December 2025. That reference is itself a forecast, so only the differences between rows matter.

| Run used | Temperature, °C | Humidity, points | Cloud, points | Wind, km/h |
|---|---|---|---|---|
| 12 UTC, evening before | 0.42 | 3.0 | 10.6 | 0.95 |
| 18 UTC, evening before | 0.36 | 2.7 | 10.7 | 0.89 |
| 00 UTC, same morning | 0.34 | 2.6 | 9.8 | 0.85 |

Reproduce with `scripts/compare_weather_runs.py`. Last run in full on 28 December 2026.

**Limits the report must state**
- Open-Meteo calls the early runs "IFS Cycle 49R1 hindcasts". That model version only became operational on [12 November 2024](https://confluence.ecmwf.int/plugins/viewsource/viewpagesrc.action?pageId=536226604). Earlier runs were therefore made later with a newer model, and may be slightly better than what was available then. This affects training data only.
- The model changed again on 12 May 2026 (Cycle 50R1), inside the test year.

**Quota:** each request for five cities counts as five. Limits are 600 a minute, 5,000 an hour, 10,000 a day, so the backtest must cache its downloads.

## ADMIE files

[File service](https://www.admie.gr/getFiletypeInfoEN). It drops connections under parallel requests: use one at a time.

**`RealTimeSCADASystemLoad`, hourly load**
- Published around 06:05 the *next* day, so it cannot supply this morning's hours.
- Uses Athens hours. Clock-change days have 23 or 25 values, but unused columns hold `0` or even `1`, not blanks.
- Not total demand. On 137 sample days it is close to ADMIE's own forecast at night (76-130 MW lower, depending on the year) but about 3,000 MW lower at midday. The likely reason is demand met by small solar on local networks, which the transmission grid does not see. That is an inference, not something ADMIE states.
- **Do not mix it with ENTSO-E data or score forecasts against it.**

**`ISP1DayAheadLoadForecast`, day-ahead load forecast**
- Version `_01` appears around 09:20 Athens the day before; `_02` around 13:20. In the 280 days listed (1 January to 7 October 2023), `_01` met the 11:00 deadline on 277. Samples from 2024, 2025 and 2026 show the same times. File timestamps on the server agree.
- It is not the forecast ENTSO-E publishes. Over 4,966 hours `_01` differs from it by 147 MW on average, and shifting it by an hour either way makes the match much worse. It cannot prove when ENTSO-E's version was made, so the "may have been revised" limit in SPEC.md section 5 stays.
- It is less accurate than ENTSO-E's version on the same sample hours: MAE 203 against 190 MW (2023), 165 against 132 (2024), 179 against 142 (2025).
- Uses **Brussels** days, 01:00 to 01:00 Athens. Two independent signs: on 31 March 2024 the placeholder values sit at 02:00-03:00, the hour skipped in Brussels time, and forecast solar output peaks at 12:25, which is solar noon in Brussels time.
- Clock-change days still have 48 or 96 values: one hour is filler in spring and one is missing in autumn. Those hours cannot be scored from this file.
- 30-minute steps in the 2023, 2024 and March 2025 samples; 15-minute steps in the October 2025 samples.

## ENTSO-E data

Greece is `10YGR-HTSO-----Y`. January 2023 to September 2026, downloaded with `scripts/fetch_entsoe.py` and checked with `scripts/check_entsoe.py`. October-December 2026 is not downloaded yet.

- **Duplicates:** none. **Zero values:** none.
- **Missing:** both forecasts for the whole of 27 October 2024 (the autumn clock change); actual demand for one hour that day and one hour on 29 March 2026 (the spring clock change).
- **Format:** values equal to the one before are left out of the reply, so they must be filled back in. A hidden gap would look like a long flat stretch; the longest in demand is 3 hours.
- **Suspicious hours:** on 11 March 2024 demand drops from 5,798 to 4,135 MW for one hour and returns; on 26 May 2025 it falls about 1,000 MW for two hours from 16:00. These look like recording faults, but we have no proof. They are kept as published.
- **Next day's forecasts:** at 17:53 Athens on 28 December 2026, both the demand forecast and the wind and solar forecast for the next day were available.

## Numbers to beat

The final test year, 2026, is not included. Both forecasts are scored on the same 26,105 hours, January 2023 to December 2025. `scripts/score_benchmarks.py`

| | MAE, MW | RMSE, MW | MAPE | Bias, MW |
|---|---|---|---|---|
| Official forecast | 165 | 240 | 2.90% | +14 |
| Same as last week | 438 | 608 | 7.59% | -2 |

| Official forecast by year | MAE, MW | MAPE |
|---|---|---|
| 2023 | 218 | 3.84% |
| 2024 | 133 | 2.33% |
| 2025 | 146 | 2.55% |

- The official forecast improved sharply after 2023, so 2024-2025 is the fairer target.
- It is weakest from 10:00 to 16:59 (MAE 222-293 MW, against 90-95 MW from 01:00 to 06:59). Solar on rooftops and local networks is a likely reason, not a proven one.
- October to December 2025, the planned validation period: official 150 MW, last week 276 MW. That is the easiest season for "same as last week", so it is not typical of the year.
- These are ENTSO-E's stored values, which may have been revised after our deadline.

## Crete

- Connected to the Peloponnese by a smaller AC link, then to Attica by a 1,000 MW DC link that began operating in [May 2025](https://www.offshore-energy.biz/2025/05/12/trial-ops-underway-greeces-e1b-subsea-electricity-interconnection-weeks-away-from-start-up). Local fossil-fuel plants stopped supplying the island on [17 December 2025](https://www.capital.gr/epixeiriseis/3964184/admie-ulopoiithike-i-pliris-ilektrodotisi-tis-kritis-me-kathari-energeia/).
- ADMIE's load file counts only the flow to Crete, not Crete's whole demand. In sample days that flow averaged about 80 MW, against a Crete demand of about 350 MW.
- In 21 days from October to December 2025 there was no obvious change in the gap between ADMIE's load and forecast. That does not rule out a step in both.
- **ENTSO-E's demand figure:** the night-time gap between it and ADMIE's load file was 109-201 MW by quarter in 2024 and 230-278 MW in 2025. The largest rise from the same quarter a year before is about 130 MW, roughly 2% of demand. It was already higher in January-March 2025, before the Attica link, so the link is not a clear cause.
- The official forecast's bias shows no lasting jump in 2025. There is no reason to move the training start date. Including recent demand as a model input lets the model follow slow changes.

## Holidays

`holidays` 0.111 for Greece matches the [Bank of China Greece](https://www.boc.cn/gr/en/bocinfo/bi1/202411/t20241129_25209534.html) lists for 2024 and 2025 except one date, where the package is right: Labour Day 2024 was moved to 7 May by [ministerial decision](https://www.lawspot.gr/nomika-nea/metatithetai-tin-triti-7-maioy-i-argia-tis-protomagias/). All listed 2026 dates match too; that list leaves out the two holidays that fall on a Saturday.

- **2027:** the package gives 4 May as the moved Labour Day. No official decision was found yet, so check in spring 2027.
- Holy Spirit Monday is mainly a public-sector and bank holiday, so its effect on demand may be weaker.

## City weights

2021 census, final resident population, from [ELSTAT's booklet](https://elstat-outsourcers.statistics.gr/Booklet_%CE%91%CF%80%CE%BF%CF%84%CE%B5%CE%BB%CE%B5%CF%83%CE%BC%CE%B1%CF%84%CE%B1%CE%A0%CE%BB%CE%B7%CE%B8%CF%85%CF%83%CE%BC%CE%BF%CF%852023_II%20EN_FINAL2_WEB.pdf). The regions add up to the national total of 10,482,487.

| City | Regions represented | Weight |
|---|---|---|
| Athens | Attica, Central Greece | 0.434 |
| Thessaloniki | Central, Eastern and Western Macedonia, Thrace | 0.262 |
| Patras | Western Greece, Peloponnese, Epirus, Ionian Islands | 0.172 |
| Larissa | Thessaly | 0.069 |
| Heraklion | Crete | 0.063 |

Which city represents which region is our choice. The North and South Aegean are left out because most of their islands were not connected to the mainland grid; some Cyclades were, so this is an approximation. Heraklion's weight may change once Crete's place in the demand figure is known.
