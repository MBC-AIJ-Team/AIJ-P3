const cache = new Map();
export const scopes = ["전체", "평일", "주말"];
export const stationKey = ({ line, station_code }) => line + "/" + station_code;
export const stationLabel = ({ station_name, line, station_code }) => station_name + " · " + line + " " + station_code;
export const number = new Intl.NumberFormat("ko-KR").format;
export const decimal = (value, digits = 2) => value.toLocaleString("ko-KR", {
  minimumFractionDigits: digits, maximumFractionDigits: digits,
});
export const tenThousands = (value) => decimal(value / 10000, 1) + "만 건";
export const percent = (value) => decimal(value) + "%";
export const signed = (value) => (value > 0 ? "+" : "") + percent(value);
export const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
export const slot = (summary, order) => summary.time_slots[order - 1].slot;
export const shortSlot = (label) => label.replace("시간대", "").replace("06시이전", "<06").replace("24시이후", "24+");

export function load(name) {
  if (!cache.has(name)) {
    cache.set(name, fetch(new URL("./data/explorer/" + name + ".json", import.meta.url))
      .then((response) => {
        if (!response.ok) throw new Error(name + " HTTP " + response.status);
        return response.json();
      })
      .then((data) => {
        if (data.schema_version !== "2.0") throw new Error(name + " schema");
        if (name === "explorer_summary") return data;
        if (!Array.isArray(data.columns) || !Array.isArray(data.rows) || !data.rows.length) {
          throw new Error(name + " empty table");
        }
        return data.rows.map((row) => {
          if (row.length !== data.columns.length) throw new Error(name + " row shape");
          return Object.fromEntries(data.columns.map((key, index) => [key, row[index]]));
        });
      }).catch((error) => {
        cache.delete(name);
        throw error;
      }));
  }
  return cache.get(name);
}

export function element(tag, attributes = {}, ...children) {
  const item = document.createElement(tag);
  for (const [key, value] of Object.entries(attributes)) item.setAttribute(key, value);
  item.append(...children);
  return item;
}

export function svgElement(tag, attributes = {}) {
  const item = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [key, value] of Object.entries(attributes)) item.setAttribute(key, value);
  return item;
}

export function button(text, onClick, attributes = {}) {
  const item = element("button", { type: "button", class: "ex-button", ...attributes }, text);
  item.addEventListener("click", onClick);
  return item;
}

export function select(label, options, update, selected) {
  const input = element("select");
  for (const [value, title] of options) input.append(element("option", { value }, title));
  if (selected !== undefined) input.value = selected;
  input.addEventListener("change", () => update(input.value));
  return { input, field: element("label", { class: "ex-field" }, label, input) };
}

export function toggles(label, options, update, selected = options[0][0]) {
  const group = element("fieldset", { class: "ex-toggle" }, element("legend", {}, label));
  for (const [key, title] of options) {
    group.append(button(title, (event) => {
      group.querySelector('[aria-pressed="true"]').setAttribute("aria-pressed", "false");
      event.currentTarget.setAttribute("aria-pressed", "true");
      update(key);
    }, { "aria-pressed": key === selected, "data-choice": key }));
  }
  return group;
}

export const options = (items) => items.map((item) => [item, item]);
export const controls = (...children) => element("div", { class: "ex-controls" }, ...children);
export const detail = () => element("div", { class: "ex-detail" },
  element("div", { class: "ex-detail-live", role: "status", "aria-atomic": "true" }));

export function source(summary, ids, label) {
  return element("a", { href: summary.source.url, target: "_blank", rel: "noopener" },
    [label, [...new Set(ids)].join(" / "), summary.source_id].filter(Boolean).join(" · "));
}

export function evidence(summary, ids) {
  return element("details", { class: "ex-evidence" },
    element("summary", {}, "근거 및 출처"), source(summary, ids));
}

export function readout(target, title, description, summary, ids) {
  const live = target.firstElementChild;
  live.replaceChildren(element("strong", {}, title),
    ...(typeof description === "string" ? [" · " + description] : [description]));
  const disclosure = target.querySelector(".ex-evidence");
  if (disclosure) {
    const link = disclosure.querySelector("a");
    link.textContent = source(summary, ids).textContent;
  } else {
    target.append(evidence(summary, ids));
  }
}

export function metrics(items, className = "feature-metrics") {
  return element("dl", { class: className }, ...items.map(([label, value]) =>
    element("div", {}, element("dt", {}, label), element("dd", {}, value))));
}

export function scopeNote(summary, text) {
  return element("p", { class: "ex-scope" }, summary.period.replaceAll("~", "–") +
    " · 서울교통공사 제공 구간 1~8호선 · " + text + " · ", source(summary, [], "공식 자료"));
}

export function hit(label, action) {
  const item = button("", action, { class: "chart-hit", "aria-label": label, title: label, "aria-pressed": "false" });
  return item;
}

export function mark(container, item) {
  container.querySelector('[aria-pressed="true"]')?.setAttribute("aria-pressed", "false");
  item?.setAttribute("aria-pressed", "true");
}

export function arrowGrid(container, columns) {
  container.addEventListener("keydown", (event) => {
    if (!["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown", "Home", "End"].includes(event.key)
        || !event.target.matches("button")) return;
    const buttons = [...container.querySelectorAll("button")];
    const i = buttons.indexOf(event.target);
    const moves = { ArrowLeft: i - 1, ArrowRight: i + 1, ArrowUp: i - columns, ArrowDown: i + columns,
      Home: 0, End: buttons.length - 1 };
    const next = buttons[Math.max(0, Math.min(buttons.length - 1, moves[event.key]))];
    next?.focus();
    if (next) event.preventDefault();
  });
}

export function mix(value, maximum, end = [232, 65, 53]) {
  const start = [39, 35, 35];
  const t = Math.max(0, Math.min(1, value / (maximum || 1)));
  return "rgb(" + start.map((x, index) => Math.round(x + (end[index] - x) * t)).join(",") + ")";
}

export function tableDisclosure(headings, rows) {
  const table = element("table");
  table.append(element("thead", {}, element("tr", {},
    ...headings.map((heading) => element("th", { scope: "col" }, heading)))));
  table.append(element("tbody", {}, ...rows.map((row) => element("tr", {}, ...row.map((val) => element("td", {}, val))))));
  return element("details", { class: "ex-details" }, element("summary", {}, "데이터 표 보기"),
    element("div", { class: "ex-table" }, table));
}

export function lines(summary, series, maximum, { mini = false } = {}) {
  const width = 760;
  const height = mini ? 195 : 310;
  const left = mini ? 10 : 67;
  const right = width - 14;
  const top = 9;
  const bottom = height - (mini ? 12 : 35);
  const x = (order) => left + (right - left) * (order - 1) / (summary.time_slots.length - 1);
  const y = (value) => bottom - (bottom - top) * value / maximum;
  const svg = svgElement("svg", { class: "explore-svg", viewBox: [0, 0, width, height].join(" "), "aria-hidden": "true" });
  for (const fraction of [0, .25, .5, .75, 1]) {
    const at = y(maximum * fraction);
    svg.append(svgElement("line", { class: "grid", x1: left, x2: right, y1: at, y2: at }));
    if (!mini) {
      const tick = svgElement("text", { x: left - 8, y: at + 5, "text-anchor": "end" });
      tick.textContent = number(Math.round(maximum * fraction));
      svg.append(tick);
    }
  }
  if (!mini) {
    for (const order of [1, 4, 8, 12, 16, summary.time_slots.length]) {
      const tick = svgElement("text", { x: x(order), y: bottom + 26, "text-anchor": order === 1 ? "start" :
        order === summary.time_slots.length ? "end" : "middle" });
      tick.textContent = shortSlot(slot(summary, order));
      svg.append(tick);
    }
  }
  for (const [index, { values, color, dash = "", width: weight = 2 }] of series.entries()) {
    const line = svgElement("polyline", {
      points: values.map((row) => x(row.slot_order) + "," + y(row.daily_mean)).join(" "),
      fill: "none", stroke: color, "stroke-width": weight, "stroke-dasharray": dash,
      "stroke-linejoin": "round", "vector-effect": "non-scaling-stroke",
    });
    if (mini) {
      line.setAttribute("pathLength", "1");
      line.style.setProperty("--trace-delay", (index * 64) + "ms");
    }
    svg.append(line);
  }
  return svg;
}
