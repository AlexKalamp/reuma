import "./style.css";
import { drawChart, lowest, type Line, type Spec } from "./chart";
import { loadDay, loadIndex, type Day, type Index, type Totals } from "./data";
import {
  addDays, dayState, greenRuns, defaultPast, freshness, hourEnd, hourLabel, pastRange, peak,
} from "./state";
import { TEXT, type Lang } from "./text";
import { choices } from "./ui";

const lang = document.documentElement.lang as Lang;
const text = TEXT[lang];
const $ = <T extends HTMLElement = HTMLElement>(id: string) => document.getElementById(id) as T;

function add(parent: HTMLElement, tag: string, content = "", name = ""): HTMLElement {
  const element = document.createElement(tag);
  element.textContent = content;
  if (name) element.className = name;
  parent.append(element);
  return element;
}

function daySpec(day: Day, lines: Line[], height: number): Spec {
  const labels = day.time.map(hourLabel);
  const low = day.mw.indexOf(Math.min(...day.mw));
  const high = peak(day.mw);
  return {
    labels, lines, height,
    band: { low: day.low, high: day.high },
    label: text.chartLabel(
      text.number(day.mw[low]!), labels[low]!, text.number(day.mw[high]!), labels[high]!,
    ),
    number: text.number,
    title: (i) => text.range(labels[i]!, hourEnd(day.time[i]!)),
    notes: (i) => [
      text.likely(text.number(day.low[i]!), text.number(day.high[i]!)),
      ...(day.share ? [text.share(text.percent(day.share[i]!))] : []),
    ],
  };
}

function legend(list: HTMLElement, lines: Line[], strip: boolean): void {
  list.replaceChildren();
  for (const line of lines) {
    const item = add(list, "li");
    add(item, "span", "", `key ${line.key}`);
    item.append(line.label + (line.key === "ours" ? text.andRange : ""));
  }
  if (strip) {
    const item = add(list, "li");
    const key = add(item, "span", "", "cells");
    for (const share of [0, 33, 66, 100]) {
      add(key, "span").style.setProperty("--sun", `${share}%`);
    }
    item.append(text.strip);
  }
}

function numbers(table: HTMLElement, day: Day, lines: Line[]): void {
  table.replaceChildren();
  const head = add(add(table, "thead"), "tr");
  const columns = [text.hour, ...lines.map((l) => `${l.label}, MW`)];
  if (day.share) columns.push(text.strip.split(",")[0]!);
  for (const name of columns) add(head, "th", name).setAttribute("scope", "col");
  const body = add(table, "tbody");
  day.time.forEach((time, i) => {
    const row = add(body, "tr");
    add(row, "th", hourLabel(time)).setAttribute("scope", "row");
    for (const line of lines) add(row, "td", text.number(line.values[i]!));
    if (day.share) add(row, "td", text.percent(day.share[i]!));
  });
}

function forecastLines(day: Day): Line[] {
  const lines: Line[] = [{ key: "ours", label: text.series.ours, values: day.mw }];
  if (day.official) lines.push({ key: "official", label: text.series.official, values: day.official });
  return lines;
}

/** Which hours to run something in. Hours that have begun are not offered. */
function bestTime(day: Day, now: Date): void {
  const share = day.share!;
  const next = day.time.findIndex((time) => new Date(time) >= now);
  const from = next < 0 ? share.length : next;
  const top = Math.max(100, ...share);
  const bars = $("best-bars");
  $("best").hidden = false;
  choices($("best"), (name) => {
    const length = Number(name);
    const runs = greenRuns(share, length, from);
    bars.replaceChildren();
    bars.style.setProperty("--full", `${(100 / top) * 100}%`);
    share.forEach((value, i) => {
      const bar = add(bars, "span");
      bar.style.height = `${(value / top) * 100}%`;
      if (i < from) bar.className = "past";
      else if (runs && i >= runs.best.first && i < runs.best.end) bar.className = "on";
    });
    const span = (run: { first: number; end: number }) =>
      [hourLabel(day.time[run.first]!), hourEnd(day.time[run.end - 1]!)] as const;
    $("best-text").textContent = runs
      ? text.best(length, ...span(runs.best), text.percent(runs.best.share))
      : text.noWindow;
    $("best-worst").textContent = runs && runs.worst.first !== runs.best.first
      ? text.worst(...span(runs.worst), text.percent(runs.worst.share))
      : "";
  });
}

function whyThisDay(day: Day, when: "tomorrow" | "today"): void {
  const compare = day.week_earlier;
  $("why").hidden = !compare;
  if (!compare) return;
  const { target, earlier } = compare;
  $("why-title").textContent = text.why.title[when];
  const gap = target.temperature.mean - earlier.temperature.mean;
  const weather =
    (Math.abs(gap) < 0.5
      ? text.why.sameTemperature
      : text.why.warmer(text.degrees(Math.abs(gap)), gap < 0)) + text.why.effect[compare.weather_effect];
  const holiday = target.holiday ? (earlier.holiday ? "both" : "now") : earlier.holiday && "then";
  const story = $("why-text");
  story.replaceChildren();
  add(story, "p", weather);
  if (holiday) add(story, "p", text.why.holiday[holiday]);
  add(story, "p", text.why.change(compare.change));

  const table = $("why-table");
  table.replaceChildren();
  const head = add(add(table, "thead"), "tr");
  add(head, "td");
  for (const side of [target, earlier]) add(head, "th", text.date(side.date)).setAttribute("scope", "col");
  const body = add(table, "tbody");
  const cells = (side: typeof target) => [
    text.degrees(side.temperature.mean),
    text.why.range(text.degrees(side.temperature.min), text.degrees(side.temperature.max)),
    side.holiday?.[lang] ?? text.why.normal,
    `${text.number(side.mw)} MW`,
  ];
  const [now, then] = [cells(target), cells(earlier)];
  text.why.rows.forEach((name, i) => {
    const row = add(body, "tr");
    add(row, "th", name).setAttribute("scope", "row");
    add(row, "td", now[i]);
    add(row, "td", then[i]);
  });
}

function showForecast(day: Day, state: "tomorrow" | "today" | "overdue" | "old", now: Date): void {
  const labels = day.time.map(hourLabel);
  const top = peak(day.mw);
  $("headline").textContent =
    state === "old"
      ? text.oldTitle(text.date(day.target))
      : text.headline(state === "tomorrow" ? "tomorrow" : "today", text.number(day.mw[top]!), labels[top]!);
  const compare = $("compare");
  compare.textContent =
    state === "old" || day.against_week === null ? "" : text.againstWeek(day.against_week);
  compare.hidden = !compare.textContent;

  const about = $("about");
  about.replaceChildren();
  add(about, "p", text.intro(text.date(day.target)));
  if (day.official) {
    const o = peak(day.official);
    add(about, "p", text.official(text.number(day.official[o]!), labels[o]!));
    if (day.official_early) add(about, "p", text.officialEarly);
  } else add(about, "p", text.noOfficial);
  add(about, "p", text.saved(text.moment(day.created), day.status === "on time"));
  if (day.model === "fallback") add(about, "p", text.fallback);

  const lines = forecastLines(day);
  const spec = daySpec(day, lines, 340);
  spec.peak = top;
  if (day.share && day.green) {
    spec.strip = {
      share: day.share, first: day.green.first, end: day.green.end, label: text.greenest,
    };
  }
  legend($("legend"), lines, day.share !== null);
  drawChart($("chart"), spec);
  $("scale").textContent = text.scale(text.number(lowest(spec)));
  numbers($("numbers"), day, lines);
  $("forecast").hidden = $("details").hidden = false;

  if (state !== "old") whyThisDay(day, state === "tomorrow" ? "tomorrow" : "today");
  if (day.share && state !== "old") bestTime(day, now);
  if (day.green) {
    const { first, end, share, day_share } = day.green;
    $("green-title").textContent = text.greenTitle(labels[first]!, hourEnd(day.time[end - 1]!));
    $("green-body").textContent = text.greenBody(text.percent(day_share), text.percent(share), share > 100);
  } else $("green-body").textContent = text.greenLater;
}

function board(index: Index): void {
  const box = $("board");
  const scores = index.scoreboard;
  if (!scores || scores.all.days === 0) {
    add(box, "p", text.board.none);
  } else {
    const verdict = add(box, "p");
    if (scores.verdict === "too early") verdict.textContent = text.board.early(scores.all.days);
    else {
      const [short, long] = text.board.verdict[scores.verdict];
      add(verdict, "strong", `${short} `);
      verdict.append(long);
    }
    if (scores.last_30_days.days > 0 && scores.all.days > scores.last_30_days.days) {
      totals(box, text.board.recent, scores.last_30_days);
    }
    totals(box, text.board.all, scores.all);
  }
  if (index.counts) add(box, "p", text.board.counts(index.counts), "soft small");
}

function totals(box: HTMLElement, title: string, result: Totals): void {
  const table = add(box, "table", "", "board");
  const head = add(add(table, "thead"), "tr");
  const [, error, percent] = text.board.head;
  add(head, "th", title);
  add(head, "td", "", "bars");
  add(head, "th", error, "num");
  add(head, "th", percent, "num");
  for (const cell of head.querySelectorAll("th")) cell.scope = "col";
  const body = add(table, "tbody");
  const names = ["ours", "official", "last_week"] as const;
  const longest = Math.max(...names.map((name) => result[name]!.MAE));
  for (const name of names) {
    const row = add(body, "tr");
    add(row, "th", text.board.rows[name]).setAttribute("scope", "row");
    const bar = add(add(row, "td", "", "bars"), "div", "", `bar ${name}`);
    bar.style.width = `${(result[name]!.MAE / longest) * 100}%`;
    add(row, "td", text.number(result[name]!.MAE), "num big");
    add(row, "td", text.percent(result[name]!.MAPE, 1), "num");
  }
}

function pastDays(index: Index, now: Date): void {
  const range = pastRange(index, now);
  const box = $("past");
  if (!range) {
    add(box, "p", text.past.none);
    return;
  }
  const input = $<HTMLInputElement>("day");
  const [before, after] = [$<HTMLButtonElement>("before"), $<HTMLButtonElement>("after")];
  input.min = range.min;
  input.max = range.max;
  $("picker").hidden = false;
  let turn = 0;

  const show = async (day: string) => {
    if (!day || day < range.min || day > range.max) return;
    const mine = ++turn; // a slow answer for an earlier choice must not replace a newer one
    input.value = day;
    before.disabled = day === range.min;
    after.disabled = day === range.max;
    const state = dayState(index, day);
    let loaded: Day | null = null;
    if (state === "scored" || state === "forecast") {
      try {
        loaded = await loadDay(day);
      } catch {
        if (mine === turn) box.replaceChildren(Object.assign(document.createElement("p"), { textContent: text.error }));
        return;
      }
    }
    if (mine !== turn) return;
    box.replaceChildren();
    add(box, "h3", text.date(day));
    if (loaded) pastDay(box, loaded);
    else if (state === "missed") {
      const note = add(box, "div", "", "missed");
      add(add(note, "p"), "strong", text.past.missed[0]);
      add(note, "p", text.past.missed[1]);
    } else add(box, "p", text.past.unknown);
  };
  input.onchange = () => void show(input.value);
  before.onclick = () => void show(addDays(input.value, -1));
  after.onclick = () => void show(addDays(input.value, 1));
  void show(defaultPast(index, range));
}

function pastDay(box: HTMLElement, day: Day): void {
  const lines = forecastLines(day);
  if (day.actual) lines.push({ key: "actual", label: text.series.actual, values: day.actual });
  legend(add(box, "ul", "", "legend"), lines, false);
  drawChart(add(box, "div", "", "plot"), daySpec(day, lines, 280));
  const mae = (score: { MAE: number }) => text.number(score.MAE);
  add(
    box, "p",
    day.scores
      ? text.past.errors(mae(day.scores.ours), day.scores.official && mae(day.scores.official), mae(day.scores.last_week), day.official_early)
      : text.past.waiting,
  );
  if (day.official_early) add(box, "p", text.officialEarly);
  if (day.status === "late") add(box, "p", text.past.late);
  if (day.model === "fallback") add(box, "p", text.fallback);
}

export async function start(now = new Date()): Promise<void> {
  try {
    const index = await loadIndex();
    const state = freshness(index.latest, now);
    const notice = $("notice");
    notice.textContent = text.notice[state];
    notice.hidden = !notice.textContent;
    if (index.latest && state !== "none") {
      const day = await loadDay(index.latest);
      await document.fonts?.load("13px 'Commissioner Variable'");
      showForecast(day, state, now);
    } else $("green").hidden = true;
    board(index);
    pastDays(index, now);
  } catch (problem) {
    console.error(problem);
    const notice = $("notice");
    notice.textContent = text.error;
    notice.hidden = false;
    for (const id of ["forecast", "details", "why", "green", "scores", "look-back"]) $(id).hidden = true;
  } finally {
    $("content").classList.remove("loading");
  }
}

if (!import.meta.env.TEST) void start();
