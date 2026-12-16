import {
  arrowGrid, button, controls, decimal, detail, element, evidence, hit, load, mark, metrics, mix, number, percent, readout,
  scopeNote, select, signed, stationKey, stationLabel, svgElement, tableDisclosure, tenThousands, toggles,
} from "./explore-ui.js";

export async function calendar(panel, summary) {
  const rows = await load("daily_calendar");
  const years = [...new Set(rows.map((row) => Number(row.date.slice(0, 4))))];
  const year = years[0];
  const months = new Map();
  for (const row of rows) {
    const m = Number(row.date.slice(5, 7));
    if (!months.has(m)) months.set(m, []);
    months.get(m).push(row);
  }
  const weekdays = [..."월화수목금토일"];
  const byDeviation = [...rows].sort((a, b) => a.deviation_percent - b.deviation_percent);
  const low = byDeviation[0];
  const high = byDeviation.at(-1);
  const maxDaily = Math.max(...rows.map((row) => row.group_total));
  const maxDeviation = Math.max(Math.abs(low.deviation_percent), Math.abs(high.deviation_percent));
  let unit = "total";
  let date = rows[0].date;
  const calendarGrid = element("div", { class: "cal-grid" });
  const result = detail();
  const scale = element("div", { class: "ex-legend" });

  function render() {
    const isTotal = unit === "total";
    const swatches = isTotal ? [[0, "0건"], [maxDaily / 2, number(Math.round(maxDaily / 2)) + "건"],
      [maxDaily, number(maxDaily) + "건"]] : [[-maxDeviation, signed(-maxDeviation)], [0, "0%"], [maxDeviation, signed(maxDeviation)]];
    const color = (value) => isTotal ? mix((value / maxDaily) ** 1.6, 1, [224, 61, 47]) :
      mix(Math.sqrt(Math.abs(value) / maxDeviation), 1, value < 0 ? [121, 113, 109] : [235, 70, 56]);
    scale.replaceChildren(isTotal ? "일별 승하차 건수" : "동일 요일 기준 편차율", ...swatches.map(([value, label]) =>
      element("span", {}, element("i", { style: "background:" + color(value) }), label)));
    const sections = [];
    let selected;
    for (const [month, monthRows] of months) {
      const monthGrid = element("div", { class: "cal-cells" }, ...weekdays.map((day) =>
        element("span", { class: "cal-dayname", "aria-hidden": "true" }, day)));
      const start = (new Date(Date.UTC(year, month - 1, 1)).getUTCDay() + 6) % 7;
      for (let i = 0; i < start; i++) monthGrid.append(element("span", { class: "cal-blank", "aria-hidden": "true" }));
      for (const row of monthRows) {
        const val = isTotal ? row.group_total : row.deviation_percent;
        const choose = () => {
          date = row.date;
          mark(calendarGrid, cell);
          for (const other of calendarGrid.querySelectorAll("button[tabindex='0']")) other.tabIndex = -1;
          cell.tabIndex = 0;
          readout(result, row.date + " (" + row.weekday + ")", number(row.group_total) + "건 · 동일 요일 중앙값 "
            + row.peer_median.toLocaleString("ko-KR") + "건 · 편차 " + signed(row.deviation_percent) +
            " · 대상일 제외 " + row.reference_days + "일 참조", summary, [row.evidence_id]);
        };
        const cell = hit(row.date + " " + row.weekday + "요일 · " + (isTotal ? number(val) + "건" : signed(val)), choose);
        cell.dataset.date = row.date;
        cell.tabIndex = -1;
        cell.textContent = String(Number(row.date.slice(-2)));
        if (!isTotal && val) cell.append(element("span", { "aria-hidden": "true", class: "cal-sign" }, val < 0 ? "−" : "+"));
        if (row === high || row === low) {
          cell.classList.add(row === high ? "cal-max" : "cal-min");
          cell.setAttribute("aria-label", cell.getAttribute("aria-label") + (row === high ? " · 편차 최고" : " · 편차 최저"));
        }
        cell.style.setProperty("--cell", color(val));
        cell.addEventListener("focus", choose);
        monthGrid.append(cell);
        if (row.date === date) selected = cell;
      }
      const remaining = (7 - (start + monthRows.length) % 7) % 7;
      for (let i = 0; i < remaining; i++) monthGrid.append(element("span", { class: "cal-blank", "aria-hidden": "true" }));
      sections.push(element("div", {}, element("h3", {}, month + "월"), monthGrid));
    }
    calendarGrid.replaceChildren(...sections);
    selected.click();
  }
  arrowGrid(calendarGrid, weekdays.length);
  const extremeButton = (row, label) => {
    const item = button("", () => {
      calendarGrid.querySelector('[data-date="' + row.date + '"]').focus();
    }, { class: "ex-button calendar-extreme" });
    item.append(element("strong", {}, signed(row.deviation_percent).replace("-", "−")), label + " · " + row.date);
    return item;
  };
  const reading = element("div", { class: "calendar-extremes" },
    extremeButton(low, "편차 최저"), extremeButton(high, "편차 최고"));
  panel.replaceChildren(controls(toggles("표시 단위", [["total", "일별 총 건수"], ["delta", "동일 요일 대비 편차"]],
    (value) => { unit = value; render(); })), reading, evidence(summary, [low.evidence_id, high.evidence_id]),
    scale, calendarGrid, result,
    scopeNote(summary, "일별 게이트 승하차 건수와 동일 요일 중앙값 대비 편차율"));
  render();
}

function columnChart(rows, label, value, format, onSelect, { emphasis = false, showCounts = false } = {}) {
  const max = Math.max(...rows.map(value));
  const min = Math.min(...rows.map(value));
  const grid = element("div", { class: "column-chart" + (showCounts ? " histogram-chart" : "") });
  for (const row of rows) {
    const current = value(row);
    const cell = hit(label(row) + " · " + format(current), () => { mark(grid, cell); onSelect(row); });
    cell.classList.add("column-track");
    if (emphasis && current === max) cell.classList.add("is-highlight");
    if (emphasis && current === min) cell.classList.add("is-low");
    cell.append(element("i", { style: "height:" + 100 * current / max + "%", "aria-hidden": "true" }));
    if (showCounts) cell.append(element("b", { class: "histogram-count", "aria-hidden": "true" }, number(current)));
    grid.append(element("div", { class: "column-item" }, cell, element("span", {}, label(row))));
  }
  return element("div", { class: "column-plot" },
    element("div", { class: "column-axis" }, format(max), element("span", {}, "0")), grid);
}

function extremes(rows) {
  const sorted = [...rows].sort((a, b) => a.daily_mean - b.daily_mean);
  return [sorted.at(-1), sorted[0]];
}

export async function monthly(panel, summary) {
  const [months, days] = await Promise.all([load("monthly"), load("weekday")]);
  const graph = element("div");
  const monthHighlights = element("div");
  const monthDetails = detail();
  const weekDetails = detail();
  const labelMonth = (row) => row.month + "월";
  const labelDay = (row) => row.weekday + "요일";
  const [highMonth, lowMonth] = extremes(months);
  const [highDay, lowDay] = extremes(days);
  const describe = (target, label, row) => readout(target, label(row),
    "일평균 " + decimal(row.daily_mean, 1) + "건 · 총 " + number(row.group_total) + "건 · " + row.observed_days + "일",
    summary, [row.evidence_id]);
  function draw(unit) {
    const daily = unit === "mean";
    const value = (row) => daily ? row.daily_mean : row.group_total;
    const format = daily ? tenThousands : (count) => number(count) + "건";
    const [high, low] = daily ? [highMonth, lowMonth] : [
      months.reduce((best, row) => row.group_total > best.group_total ? row : best),
      months.reduce((best, row) => row.group_total < best.group_total ? row : best),
    ];
    monthHighlights.replaceChildren(metrics([[labelMonth(high) + " · 최고", format(value(high))],
      [labelMonth(low) + " · 최저", format(value(low))]]), evidence(summary, [high.evidence_id, low.evidence_id]));
    graph.dataset.unit = unit;
    graph.replaceChildren(columnChart(months, labelMonth, value, format,
      (row) => describe(monthDetails, labelMonth, row), { emphasis: true }));
  }

  panel.replaceChildren(controls(toggles("월별 표시 단위", [["mean", "일평균"], ["total", "월별 총량"]], draw)),
    monthHighlights, graph, monthDetails,
    tableDisclosure(["월", "일평균 (건)", "월 합계 (건)", "관측일", "근거"], months.map((row) =>
      [labelMonth(row), decimal(row.daily_mean, 1), number(row.group_total), row.observed_days, row.evidence_id])),
    element("h3", { class: "ex-subheading" }, "월요일부터 일요일까지"),
    metrics([[labelDay(highDay) + " · 최고 일평균", tenThousands(highDay.daily_mean)],
      [labelDay(lowDay) + " · 최저 일평균", tenThousands(lowDay.daily_mean)]]),
    evidence(summary, [highDay.evidence_id, lowDay.evidence_id]),
    columnChart(days, labelDay, (row) => row.daily_mean, tenThousands, (row) => describe(weekDetails, labelDay, row),
      { emphasis: true }),
    weekDetails, scopeNote(summary, "게이트 승하차 건수 · 일평균 분모는 각 월과 요일의 관측일"));
  draw("mean");
  describe(monthDetails, labelMonth, highMonth);
  describe(weekDetails, labelDay, highDay);
}

export async function distribution(panel, summary) {
  const rows = await load("station_distribution");
  const { bins, median_daily_mean: median } = summary.distribution;
  const result = detail();
  const selectBin = (bin) => {
    const records = rows.filter((row) => row.group_total >= bin.start * row.denominator_days &&
      row.group_total < bin.end_exclusive * row.denominator_days);
    readout(result, number(bin.start) + "건 이상 " + number(bin.end_exclusive) + "건 미만",
      number(records.length) + "개 호선·역번호 조합" + (records.length ?
        " · 일평균 범위 " + decimal(records.at(-1).daily_mean, 1) + "–" + decimal(records[0].daily_mean, 1) + "건" : ""),
      summary, records.length ? [records[0].evidence_id, records.at(-1).evidence_id] : ["A09"]);
  };
  panel.replaceChildren(metrics([["일평균 승하차 중앙값", decimal(median, 1) + "건"],
    ["호선·역번호 조합", number(rows.length) + "개"]]), evidence(summary, ["A09"]),
    columnChart(bins, (bin) => bin.start / 10000 + "–" + bin.end_exclusive / 10000 + "만",
      (bin) => bin.station_count, (count) => count + "개", selectBin, { emphasis: true, showCounts: true }), result,
    tableDisclosure(["이상 (건/일)", "미만 (건/일)", "역 조합 (개)"],
      bins.map((bin) => [number(bin.start), number(bin.end_exclusive), bin.station_count])),
    scopeNote(summary, "가로축은 일평균 게이트 승하차, 세로축은 호선·역번호 조합 개수"));
  selectBin(bins.find((bin) => median >= bin.start && median < bin.end_exclusive));
}

function partition(rows, box, output) {
  if (rows.length === 1) {
    output.push({ row: rows[0], ...box });
    return;
  }
  const total = rows.reduce((sum, row) => sum + row.group_total, 0);
  let split = 1;
  let subtotal = rows[0].group_total;
  while (split < rows.length - 1 && Math.abs(subtotal + rows[split].group_total - total / 2) < Math.abs(subtotal - total / 2)) {
    subtotal += rows[split++].group_total;
  }
  const ratio = subtotal / total;
  const { x, y, width, height } = box;
  const horizontal = width >= height;
  const size = (horizontal ? width : height) * ratio;
  partition(rows.slice(0, split), horizontal ? { x, y, width: size, height } : { x, y, width, height: size }, output);
  partition(rows.slice(split), horizontal ? { x: x + size, y, width: width - size, height } :
    { x, y: y + size, width, height: height - size }, output);
}

export async function concentration(panel, summary) {
  const [rows, catalog] = await Promise.all([load("station_distribution"), load("stations")]);
  const index = new Map(catalog.map((row) => [stationKey(row), row]));
  const byKey = new Map(rows.map((row, i) => [stationKey(row), { row, i }]));
  const top = summary.distribution.top_k;
  const total = summary.annual_total;
  let k = top.at(-1).k;
  let chosen = stationKey(rows[0]);
  const result = detail();
  const caption = element("p", { class: "ex-reading" });
  const svg = svgElement("svg", { role: "img", "aria-label": "연간 승하차 비중 트리맵. 각 역의 수치는 역 선택에서 확인할 수 있습니다." });
  const wrap = element("div", { class: "tree-wrap" }, svg);
  const buttons = element("div", { class: "concentration-summary", "aria-label": "상위 역 조합 범위" });
  const picker = select("트리맵 역 조합", rows.map((row) => [stationKey(row), stationLabel(index.get(stationKey(row)))]),
    showStation, chosen);
  const tiles = new Map();

  function showStation(key) {
    tiles.get(chosen)?.classList.remove("selected");
    chosen = key;
    picker.input.value = key;
    tiles.get(key)?.classList.add("selected");
    const { row } = byKey.get(key);
    readout(result, stationLabel(index.get(key)), metrics([
      ["연간 승하차 · " + row.rank + "위", number(row.group_total) + "건"],
      ["전체 대비", percent(100 * row.group_total / row.annual_base_total)],
    ]), summary, [row.evidence_id]);
  }

  function draw() {
    const width = 1000;
    const height = width * (wrap.clientHeight / (wrap.clientWidth || 1) || .5);
    svg.setAttribute("viewBox", [0, 0, width, height].join(" "));
    const boxes = [];
    partition(rows, { x: 0, y: 0, width, height }, boxes);
    tiles.clear();
    const nodes = [];
    for (const box of boxes) {
      const { row, x, y, width: w, height: h } = box;
      const key = stationKey(row);
      const { i } = byKey.get(key);
      const station = index.get(key);
      const rect = svgElement("rect", { x, y, width: w, height: h, "data-key": key, "data-total": row.group_total,
        class: i < k ? "tree-top" : "tree-rest",
        fill: i < k ? mix(Math.sqrt(row.group_total / rows[0].group_total), 1) : (i % 2 ? "#3f3a38" : "#514b48") });
      const tooltip = svgElement("title");
      tooltip.textContent = stationLabel(station) + " · " + percent(100 * row.group_total / total);
      rect.append(tooltip);
      rect.addEventListener("click", () => showStation(key));
      tiles.set(key, rect);
      nodes.push(rect);
      if (w > 45 && h > 28 && i < k && wrap.clientWidth >= 600) {
        const text = svgElement("text", { x: x + 4, y: y + 19 });
        const name = station.station_name.split("(")[0];
        if (name.length * 15 + 8 < w) {
          text.textContent = name;
          nodes.push(text);
        }
      }
    }
    svg.replaceChildren(...nodes);
    showStation(chosen);
  }

  for (const item of top) {
    const pick = hit("상위 " + item.k + "개 · " + percent(item.share_percent), () => {
      k = item.k;
      mark(buttons, pick);
      caption.replaceChildren("상위 " + k + "개 " + number(item.group_total) + "건 (" + percent(item.share_percent) +
        ") · 나머지 " + (rows.length - k) + "개 " + number(total - item.group_total) + "건 (" +
        percent(100 * (total - item.group_total) / total) + ")", evidence(summary, [item.evidence_id]));
      draw();
    });
    pick.className = "ex-button";
    pick.append("상위 " + item.k + "개", element("strong", {}, percent(item.share_percent)));
    buttons.append(pick);
  }
  panel.replaceChildren(buttons, caption, wrap, controls(picker.field), result,
    scopeNote(summary, "게이트 연간 승하차 건수 대비 비중 · 붉은 면적은 선택한 상위 범위"));
  buttons.lastElementChild.click();
  new ResizeObserver(draw).observe(wrap);
}
