import {
  controls, decimal, detail, element, metrics, options, readout, scopes, select, shortSlot, slot, svgElement, toggles,
} from "./explore-ui.js";
import { timeline } from "./explore-playback.js";

const all = scopes[0];
const center = 250;
const baseline = 57;
const span = 137;
const polar = (radius, angle) => [center + Math.cos(angle) * radius, center + Math.sin(angle) * radius];

export function cityClock(target, summary, rows) {
  const slots = summary.time_slots;
  const lines = [...new Set(rows.map(({ line }) => line))];
  const series = new Map();
  for (const day of scopes) {
    const dayRows = rows.filter((row) => row.day_type === day);
    for (const route of [all, ...lines]) {
      const numbers = slots.map(({ slot_order }) => {
        const cells = dayRows.filter((row) => row.slot_order === slot_order && (route === all || route === row.line));
        const total = cells.reduce((sum, row) => sum + row.group_total, 0);
        return { total, average: total / summary.day_counts[day], evidence: cells.map((row) => row.evidence_id) };
      });
      series.set(day + "/" + route, numbers);
    }
  }
  const maximum = Math.max(...[...series.values()].flatMap((numbers) => numbers.map(({ average }) => average)));
  const chart = svgElement("svg", { class: "city-clock-view", viewBox: "0 0 500 500", role: "img",
    "aria-label": "원본 시간 구간 20개를 동일 각도로 펼친 일평균 이용량 원형 막대그래프" });
  const guides = svgElement("g", { class: "clock-guides" });
  const labels = svgElement("g", { class: "clock-labels" });
  const bars = svgElement("g", { class: "clock-bars" });
  const hits = svgElement("g", { class: "clock-hits" });
  const cursor = svgElement("circle", { class: "clock-cursor", r: 3.8 });
  const peakMarker = svgElement("circle", { class: "clock-peak-marker", r: 3.8 });
  for (const fraction of [0, .25, .5, .75, 1]) {
    guides.append(svgElement("circle", { cx: center, cy: center, r: baseline + span * fraction }));
  }
  chart.append(guides, bars, labels, peakMarker, cursor, hits);
  const marks = slots.map(({ slot_order, slot: label }, index) => {
    const angle = ((index + .5) / slots.length - .25) * Math.PI * 2;
    const [x1, y1] = polar(baseline, angle);
    const bar = svgElement("line", { x1, y1, "data-slot": slot_order, pathLength: 1 });
    bar.style.setProperty("--clock-delay", index * 21 + "ms");
    bars.append(bar);
    const [x2, y2] = polar(baseline + span, angle);
    const hit = svgElement("line", { x1, y1, x2, y2 });
    const title = svgElement("title");
    hit.append(title);
    hit.addEventListener("click", () => time.setOrder(slot_order));
    hits.append(hit);
    if ([1, 4, 7, 10, 13, 16, 20].includes(slot_order)) {
      const [x, y] = polar(218, angle);
      const tick = svgElement("text", { x, y, "text-anchor": "middle", "dominant-baseline": "middle" });
      tick.textContent = shortSlot(label);
      labels.append(tick);
    }
    return { angle, bar, title };
  });
  const selected = detail();
  const highlights = element("div");
  let day = all;
  let order = 4;
  const dayField = toggles("요일 유형", options(scopes), (value) => {
    day = value;
    render();
  });
  const route = select("호선", options([all, ...lines]), render);
  const time = timeline(summary, "clock-slot", (value) => {
    order = value;
    render();
  }, { first: order, delay: 900 });

  function placeMarker(marker, radius, angle) {
    const [x, y] = polar(radius, angle);
    marker.setAttribute("cx", x);
    marker.setAttribute("cy", y);
  }
  function render() {
    const numbers = series.get(day + "/" + route.input.value);
    const peak = numbers.reduce((best, current, index) => current.total > numbers[best].total ? index : best, 0);
    const chosen = numbers[order - 1];
    for (const [index, { angle, bar, title }] of marks.entries()) {
      const { average } = numbers[index];
      const [x, y] = polar(baseline + span * average / maximum, angle);
      bar.setAttribute("x2", x);
      bar.setAttribute("y2", y);
      bar.classList.toggle("is-peak", index === peak);
      bar.classList.toggle("is-selected", index === order - 1);
      title.textContent = slot(summary, index + 1) + " · " + decimal(average, 1) + "건/일";
    }
    placeMarker(cursor, 203, marks[order - 1].angle);
    placeMarker(peakMarker, 203, marks[peak].angle);
    highlights.replaceChildren(metrics([
      ["선택 구간 · " + slot(summary, order), decimal(chosen.average, 1) + "건/일"],
      ["최고 구간 · " + slot(summary, peak + 1), decimal(numbers[peak].average, 1) + "건/일"],
    ], "feature-metrics clock-metrics"));
    readout(selected, slot(summary, order), day + " · " + route.input.value + " · " +
      decimal(chosen.average, 1) + "건/일", summary, chosen.evidence);
    selected.dataset.count = chosen.total;
    selected.dataset.peak = peak + 1;
  }
  target.replaceChildren(controls(dayField, route.field, time.play), time.field,
    element("div", { class: "clock-layout" }, chart, element("div", {}, highlights, selected,
      element("p", { class: "ex-note" }, "적색은 선택 범위의 최고 구간입니다. 모든 필터에 같은 축을 사용합니다. 바깥 눈금 " +
        decimal(maximum, 1) + "건/일."),
      element("p", { class: "ex-note" }, "원본 20개 집계 구간을 동일한 각도로 배치했습니다. 실제 24시간 시계의 시간 비율과 다릅니다."))));
  render();
}
