import { readFileSync } from "node:fs";
import { beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("../src/chart", () => ({ drawChart: vi.fn(), lowest: () => 4000 }));
vi.mock("../src/scatter", () => ({ drawScatter: vi.fn() }));

const hours = Array.from({ length: 24 }, (_, i) =>
  new Date(Date.UTC(2027, 0, 5, 22 + i)).toISOString().replace(":00.000Z", "Z"));
const flat = (v: number) => Array(24).fill(v);
const score = (MAE: number) => ({ MAE, MAPE: 2.5, bias: 0 });

const day = (change = {}) => ({
  target: "2027-01-06", created: "2027-01-05T05:20:00Z", status: "on time", model: "blend",
  version: "v1/2027-01", time: hours, mw: [...flat(5000).slice(1), 7306], low: flat(4900),
  high: flat(7400), against_week: 4, official: flat(5100), official_early: false, share: flat(20),
  green: { first: 11, end: 14, share: 112, day_share: 42 }, actual: null, scores: null,
  week_earlier: {
    target: { date: "2027-01-06", temperature: { mean: 5, min: 2, max: 9 }, holiday: { en: "Epiphany", el: "Θεοφάνεια" }, mw: 6000 },
    earlier: { date: "2026-12-30", temperature: { mean: 9, min: 6, max: 13 }, holiday: null, mw: 5000 },
    weather_effect: "up", change: 20,
  },
  ...change,
});
const index = (change = {}) => ({
  updated: "2027-01-05", first: "2027-01-01", latest: "2027-01-06",
  days: {
    "2027-01-01": "scored", "2027-01-02": "scored", "2027-01-03": "forecast",
    "2027-01-04": "missed", "2027-01-05": "forecast", "2027-01-06": "forecast",
  },
  counts: { scored: 2, missed: 1, late: 0, fallback: 0, no_official: 0 },
  scoreboard: {
    last_30_days: { days: 2, ours: score(150), official: score(140), last_week: score(400) },
    all: { days: 2, ours: score(150), official: score(140), last_week: score(400) },
    verdict: "too early",
  },
  ...change,
});

async function open(file: string, idx: unknown, latest: unknown, now: string) {
  const html = readFileSync(file, "utf8");
  document.documentElement.lang = file.startsWith("el") ? "el" : "en";
  document.body.innerHTML = html.slice(html.indexOf("<body>") + 6, html.indexOf("</body>"));
  vi.stubGlobal("fetch", async (url: string) => {
    const name = url.split("/data/")[1]!;
    if (name === "index.json") return idx ? Response.json(idx) : new Response("", { status: 404 });
    const target = name.slice(5, 15);
    return Response.json({ ...(latest as object), target });
  });
  vi.resetModules();
  const { start } = await import("../src/main");
  await start(new Date(now));
  await new Promise((done) => setTimeout(done, 5));
}
const seen = (id: string) => {
  const element = document.getElementById(id)!;
  return element.closest("[hidden]") ? "" : element.textContent!;
};
const EVENING = "2027-01-05T18:00:00Z";

beforeEach(() => vi.spyOn(console, "error").mockImplementation(() => {}));

describe("main page", () => {
  it("shows tomorrow with the comparison, and no notice", async () => {
    await open("index.html", index(), day(), EVENING);
    expect(seen("headline")).toBe("Tomorrow, demand should peak at 7,306\u00a0MW around\u00a023:00");
    expect(seen("compare")).toContain("about 4% higher than the average daily peak of the past week");
    expect(seen("about")).toContain("saved on 5 January at 07:20, before the 11:00 deadline");
    expect(seen("green-title")).toBe("Greenest hours: 11:00 to 14:00");
    expect(seen("notice")).toBe("");
    expect(seen("board")).toContain("Too early to tell. 2 days have been scored");
  });
  it("speaks Greek, with Greek number formats", async () => {
    await open("el/index.html", index(), day(), EVENING);
    expect(seen("headline")).toContain("Αύριο η ζήτηση");
    expect(seen("headline")).toContain("7.306");
    expect(seen("board")).toContain("Είναι νωρίς");
  });
  it("has nothing to show before the first forecast", async () => {
    await open("index.html", { updated: "2026-12-29", first: null, latest: null, days: {} }, null, "2026-12-29T10:00Z");
    expect(seen("notice")).toContain("31 December 2026");
    expect(seen("headline")).toBe("");
    expect(seen("board")).toContain("There are no average scores yet");
    expect(seen("past")).toContain("Nothing to look back at yet");
  });
  it("says when the official and wind forecasts are still to come", async () => {
    await open("index.html", index(), day({ official: null, share: null, green: null }), EVENING);
    expect(seen("about")).toContain("added in the afternoon");
    expect(seen("green-body")).toContain("Available this evening");
  });
  it("labels late and fallback forecasts", async () => {
    await open("index.html", index(), day({ status: "late", model: "fallback" }), EVENING);
    expect(seen("about")).toContain("does not count in the scores");
    expect(seen("about")).toContain("simpler backup model");
  });
  it("never presents an old forecast as tomorrow's", async () => {
    await open("index.html", index(), day(), "2027-01-06T12:00Z");
    expect(seen("headline")).toMatch(/^Today/);
    expect(seen("notice")).toContain("has not arrived");
    await open("index.html", index(), day(), "2027-01-09T12:00Z");
    expect(seen("headline")).toMatch(/^The newest forecast was for Wednesday,? 6 January 2027$/);
    expect(seen("notice")).toContain("Something is wrong");
  });
  it("shows an error and no numbers when a file is broken", async () => {
    for (const [i, d] of [[null, day()], [index(), day({ mw: [1, 2] })]]) {
      await open("index.html", i, d, EVENING);
      expect(seen("notice")).toContain("could not be read");
      expect(seen("headline") + seen("board") + seen("past")).toBe("");
      expect(document.querySelector(".loading")).toBeNull();
    }
  });
  it("explains the day against a week earlier", async () => {
    await open("index.html", index(), day(), EVENING);
    expect(seen("why-title")).toBe("Why tomorrow looks like this");
    expect(seen("why-text")).toMatch(/4.°C colder.*pushes demand up.*public holiday.*20% more demand/);
    expect(seen("why-table")).toContain("Epiphany");
    await open("el/index.html", index(), day(), EVENING);
    expect(seen("why-table")).toContain("Θεοφάνεια");
    await open("index.html", index(), day({ week_earlier: null }), EVENING);
    expect(seen("why")).toBe("");
  });
  it("finds the best time for the chosen number of hours", async () => {
    const share = flat(10).map((v, i) => (i >= 11 && i < 14 ? 100 + i : v));
    await open("index.html", index(), day({ share }), EVENING);
    expect(seen("best-text")).toContain("Best 2 hours: 12:00 to 14:00");
    document.querySelector<HTMLElement>('#best [data-show="4"]')!.click();
    expect(seen("best-text")).toMatch(/Best 4 hours: 10:00 to 14:00/);
    await open("index.html", index(), day({ share }), "2027-01-06T13:30Z"); // 15:30 in Athens, same day
    expect(seen("best-text")).toContain("16:00 to 18:00");
    await open("index.html", index(), day({ share }), "2027-01-06T21:30Z");
    expect(seen("best-text")).toContain("not enough of today left");
    await open("index.html", index(), day({ share: null, green: null }), EVENING);
    expect(seen("best")).toBe("");
  });
  it("only names a winner when the data says so", async () => {
    const won = index({ scoreboard: { ...index().scoreboard, verdict: "official" } });
    await open("index.html", won, day(), EVENING);
    expect(seen("board")).toContain("The official forecast is ahead.");
  });
  it.each([
    ["index.html", "saved too early", "official not compared", "saved too early: 1"],
    ["el/index.html", "αποθηκεύτηκε πολύ νωρίς", "η επίσημη δεν συγκρίθηκε", "πολύ νωρίς: 1"],
  ])("explains a day left out because of an early official copy: %s", async (file, note, error, count) => {
    const early = day({ official_early: true, scores: { ours: score(1), official: null, last_week: score(3) } });
    await open(file, index({ counts: { ...index().counts, no_official: 1 } }), early, EVENING);
    expect(seen("about")).toContain(note);
    expect(seen("past")).toContain(note);
    expect(seen("past")).toContain(error);
    expect(seen("board")).toContain(count);
    await open(file, index(), day(), EVENING);
    expect(seen("about")).not.toContain(note);
  });
  it("shows a missed day as missed", async () => {
    await open("index.html", index(), day({ scores: { ours: score(1), official: null, last_week: score(3) } }), EVENING);
    expect(seen("past")).toContain("official not saved");
    const input = document.getElementById("day") as HTMLInputElement;
    input.value = "2027-01-04";
    input.dispatchEvent(new Event("change"));
    await new Promise((done) => setTimeout(done, 5));
    expect(seen("past")).toContain("No forecast was saved for this day");
  });
});

it("both languages have the same parts", () => {
  const ids = (file: string) => [...readFileSync(file, "utf8").matchAll(/id="([^"]+)"/g)].map((m) => m[1]);
  expect(ids("el/index.html")).toEqual(ids("index.html"));
  expect(ids("el/method/index.html")).toEqual(ids("method/index.html"));
});

describe("method page", () => {
  it.each(["method/index.html", "el/method/index.html"])("explains with switches: %s", async (file) => {
    const html = readFileSync(file, "utf8");
    document.documentElement.lang = file.startsWith("el") ? "el" : "en";
    document.body.innerHTML = html.slice(html.indexOf("<body>") + 6, html.indexOf("</body>"));
    vi.resetModules();
    await import("../src/method");
    const press = (name: string) => document.querySelector<HTMLElement>(`[data-show="${name}"]`)!.click();
    const open = () => [...document.querySelectorAll<HTMLElement>(".panels > *")].filter((p) => !p.hidden).map((p) => p.id);
    expect(open()).toEqual(["step-1"]);
    press("step-3");
    expect(open()).toEqual(["step-3"]);
    expect(seen("model-error")).toMatch(/129.*158/);
    press("ridge");
    expect(seen("model-error")).toMatch(/151.*16[45]/);
    const before = seen("bt-title");
    press("hour");
    expect(seen("bt-title")).not.toBe(before);
    expect(document.querySelector('[data-input="weather"] .num')!.textContent).toBe("213");
    expect(document.querySelectorAll('#results [aria-pressed="true"]').length).toBe(1);
  });
});
