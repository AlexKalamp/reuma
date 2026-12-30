// Demand by hour: lines, a likely range, and an optional strip of the wind and solar share.

import {
  CategoryScale, Chart, Filler, LinearScale, LineController, LineElement, PointElement,
  type ChartDataset, type Plugin,
} from "chart.js";

Chart.register(CategoryScale, Filler, LinearScale, LineController, LineElement, PointElement);

export interface Line {
  key: "ours" | "official" | "actual" | "last_week";
  label: string;
  values: number[];
}

export interface Spec {
  labels: string[];
  lines: Line[];
  band?: { low: number[]; high: number[] };
  strip?: { share: number[]; first: number; end: number; label: string };
  peak?: number;
  height: number;
  label: string;
  number(value: number): string;
  /** Text above and below the values in the pop-up. */
  title(index: number): string;
  notes(index: number): string[];
  zero?: boolean;
  min?: number;
  max?: number;
}

export const STYLE = {
  ours: { colour: "--ours", dash: [], width: 3 },
  official: { colour: "--official", dash: [8, 5], width: 2.25 },
  actual: { colour: "--ink", dash: [], width: 2.25 },
  last_week: { colour: "--week", dash: [2, 4], width: 2 },
} as const;

const make = (tag: string, name: string, parent: HTMLElement): HTMLElement => {
  const element = document.createElement(tag);
  element.className = name;
  parent.append(element);
  return element;
};

export function lowest(spec: Spec): number {
  const all = [...spec.lines.flatMap((l) => l.values), ...(spec.band?.low ?? [])];
  return spec.zero ? 0 : Math.floor(Math.min(...all) / 1000) * 1000;
}

const drawn = new WeakMap<HTMLElement, () => void>();

/** Draws into `box`, replacing what was there. */
export function drawChart(box: HTMLElement, spec: Spec): void {
  drawn.get(box)?.();
  const redraw = () => {
    chart.destroy();
    chart = create(box, spec);
  };
  let chart = create(box, spec);
  const dark = matchMedia("(prefers-color-scheme: dark)");
  dark.addEventListener("change", redraw);
  drawn.set(box, () => {
    dark.removeEventListener("change", redraw);
    chart.destroy();
  });
}

function create(box: HTMLElement, spec: Spec): Chart {
  box.replaceChildren();
  box.tabIndex = 0;
  box.setAttribute("role", "img");
  box.setAttribute("aria-label", spec.label);
  const css = getComputedStyle(box);
  const colour = (name: string) => css.getPropertyValue(name).trim();
  make("div", "unit", box).textContent = "MW";
  const frame = make("div", "frame", box);
  frame.style.height = `${spec.height}px`;
  const canvas = document.createElement("canvas");
  frame.append(canvas);
  const strip = spec.strip && buildStrip(box, spec.strip);
  const tip = make("div", "tip", box);
  tip.setAttribute("role", "status");
  tip.hidden = true;

  const count = spec.labels.length;
  let active: number | null = null;
  const crosshair: Plugin<"line"> = {
    id: "crosshair",
    afterDatasetsDraw({ ctx, chartArea, scales }) {
      if (active === null) return;
      const x = scales.x!.getPixelForValue(active);
      ctx.save();
      ctx.strokeStyle = colour("--ink");
      ctx.beginPath();
      ctx.moveTo(x, chartArea.top);
      ctx.lineTo(x, chartArea.bottom);
      ctx.stroke();
      ctx.restore();
    },
    afterLayout({ chartArea }) {
      if (!strip) return;
      strip.style.marginLeft = `${chartArea.left}px`;
      strip.style.width = `${chartArea.width}px`;
    },
  };

  const plain = { pointRadius: 0, borderWidth: 0, borderColor: "transparent" };
  const datasets: ChartDataset<"line", number[]>[] = spec.band
    ? [
        { ...plain, data: spec.band.low, fill: "+1", backgroundColor: colour("--band") },
        { ...plain, data: spec.band.high },
      ]
    : [];
  for (const line of spec.lines) {
    const style = STYLE[line.key];
    const marks = line.key === "ours" ? spec.peak : undefined;
    datasets.push({
      data: line.values,
      borderColor: colour(style.colour),
      borderDash: [...style.dash],
      borderWidth: style.width,
      borderJoinStyle: "round",
      pointRadius: line.values.map((_, i) => (i === marks ? 5.5 : 0)),
      pointBackgroundColor: colour(style.colour),
      pointBorderColor: colour("--page"),
      pointBorderWidth: 2,
    });
  }

  const font = { family: "Commissioner Variable, sans-serif", size: 13 };
  const every = (width: number) => Math.ceil(count / (width < 520 ? 4 : 8));
  const chart = new Chart(canvas, {
    type: "line",
    data: { labels: spec.labels, datasets },
    plugins: [crosshair],
    options: {
      animation: false,
      maintainAspectRatio: false,
      events: [],
      onResize: () => queueMicrotask(() => { if (active !== null) show(active); }),
      layout: { padding: { top: 6 } },
      scales: {
        x: {
          offset: true,
          grid: { display: false },
          border: { display: false },
          ticks: {
            color: colour("--soft"), font, maxRotation: 0, autoSkip: false,
            callback: (_, i) => (i % every(box.clientWidth) === 0 ? spec.labels[i] : null),
          },
        },
        y: {
          min: spec.min ?? lowest(spec),
          max: spec.max,
          border: { display: false },
          grid: { color: colour("--rule"), drawTicks: false },
          ticks: {
            color: colour("--soft"), font, padding: 8, maxTicksLimit: 6,
            callback: (value) => spec.number(Number(value)),
          },
        },
      },
    },
  });

  const show = (index: number) => {
    active = Math.max(0, Math.min(count - 1, index));
    tip.replaceChildren();
    make("div", "soft", tip).textContent = spec.title(active);
    for (const line of spec.lines) {
      const row = make("div", "", tip);
      const key = make("i", "", row);
      key.style.borderTopColor = colour(STYLE[line.key].colour);
      key.style.borderTopStyle = STYLE[line.key].dash.length ? "dashed" : "solid";
      make("b", "", row).textContent = `${spec.number(line.values[active]!)} MW `;
      row.append(line.label);
    }
    for (const note of spec.notes(active)) make("div", "", tip).textContent = note;
    tip.hidden = false;
    const x = chart.scales.x!.getPixelForValue(active);
    const right = x + 14 + tip.offsetWidth <= box.clientWidth;
    tip.style.left = `${Math.max(0, right ? x + 14 : x - 14 - tip.offsetWidth)}px`;
    chart.draw();
  };
  const hide = () => {
    active = null;
    tip.hidden = true;
    chart.draw();
  };
  const follow = (event: PointerEvent) => {
    const { left, width } = chart.chartArea;
    const x = event.clientX - box.getBoundingClientRect().left;
    show(Math.floor(((x - left) / width) * count));
  };
  box.onpointermove = follow;
  box.onpointerdown = follow;
  box.onpointerleave = hide;
  box.onblur = hide;
  box.onfocus = () => {
    if (box.matches(":focus-visible")) show(spec.peak ?? 0);
  };
  box.onkeydown = (event) => {
    const step = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
    if (step) {
      event.preventDefault();
      show((active ?? spec.peak ?? 0) + step);
    } else if (event.key === "Escape") hide();
  };
  return chart;
}

function buildStrip(box: HTMLElement, strip: NonNullable<Spec["strip"]>): HTMLElement {
  const count = strip.share.length;
  const holder = make("div", "strip", box);
  const cells = make("div", "cells", holder);
  for (const share of strip.share) {
    make("span", "", cells).style.setProperty("--sun", `${Math.max(0, Math.min(100, share))}%`);
  }
  const mark = make("div", "window", holder);
  mark.style.marginLeft = `${(strip.first / count) * 100}%`;
  mark.style.width = `${((strip.end - strip.first) / count) * 100}%`;
  make("span", "", mark).textContent = strip.label;
  return holder;
}
