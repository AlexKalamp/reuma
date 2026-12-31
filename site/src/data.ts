// The files written by `python -m reuma.cli site`, checked before anything is shown.

export type DayStatus = "scored" | "forecast" | "missed";
export type Verdict = "too early" | "close" | "ours" | "official";
export interface Score { MAE: number; MAPE: number; bias: number }
export interface Totals { days: number; ours?: Score; official?: Score; last_week?: Score }

export interface Index {
  updated: string;
  first: string | null;
  latest: string | null;
  days: Record<string, DayStatus>;
  counts?: { scored: number; missed: number; late: number; fallback: number; no_official: number };
  scoreboard?: { last_30_days: Totals; all: Totals; verdict: Verdict };
}

export interface Day {
  target: string;
  created: string;
  status: "on time" | "late";
  model: string;
  time: string[];
  mw: number[];
  low: number[];
  high: number[];
  against_week: number | null;
  official: number[] | null;
  official_early: boolean; // saved before its deadline, so shown but not compared
  share: number[] | null;
  green: { first: number; end: number; share: number; day_share: number } | null;
  actual: number[] | null;
  scores: { ours: Score; official: Score | null; last_week: Score } | null;
  week_earlier: {
    target: Side;
    earlier: Side;
    weather_effect: "up" | "down" | "little";
    change: number;
  } | null;
}

/** One of the two days in the comparison with a week earlier. */
export interface Side {
  date: string;
  temperature: { mean: number; min: number; max: number };
  holiday: { en: string; el: string } | null;
  mw: number;
}

export class BadData extends Error {}

const isNumbers = (values: unknown, length: number): boolean =>
  Array.isArray(values) && values.length === length && values.every((v) => Number.isFinite(v));

export function checkIndex(raw: any): Index {
  if (typeof raw?.updated !== "string" || typeof raw.days !== "object" || !raw.days) {
    throw new BadData("index.json");
  }
  if (raw.latest !== null && !(raw.latest in raw.days && raw.counts && raw.scoreboard)) {
    throw new BadData("index.json");
  }
  return raw;
}

/** A broken file is an error, never a chart with wrong numbers. */
export function checkDay(raw: any, expected: string): Day {
  const hours = raw?.time?.length;
  const complete =
    raw?.target === expected &&
    [23, 24, 25].includes(hours) &&
    [raw.mw, raw.low, raw.high].every((v) => isNumbers(v, hours)) &&
    [raw.official, raw.share, raw.actual].every((v) => v === null || isNumbers(v, hours));
  if (!complete) throw new BadData(`${expected}.json`);
  return raw;
}

async function load(path: string): Promise<unknown> {
  // no-cache: ask the server whether the file changed, so a new forecast shows at once
  const reply = await fetch(`${import.meta.env.BASE_URL}data/${path}`, { cache: "no-cache" });
  if (!reply.ok) throw new BadData(`${path}: ${reply.status}`);
  return reply.json();
}

export const loadIndex = async (): Promise<Index> => checkIndex(await load("index.json"));
export const loadDay = async (day: string): Promise<Day> =>
  checkDay(await load(`days/${day}.json`), day);
