"use strict";

const byId = (id) => document.getElementById(id);
const count = new Intl.NumberFormat("ko-KR", { maximumFractionDigits: 0 });
const tenThousands = new Intl.NumberFormat("ko-KR", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const percentage = new Intl.NumberFormat("ko-KR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const dayControls = byId("day-controls");
const slider = byId("time-slot");
const status = byId("load-status");
const plot = { left: 48, right: 622, top: 18, bottom: 204 };

function timeLabel(slot) {
  return slot.replace("-", "–").replace("시간대", "시").replace("시이", "시 이");
}

function peakOf(rows) {
  return rows.reduce((peak, row) => row.daily_mean > peak.daily_mean ? row : peak);
}

function writeEvidence(id, ...rows) {
  byId(id).textContent = `근거 ${rows.map((row) => row.evidence_id).join(" · ")}`;
}

function narrative({ source, period, tables }, series) {
  const days = series["전체"][0].day_count;
  const total = series["전체"].reduce((sum, row) => sum + row.total, 0);
  byId("annual-total").textContent = count.format(total);
  byId("hero-year").textContent = `서울 지하철 · ${period.slice(0, 4)}`;

  const concentration = tables.concentration.find((row) => row.day_type === "전체");
  const first = series["전체"].find((row) => row.slot === concentration.first_slot);
  const second = series["전체"].find((row) => row.slot === concentration.second_slot);
  byId("finding-concentration").textContent =
    `${timeLabel(first.slot)}에는 하루 평균 약 ${tenThousands.format(first.daily_mean / 10000)}만 건, ` +
    `${timeLabel(second.slot)}에는 약 ${tenThousands.format(second.daily_mean / 10000)}만 건이 기록됐습니다. ` +
    `두 시간대가 연간 승하차의 ${percentage.format(concentration.share_percent)}%를 차지했습니다.`;
  writeEvidence("evidence-concentration", first, second, concentration);

  const weekday = peakOf(series["평일"]);
  const weekend = peakOf(series["주말"]);
  byId("finding-days").textContent =
    `평일에는 ${timeLabel(weekday.slot)}(약 ${tenThousands.format(weekday.daily_mean / 10000)}만 건), ` +
    `주말에는 ${timeLabel(weekend.slot)}(약 ${tenThousands.format(weekend.daily_mean / 10000)}만 건)의 일평균 승하차가 가장 많았습니다.`;
  writeEvidence("evidence-days", weekday, weekend);

  const line = tables.lines.find((row) => row.rank === 1);
  const station = tables.stations.find((row) => row.rank === 1);
  byId("finding-lines").textContent =
    `호선 중 ${line.line}이 하루 평균 약 ${tenThousands.format(line.daily_mean / 10000)}만 건으로 가장 많았습니다. ` +
    `호선·역번호별로는 ${station.line} ${station.station_name}역이 약 ${tenThousands.format(station.daily_mean / 10000)}만 건으로 가장 앞섰습니다.`;
  writeEvidence("evidence-lines", line, station);

  byId("source-id").textContent = source.id;
  byId("source-portal").href = source.url;
  byId("source-download").href = source.download_page;
  byId("source-period").textContent = `${period.replace("~", " ~ ")} (${days}일).`;
  byId("source-days").textContent =
    `평일은 월~금 ${weekday.day_count}일, 주말은 토~일 ${weekend.day_count}일입니다. 월~금 공휴일은 평일에 포함했습니다.`;
}

function svgNode(tag, attrs, label = "") {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [name, value] of Object.entries(attrs)) node.setAttribute(name, value);
  node.textContent = label;
  return node;
}

function createGraph(rows, allSeries) {
  const maximum = Math.max(...allSeries.flat().map((row) => row.daily_mean));
  const tick = Math.max(1, Math.ceil(maximum / 1000000)) * 100000;
  const scale = Math.ceil(maximum / tick) * tick;
  const x = (index) => plot.left + index / (rows.length - 1) * (plot.right - plot.left);
  const y = (value) => plot.bottom - value / scale * (plot.bottom - plot.top);
  const grid = byId("graph-grid");
  const selected = byId("graph-selected");
  const selectedDot = selected.querySelector("circle");
  const peakMark = byId("graph-peak");

  for (let value = 0; value <= scale; value += tick) {
    const py = y(value);
    grid.append(
      svgNode("line", { x1: plot.left, y1: py, x2: plot.right, y2: py }),
      svgNode("text", { x: plot.left - 8, y: py + 6, "text-anchor": "end" }, count.format(value / 10000))
    );
  }
  rows.forEach((row, index) => {
    if (index > 0 && index < rows.length - 1 && !["09", "14", "19"].includes(row.slot.slice(0, 2))) return;
    const anchor = index === 0 ? "start" : index === rows.length - 1 ? "end" : "middle";
    const label = index === 0 || index === rows.length - 1 ? timeLabel(row.slot) : `${row.slot.slice(0, 2)}시`;
    grid.append(svgNode("text", { x: x(index), y: 233, "text-anchor": anchor }, label));
  });

  function renderSeries(active, peak) {
    const path = active.map((row, index) => `${index === 0 ? "M" : "L"}${x(index)},${y(row.daily_mean)}`).join(" ");
    byId("graph-line").setAttribute("d", path);
    byId("graph-area").setAttribute("d", `${path} L${plot.right},${plot.bottom} H${plot.left} Z`);
    peakMark.setAttribute("transform", `translate(${x(active.indexOf(peak))} ${y(peak.daily_mean)})`);
  }

  function select(index, row) {
    selected.setAttribute("transform", `translate(${x(index)} 0)`);
    selectedDot.setAttribute("cy", y(row.daily_mean));
    byId("pulse-volume").setAttribute("r", 75 * Math.sqrt(row.daily_mean / maximum));
  }

  return { renderSeries, select };
}

function enableRhythm(series) {
  const all = series["전체"];
  const graph = createGraph(all, Object.values(series));
  let type = dayControls.querySelector("input:checked").value;
  let active = series[type];
  slider.max = all.length - 1;
  slider.value = active.indexOf(peakOf(active));
  byId("first-slot").textContent = timeLabel(all[0].slot);
  byId("last-slot").textContent = timeLabel(all.at(-1).slot);

  function updateSelection() {
    const index = slider.valueAsNumber;
    const row = active[index];
    const label = timeLabel(row.slot);
    const value = count.format(row.daily_mean);
    byId("selected-slot").textContent = label;
    byId("selected-value").textContent = value;
    slider.setAttribute("aria-valuetext", `${label}, 일평균 ${value}건`);
    byId("graph-desc").textContent = `${type} ${label} 일평균 승하차 ${value}건. ${byId("peak-label").textContent}.`;
    graph.select(index, row);
  }

  function updateType() {
    const peak = peakOf(active);
    byId("peak-label").textContent = `${type} 최고 ${timeLabel(peak.slot)} · ${count.format(peak.daily_mean)}건`;
    graph.renderSeries(active, peak);
    updateSelection();
  }

  dayControls.addEventListener("change", (event) => {
    type = event.target.value;
    active = series[type];
    updateType();
  });
  slider.addEventListener("input", updateSelection);
  updateType();
  dayControls.disabled = false;
  slider.disabled = false;
}

async function loadStory() {
  try {
    const response = await fetch("./data/pulse_2025.json");
    if (!response.ok) throw new Error(`JSON HTTP ${response.status}`);
    const data = await response.json();
    const bySlot = (a, b) => a.slot_order - b.slot_order;
    const series = {
      "전체": [...data.tables.hourly].sort(bySlot),
      "평일": data.tables.day_type.filter((row) => row.day_type === "평일").sort(bySlot),
      "주말": data.tables.day_type.filter((row) => row.day_type === "주말").sort(bySlot),
    };
    narrative(data, series);
    enableRhythm(series);
    status.hidden = true;
  } catch (error) {
    status.textContent = "승하차 데이터를 불러오지 못했습니다. 로컬 HTTP 주소인지 확인하고 페이지를 새로고침해 주세요.";
    console.error(error);
  }
}

loadStory();
