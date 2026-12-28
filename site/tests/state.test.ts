import { describe, expect, it } from "vitest";
import { BadData, checkDay, checkIndex, type Index } from "../src/data";
import { addDays, athens, defaultPast, freshness, hourEnd, hourLabel, pastRange } from "../src/state";

const at = (text: string) => new Date(text);

describe("time in Athens, wherever the visitor is", () => {
  it("changes day at midnight in Athens, not in UTC", () => {
    expect(athens(at("2027-01-01T21:59:00Z"))).toEqual({ day: "2027-01-01", hour: 23 });
    expect(athens(at("2027-01-01T22:00:00Z"))).toEqual({ day: "2027-01-02", hour: 0 });
    expect(athens(at("2027-07-01T21:00:00Z")).day).toBe("2027-07-02");
  });
  it("labels hours on clock-change days", () => {
    expect(hourLabel("2027-10-31T00:00Z")).toBe("03:00");
    expect(hourLabel("2027-10-31T01:00Z")).toBe("03:00");
    expect(hourEnd("2027-03-28T00:00Z")).toBe("04:00");
  });
  it("adds days across months and clock changes", () => {
    expect(addDays("2027-03-27", 2)).toBe("2027-03-29");
    expect(addDays("2027-01-01", -1)).toBe("2026-12-31");
  });
});

describe("how fresh the newest forecast is", () => {
  it.each([
    [null, "2027-01-05T10:00Z", "none"],
    ["2027-01-06", "2027-01-05T10:00Z", "tomorrow"],
    ["2027-01-06", "2027-01-05T22:30Z", "today"],
    ["2027-01-06", "2027-01-06T08:59Z", "today"],
    ["2027-01-06", "2027-01-06T09:00Z", "overdue"],
    ["2027-01-06", "2027-01-06T22:00Z", "old"],
  ])("%s seen at %s is %s", (latest, now, expected) => {
    expect(freshness(latest, at(now))).toBe(expected);
  });
});

const index = (days: Index["days"], updated: string): Index => ({
  updated, first: Object.keys(days)[0] ?? null, latest: Object.keys(days).at(-1) ?? null, days,
});

describe("past days", () => {
  it("offers nothing before the first forecast day has begun", () => {
    expect(pastRange(index({ "2027-01-01": "forecast" }, "2026-12-31"), at("2026-12-31T10:00Z"))).toBeNull();
    expect(pastRange(index({}, "2026-12-31"), at("2027-01-31T10:00Z"))).toBeNull();
  });
  it("does not reach past the last site update, so no day is wrongly called missed", () => {
    const old = index({ "2027-01-01": "scored", "2027-01-02": "forecast" }, "2027-01-02");
    expect(pastRange(old, at("2027-01-09T10:00Z"))).toEqual({ min: "2027-01-01", max: "2027-01-02" });
  });
  it("opens on the newest scored day", () => {
    const i = index({ "2027-01-01": "scored", "2027-01-02": "missed" }, "2027-01-02");
    expect(defaultPast(i, { min: "2027-01-01", max: "2027-01-02" })).toBe("2027-01-01");
  });
});

describe("broken files", () => {
  const day = (n: number) => ({
    target: "2027-01-01", time: Array(n).fill("2027-01-01T00:00Z"), mw: Array(n).fill(1),
    low: Array(n).fill(1), high: Array(n).fill(1), official: null, share: null, actual: null,
  });
  it("accepts 23, 24 and 25 hours only", () => {
    for (const n of [23, 24, 25]) expect(checkDay(day(n), "2027-01-01").mw).toHaveLength(n);
    expect(() => checkDay(day(22), "2027-01-01")).toThrow(BadData);
  });
  it("refuses gaps, short lists, the wrong day and an incomplete index", () => {
    expect(() => checkDay({ ...day(24), mw: [...Array(23).fill(1), null] }, "2027-01-01")).toThrow(BadData);
    expect(() => checkDay({ ...day(24), official: [1] }, "2027-01-01")).toThrow(BadData);
    expect(() => checkDay(day(24), "2027-01-02")).toThrow(BadData);
    expect(() => checkIndex({ updated: "x", days: {}, latest: "2027-01-01" })).toThrow(BadData);
  });
});
