// One dot per day: average temperature against average demand.

import { Chart, LinearScale, PointElement, ScatterController } from "chart.js";
import { make } from "./ui";

Chart.register(LinearScale, PointElement, ScatterController);

export type Dot = { date: string; x: number; y: number; off: boolean };

export interface ScatterText {
  label: string;
  number(value: number): string;
  describe(dot: Dot): string[];
}

const drawn = new WeakMap<HTMLElement, () => void>();

/** Dots must be sorted by temperature, so that the arrow keys walk from cold to hot. */
export function drawScatter(box: HTMLElement, dots: Dot[], text: ScatterText): void {
  drawn.get(box)?.();
  let chart = create(box, dots, text);
  const redraw = () => {
    chart.destroy();
    chart = create(box, dots, text);
  };
  const dark = matchMedia("(prefers-color-scheme: dark)");
  dark.addEventListener("change", redraw);
  drawn.set(box, () => {
    dark.removeEventListener("change", redraw);
    chart.destroy();
  });
}

function create(box: HTMLElement, dots: Dot[], text: ScatterText): Chart {
  box.replaceChildren();
  box.tabIndex = 0;
  box.setAttribute("role", "img");
  box.setAttribute("aria-label", text.label);
  const css = getComputedStyle(box);
  const colour = (name: string) => css.getPropertyValue(name).trim();
  make("div", "unit", box).textContent = "MW";
  const frame = make("div", "frame", box);
  frame.style.height = "380px";
  const canvas = document.createElement("canvas");
  frame.append(canvas);
  const tip = make("div", "tip", box);
  tip.setAttribute("role", "status");
  tip.hidden = true;

  let active: number | null = null;
  const font = { family: "Commissioner Variable, sans-serif", size: 13 };
  const ticks = { color: colour("--soft"), font };
  const group = (off: boolean) => dots.filter((dot) => dot.off === off);
  const chart = new Chart(canvas, {
    type: "scatter",
    data: {
      datasets: [
        {
          data: group(false), pointRadius: 3.5, pointBackgroundColor: colour("--ours"),
          pointBorderWidth: 0,
        },
        {
          data: group(true), pointStyle: "triangle", pointRadius: 5,
          pointBackgroundColor: "transparent", pointBorderColor: colour("--ink"),
          pointBorderWidth: 1.4,
        },
      ],
    },
    plugins: [
      {
        id: "ring",
        afterDatasetsDraw({ ctx, scales }) {
          if (active === null) return;
          const dot = dots[active]!;
          ctx.save();
          ctx.strokeStyle = colour("--ink");
          ctx.lineWidth = 2.5;
          ctx.beginPath();
          ctx.arc(scales.x!.getPixelForValue(dot.x), scales.y!.getPixelForValue(dot.y), 9, 0, 7);
          ctx.stroke();
          ctx.restore();
        },
      },
    ],
    options: {
      animation: false,
      maintainAspectRatio: false,
      events: [],
      layout: { padding: { top: 6, right: 10 } },
      scales: {
        x: {
          min: 0, max: 36, border: { display: false }, grid: { display: false },
          ticks: { ...ticks, stepSize: 6, callback: (value) => `${value} °C` },
        },
        y: {
          min: 3000, max: 9000, border: { display: false },
          grid: { color: colour("--rule"), drawTicks: false },
          ticks: { ...ticks, padding: 8, stepSize: 1000, callback: (v) => text.number(Number(v)) },
        },
      },
    },
  });

  const place = (dot: Dot) => ({
    x: chart.scales.x!.getPixelForValue(dot.x),
    y: chart.scales.y!.getPixelForValue(dot.y),
  });
  const show = (index: number) => {
    active = Math.max(0, Math.min(dots.length - 1, index));
    tip.replaceChildren();
    text.describe(dots[active]!).forEach((line, i) => {
      make(i === 1 ? "b" : "div", i === 0 ? "soft" : "", tip).textContent = line;
    });
    tip.hidden = false;
    const at = place(dots[active]!);
    const right = at.x + 18 + tip.offsetWidth <= box.clientWidth;
    tip.style.left = `${Math.max(0, right ? at.x + 18 : at.x - 18 - tip.offsetWidth)}px`;
    tip.style.top = `${Math.max(0, Math.min(at.y - 20, frame.offsetHeight - tip.offsetHeight))}px`;
    chart.draw();
  };
  const hide = () => {
    active = null;
    tip.hidden = true;
    chart.draw();
  };
  const follow = (event: PointerEvent) => {
    const { left, top } = frame.getBoundingClientRect();
    let [best, nearest] = [Infinity, 0];
    dots.forEach((dot, i) => {
      const at = place(dot);
      const gap = Math.hypot(at.x - (event.clientX - left), at.y - (event.clientY - top));
      if (gap < best) [best, nearest] = [gap, i];
    });
    if (best < 40) show(nearest);
    else hide();
  };
  box.onpointermove = follow;
  box.onpointerdown = follow;
  box.onpointerleave = hide;
  box.onblur = hide;
  box.onfocus = () => {
    if (box.matches(":focus-visible")) show(0);
  };
  box.onkeydown = (event) => {
    const step = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
    if (step) {
      event.preventDefault();
      show((active ?? 0) + step);
    } else if (event.key === "Escape") hide();
  };
  return chart;
}
