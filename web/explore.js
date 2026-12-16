import {
  button, decimal, element, evidence, lines, load, metrics, number, percent, reducedMotion, scopeNote, signed, source,
  stationKey, tenThousands,
} from "./explore-ui.js";
import { directions, heatmap, profile, ranking } from "./explore-rhythm.js";
import { calendar, concentration, distribution, monthly } from "./explore-calendar.js";

const panels = {
  heatmap, ranking, profile, directions, calendar, monthly, distribution, concentration,
  "city-clock": async (panel, summary) => {
    const [{ cityClock }, rows] = await Promise.all([import("./explore-clock.js"), load("line_hourly")]);
    cityClock(panel, summary, rows);
  },
  "pulse-map": async (panel, summary) => (await import("./explore-map.js")).pulseMap(panel, summary),
};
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

function animateAnnual(total, final) {
  if (reducedMotion.matches || document.hidden) return;
  const display = element("span", { class: "annual-count", "aria-hidden": "true" }, number(0));
  final.before(display);
  final.classList.add("annual-final");
  const start = performance.now();
  function draw(now) {
    const progress = Math.min(1, (now - start) / 690);
    if (progress >= 1 || reducedMotion.matches || document.hidden) {
      display.remove();
      final.classList.remove("annual-final");
      return;
    }
    display.textContent = number(Math.round(total * (1 - (1 - progress) ** 3)));
    requestAnimationFrame(draw);
  }
  requestAnimationFrame(draw);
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
    const stats = metrics([["관측 일수", number(summary.day_counts["전체"])], ["호선·역번호 조합", number(summary.station_count)],
      ["원본 시간 구간", number(summary.time_slots.length)], ["호선", number(labels.length)]], "explore-metrics");
    const chart = element("figure", { class: "hero-mini" }, lines(summary, series, peak.daily_mean, { mini: true }),
      element("figcaption", {}, "호선별 시간대 일평균 승하차 · 공통 축 · 강조선 " + peak.line),
      evidence(summary, [peak.evidence_id]));
    const annual = element("p", { class: "explore-annual" }, number(summary.annual_total));
    target.replaceChildren(element("div", { class: "explore-hero-data" },
      element("div", {}, element("div", { class: "annual-wrap" }, annual),
        element("p", { class: "ex-note" }, "연간 게이트 승하차 건수"), stats), chart),
    scopeNote(summary, "평일 " + summary.day_counts["평일"] + "일 · 주말 " + summary.day_counts["주말"] + "일"));
    animateAnnual(summary.annual_total, annual);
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
  } catch (error) {
    console.warn("Explorer panel: " + name, error.message);
    errorMessage(panel, () => mount(panel));
  }
}

const breaks = {
  async weekday(summary) {
    const days = await load("weekday");
    const friday = days.find((row) => row.weekday === "금");
    const sunday = days.find((row) => row.weekday === "일");
    return [decimal(friday.daily_mean / sunday.daily_mean) + "배",
      "금요일 일평균 " + tenThousands(friday.daily_mean) + " · 일요일 " + tenThousands(sunday.daily_mean),
      ["A05", friday.evidence_id, sunday.evidence_id]];
  },
  async calendar() {
    const days = await load("daily_calendar");
    const day = days.reduce((lowest, row) => row.deviation_percent < lowest.deviation_percent ? row : lowest);
    const [year, month, date] = day.date.split("-").map(Number);
    return [signed(day.deviation_percent).replace("-", "−"), year + "년 " + month + "월 " + date +
      "일 · 해당 날짜를 제외한 동일 요일 중앙값 대비", ["A10", day.evidence_id]];
  },
  concentration(summary) {
    const top = summary.distribution.top_k.find((entry) => entry.k === 10);
    return [percent(top.share_percent), "상위 " + top.k + "개 호선·역번호 조합이 차지한 전체 연간 승하차 비중",
      [top.evidence_id]];
  },
};

async function mountBreak(target) {
  target.setAttribute("aria-busy", "true");
  target.replaceChildren(element("p", { role: "status" }, "데이터를 불러오는 중입니다."));
  try {
    const summary = await load("explorer_summary");
    const [value, explanation, ids] = await breaks[target.dataset.break](summary);
    target.replaceChildren(element("p", { class: "break-value" }, value),
      element("p", { class: "break-explanation" }, explanation), evidence(summary, ids));
    target.setAttribute("aria-busy", "false");
    target.dataset.ready = "true";
  } catch {
    errorMessage(target, () => mountBreak(target));
  }
}

const chapterNav = document.querySelector(".chapter-nav");
const chapterLinks = [...chapterNav.querySelectorAll("a")];
const chapters = chapterLinks.map((link) => document.querySelector(link.hash));
let navigationFrame;

function syncChapter() {
  if (navigationFrame) return;
  navigationFrame = requestAnimationFrame(() => {
    navigationFrame = undefined;
    const readingLine = chapterNav.getBoundingClientRect().bottom + Math.min(150, innerHeight * .18);
    const current = chapters.find((chapter) => {
      const rect = chapter.getBoundingClientRect();
      return rect.top <= readingLine && rect.bottom > readingLine;
    });
    for (const link of chapterLinks) {
      if (link.hash === "#" + current?.id) link.setAttribute("aria-current", "location");
      else link.removeAttribute("aria-current");
    }
  });
}

addEventListener("scroll", syncChapter, { passive: true });
addEventListener("resize", syncChapter);
const main = document.querySelector("main");
let initialAnchor = document.getElementById(location.hash.slice(1));
if (!initialAnchor?.matches(".explore-section, .explore-chapter, .data-break")) initialAnchor = null;
if (initialAnchor) {
  const releaseAnchor = () => { initialAnchor = null; };
  for (const event of ["wheel", "touchstart", "pointerdown", "keydown", "hashchange"]) {
    addEventListener(event, releaseAnchor, { once: true, passive: true });
  }
}
new ResizeObserver(() => {
  // A lazily mounted section above a fresh deep link can push its target away.
  if (initialAnchor) initialAnchor.scrollIntoView({ block: "start" });
  syncChapter();
}).observe(main);

await intro();
const observer = new IntersectionObserver((entries) => {
  for (const entry of entries) {
    if (!entry.isIntersecting) continue;
    observer.unobserve(entry.target);
    const panel = entry.target.querySelector("[data-panel]");
    if (panel) mount(panel);
    else mountBreak(entry.target.querySelector("[data-break]"));
  }
}, { rootMargin: "110px 0px" });
for (const panel of document.querySelectorAll("[data-panel], [data-break]")) observer.observe(panel.closest("section, aside"));
