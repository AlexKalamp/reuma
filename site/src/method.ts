import "./style.css";
import backtest from "./backtest-2025.json";
import { drawChart, type Line } from "./chart";
import { drawScatter, type Dot } from "./scatter";
import { TEXT, type Lang } from "./text";
import { choices } from "./ui";
import history from "./weather-demand.json";

const text = TEXT[document.documentElement.lang as Lang];
const names = ["ours", "official", "last_week"] as const;
const $ = (id: string) => document.getElementById(id)!;
const hour = (i: number) => `${String(i % 24).padStart(2, "0")}:00`;
const hours = Array.from({ length: 24 }, (_, i) => hour(i));

function legend(list: HTMLElement, items: { key: string; label: string }[]): void {
  list.replaceChildren(
    ...items.map(({ key, label }) => {
      const item = document.createElement("li");
      const mark = document.createElement("span");
      mark.className = `key ${key}`;
      item.append(mark, label);
      return item;
    }),
  );
}

// The day, step by step
choices($("daily"), (step) => {
  for (const panel of $("daily").querySelectorAll<HTMLElement>(".panels > *")) panel.hidden = panel.id !== step;
  for (const part of $("daily").querySelectorAll<HTMLElement>("[data-step]")) {
    part.classList.toggle("on", part.dataset.step === step);
  }
});

// What each input is worth
const base = backtest.models.blend;
const worst = Math.max(...Object.values(backtest.without));
for (const row of $("inputs").querySelectorAll<HTMLElement>("[data-input]")) {
  const name = row.dataset.input as "all" | keyof typeof backtest.without;
  const error = name === "all" ? base : backtest.without[name];
  row.querySelector<HTMLElement>(".ours")!.style.width = `${(base / worst) * 100}%`;
  row.querySelector<HTMLElement>(".extra")!.style.width = `${((error - base) / worst) * 100}%`;
  row.querySelector(".num")!.textContent = text.number(error);
}

// Totals for 2025
for (const name of names) {
  const row = $(`bt-${name}`);
  row.querySelector(".mw")!.textContent = text.number(backtest.all[name].MAE);
  row.querySelector(".pc")!.textContent = text.percent(backtest.all[name].MAPE, 1);
}

await document.fonts?.load("13px 'Commissioner Variable'");

// How weather drives demand: one dot per day, coldest first
const dots: Dot[] = (history.days as [string, number, number, number][])
  .map(([date, x, y, off]) => ({ date, x, y, off: off === 1 }))
  .sort((a, b) => a.x - b.x);
choices($("weather"), (name) =>
  drawScatter($("weather-chart"), dots.filter((d) => name === "all" || d.off === (name === "off")), {
    label: $("weather-chart").dataset.label!,
    number: text.number,
    describe: (dot) => [
      text.date(dot.date), `${text.number(dot.y)} MW`, text.degrees(dot.x),
      dot.off ? text.method.off : text.method.working,
    ],
  }),
);

// One typical day, by model
const day = backtest.typical_day;
$("model-title").textContent = text.date(day.date);
choices($("models"), (name) => {
  const model = name as "blend" | "ridge" | "lightgbm";
  const average = model === "blend";
  const label = text.method.models[model];
  const lines: Line[] = [
    { key: "ours", label, values: day[model] },
    { key: "actual", label: text.series.actual, values: day.actual },
  ];
  legend($("model-legend"), [
    { key: average ? "ours" : "ours plain", label: label + (average ? text.andRange : "") },
    { key: "actual", label: text.series.actual },
  ]);
  const error = text.number(day.errors[model]);
  drawChart($("model-chart"), {
    labels: hours, lines, height: 300,
    min: Math.floor(Math.min(...day.low, ...day.ridge, ...day.lightgbm, ...day.actual) / 1000) * 1000,
    max: Math.ceil(Math.max(...day.high, ...day.ridge, ...day.lightgbm, ...day.actual) / 1000) * 1000,
    band: average ? { low: day.low, high: day.high } : undefined,
    label: text.method.chartLabel(label, error),
    number: text.number,
    title: (i) => text.range(hour(i), hour(i + 1)),
    notes: (i) => (average ? [text.likely(text.number(day.low[i]!), text.number(day.high[i]!))] : []),
  });
  $("model-error").textContent = text.method.error(error, text.number(backtest.models[model]));
});

// Results by month or by hour
const lines = (values: Record<(typeof names)[number], number[]>): Line[] =>
  names.map((key) => ({
    key, label: key === "ours" ? text.board.rows.ours : text.series[key], values: values[key],
  }));
legend($("bt-legend"), lines(backtest.by_month).map((l) => ({ ...l, key: `${l.key} plain` })));
choices($("results"), (name) => {
  const view = name as "month" | "hour";
  const box = $("bt-chart");
  $("bt-title").textContent = $("bt-title").dataset[view]!;
  drawChart(box, {
    labels: view === "month" ? text.months : hours,
    lines: lines(view === "month" ? backtest.by_month : backtest.by_hour),
    height: 300, zero: true,
    label: box.dataset[view]!,
    number: text.number,
    title: (i) => (view === "month" ? `${text.months[i]} 2025` : text.range(hour(i), hour(i + 1))),
    notes: () => [],
  });
});
