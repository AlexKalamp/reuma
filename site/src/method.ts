import "./style.css";
import backtest from "./backtest-2025.json";
import { drawChart, type Line } from "./chart";
import { TEXT, type Lang } from "./text";

const text = TEXT[document.documentElement.lang as Lang];
const names = ["ours", "official", "last_week"] as const;

for (const name of names) {
  const row = document.getElementById(`bt-${name}`)!;
  row.querySelector(".mw")!.textContent = text.number(backtest.all[name].MAE);
  row.querySelector(".pc")!.textContent = text.percent(backtest.all[name].MAPE, 1);
}

const lines: Line[] = names.map((key) => ({
  key,
  label: key === "ours" ? text.board.rows.ours : text.series[key],
  values: backtest.by_month[key],
}));
const list = document.getElementById("bt-legend")!;
for (const line of lines) {
  const item = document.createElement("li");
  const key = document.createElement("span");
  key.className = `key plain ${line.key}`;
  item.append(key, line.label);
  list.append(item);
}
const box = document.getElementById("bt-chart")!;
await document.fonts.load("13px 'Commissioner Variable'");
drawChart(box, {
  labels: text.months, lines, height: 300, zero: true,
  label: box.dataset.label!,
  number: text.number,
  title: (i) => `${text.months[i]} 2025`,
  notes: () => [],
});
