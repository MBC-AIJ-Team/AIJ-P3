import {
  button, element, lines, load, number, scopeNote, source, stationKey,
} from "./explore-ui.js";
import { directions, heatmap, profile, ranking } from "./explore-rhythm.js";
import { calendar, concentration, distribution, monthly } from "./explore-calendar.js";

const panels = { heatmap, ranking, profile, directions, calendar, monthly, distribution, concentration };
const subscriptions = new Set();
const selectedStation = {
  current: null,
  set(station) {
    if (station === this.current) return;
    this.current = station;
    for (const update of subscriptions) update();
  },
  subscribe(update) {
    subscriptions.add(update);
    update();
  },
  async ensure() {
    if (this.current) return;
    const [catalog, annual] = await Promise.all([load("stations"), load("station_distribution")]);
    if (this.current) return;
    const highest = annual.reduce((best, row) => row.group_total > best.group_total ? row : best);
    this.set(catalog.find((row) => stationKey(row) === stationKey(highest)));
  },
};

function errorMessage(target, retry) {
  target.setAttribute("aria-busy", "false");
  target.replaceChildren(element("div", { class: "ex-error" },
    element("p", { role: "alert" }, "데이터를 불러오지 못했습니다."),
    button("다시 시도", retry)));
}

async function intro() {
  const target = document.querySelector("#explore-intro");
  target.setAttribute("aria-busy", "true");
  target.replaceChildren(element("p", { role: "status" }, "호선별 데이터를 불러오는 중입니다."));
  try {
    const [summary, rows] = await Promise.all([load("explorer_summary"), load("line_hourly")]);
    const overall = rows.filter((row) => row.day_type === "전체");
    const labels = [...new Set(overall.map((row) => row.line))];
    const peak = overall.reduce((best, row) => row.daily_mean > best.daily_mean ? row : best);
    const palette = ["#bbb3af", "#e0d6d1", "#8a8380", "#b5aca7", "#776f6c", "#a39893", "#ded5d0", "#887f79"];
    const series = labels.map((line, index) => ({
      values: overall.filter((row) => row.line === line), color: line === peak.line ? "#e84135" : palette[index % palette.length],
      width: line === peak.line ? 3 : 1.1,
    })).sort((a, b) => a.width - b.width);
    const stats = element("dl", { class: "explore-metrics" });
    for (const [label, value] of [["관측 일수", summary.day_counts["전체"]], ["호선·역번호 조합", summary.station_count],
      ["원본 시간 구간", summary.time_slots.length], ["호선", labels.length]]) {
      stats.append(element("div", {}, element("dt", {}, label), element("dd", {}, number(value))));
    }
    const chart = element("figure", { class: "hero-mini" }, lines(summary, series, peak.daily_mean, { mini: true }),
      element("figcaption", {}, "호선별 시간대 일평균 승하차 · 0건 기준 공통 축 · 강조선 " + peak.line,
        " · ", source(summary, [peak.evidence_id])));
    target.replaceChildren(element("div", { class: "explore-hero-data" },
      element("div", {}, element("p", { class: "explore-annual" }, number(summary.annual_total)),
        element("p", { class: "ex-note" }, "연간 게이트 승하차 건수"), stats), chart),
    scopeNote(summary, "평일 " + summary.day_counts["평일"] + "일 · 주말 " + summary.day_counts["주말"] + "일"));
    document.querySelector("#source-scope").textContent = summary.period.replaceAll("~", "–") + " · 서울교통공사 제공 구간 "
      + labels[0] + "–" + labels.at(-1) + " · 원본 " + summary.time_slots.length + "개 시간 구간 · 평일 "
      + summary.day_counts["평일"] + "일 · 주말 " + summary.day_counts["주말"] + "일";
    document.querySelector("#source-link").replaceChildren(source(summary, [], "공식 승하차 자료"));
    target.setAttribute("aria-busy", "false");
  } catch {
    errorMessage(target, intro);
  }
}

async function mount(panel) {
  const name = panel.dataset.panel;
  panel.setAttribute("aria-busy", "true");
  panel.replaceChildren(element("p", { role: "status" }, "시각화 데이터를 불러오는 중입니다."));
  try {
    const summary = await load("explorer_summary");
    if (name === "profile") await selectedStation.ensure();
    await panels[name](panel, summary, selectedStation);
    panel.setAttribute("aria-busy", "false");
    panel.dataset.ready = "true";
    panel.closest("section").classList.add("reveal-in");
  } catch {
    errorMessage(panel, () => mount(panel));
  }
}

await intro();
const observer = new IntersectionObserver((entries) => {
  for (const entry of entries) {
    if (!entry.isIntersecting) continue;
    observer.unobserve(entry.target);
    mount(entry.target.querySelector("[data-panel]"));
  }
}, { rootMargin: "110px 0px" });
for (const panel of document.querySelectorAll("[data-panel]")) observer.observe(panel.closest("section"));
