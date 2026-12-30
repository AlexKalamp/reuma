// What the page should say, decided from the data and the visitor's clock. Always Athens time.

import type { DayStatus, Index } from "./data";

const ATHENS = "Europe/Athens";
const DEADLINE_HOUR = 11;

export function athens(now: Date): { day: string; hour: number } {
  const parts = Object.fromEntries(
    new Intl.DateTimeFormat("en-GB", {
      timeZone: ATHENS, year: "numeric", month: "2-digit", day: "2-digit",
      hour: "2-digit", hourCycle: "h23",
    }).formatToParts(now).map((p) => [p.type, p.value]),
  );
  return { day: `${parts.year}-${parts.month}-${parts.day}`, hour: Number(parts.hour) };
}

export function addDays(day: string, count: number): string {
  const date = new Date(`${day}T12:00:00Z`);
  date.setUTCDate(date.getUTCDate() + count);
  return date.toISOString().slice(0, 10);
}

/**
 * none: nothing saved yet. tomorrow: the normal case. today: tomorrow's is not made yet.
 * overdue: tomorrow's should be here by now. old: the newest forecast is for a day that is over.
 */
export type Freshness = "none" | "tomorrow" | "today" | "overdue" | "old";

export function freshness(latest: string | null, now: Date): Freshness {
  if (latest === null) return "none";
  const { day, hour } = athens(now);
  if (latest > day) return "tomorrow";
  if (latest < day) return "old";
  return hour < DEADLINE_HOUR ? "today" : "overdue";
}

/** A day without a forecast is only called missed if the site was updated since it began. */
export function dayState(index: Index, day: string): DayStatus | "unknown" {
  return index.days[day] ?? "unknown";
}

export function hourLabel(time: string): string {
  return new Intl.DateTimeFormat("en-GB", {
    timeZone: ATHENS, hour: "2-digit", minute: "2-digit", hourCycle: "h23",
  }).format(new Date(time));
}

/** The end of the hour that starts at `time`. */
export const hourEnd = (time: string): string =>
  hourLabel(new Date(new Date(time).getTime() + 3_600_000).toISOString());

export function peak(values: number[]): number {
  return values.indexOf(Math.max(...values));
}

/** The days offered under "past days": those that have begun and that the site knows about. */
export function pastRange(index: Index, now: Date): { min: string; max: string } | null {
  if (!index.first) return null;
  const today = athens(now).day;
  const max = index.updated < today ? index.updated : today;
  return index.first <= max ? { min: index.first, max } : null;
}

export function defaultPast(index: Index, range: { min: string; max: string }): string {
  const scored = Object.keys(index.days).filter((d) => index.days[d] === "scored").sort();
  return scored.at(-1) ?? range.max;
}

export interface Run { first: number; end: number; share: number }

/** The runs of `length` hours, from hour `from` on, with the most and the least wind and sun. */
export function greenRuns(share: number[], length: number, from = 0): { best: Run; worst: Run } | null {
  const runs: Run[] = [];
  for (let first = from; first + length <= share.length; first++) {
    const hours = share.slice(first, first + length);
    runs.push({ first, end: first + length, share: hours.reduce((a, b) => a + b, 0) / length });
  }
  if (!runs.length) return null;
  return {
    best: runs.reduce((a, b) => (b.share > a.share + 1e-9 ? b : a)),
    worst: runs.reduce((a, b) => (b.share < a.share - 1e-9 ? b : a)),
  };
}
