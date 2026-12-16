import {
  arrowGrid, button, controls, decimal, detail, element, evidence, hit, lines, load, mark, metrics, mix, number, options,
  percent, readout, reducedMotion, scopeNote, scopes, select, shortSlot, slot, stationKey, stationLabel,
  tableDisclosure, toggles,
} from "./explore-ui.js";

export async function heatmap(panel, summary) {
  const rows = await load("line_hourly");
  const lineNames = [...new Set(rows.map((row) => row.line))];
  const measures = { mean: (row) => row.daily_mean, share: (row) => 100 * row.group_total / row.line_scope_total };
  const limits = Object.fromEntries(Object.entries(measures).map(([key, value]) =>
    [key, Math.max(...rows.map(value))]));
  let day = scopes[0];
  let unit = "mean";
  let selection = rows.filter((row) => row.day_type === day)
    .reduce((best, row) => row.daily_mean > best.daily_mean ? row : best);
  const grid = element("div", { class: "heat-grid", "aria-label": "호선별 시간대 히트맵" });
  const scroll = element("div", { class: "chart-scroll", tabindex: "0", "aria-label": "시간대 차트 가로 스크롤" }, grid);
  const legend = element("div", { class: "ex-legend" });
  const result = detail();
  arrowGrid(grid, summary.time_slots.length);
  const format = (value) => unit === "mean" ? decimal(value, 1) + "건" : percent(value);
  const color = (value) => mix(Math.sqrt(value / limits[unit]), 1, [246, 75, 60]);

  function render() {
    const visible = rows.filter((row) => row.day_type === day);
    const measure = measures[unit];
    const visibleMaximum = Math.max(...visible.map(measure));
    legend.replaceChildren(unit === "mean" ? "일평균 승하차" : "호선 내부 비중",
      ...[0, .25, .5, .75, 1].map((fraction) => element("span", {},
        element("i", { style: "background:" + color(limits[unit] * fraction) }),
        format(limits[unit] * fraction))), element("span", { class: "heat-peak-key" }, "◆ 표시 범위 최고값"));
    const nodes = [element("span", { class: "heat-head" }, "호선")];
    for (const time of summary.time_slots) {
      nodes.push(element("span", { class: "heat-head", title: time.slot }, shortSlot(time.slot)));
    }
    for (const line of lineNames) {
      const lineRows = visible.filter((row) => row.line === line);
      const peak = lineRows.reduce((best, row) => row.group_total > best.group_total ? row : best);
      nodes.push(element("span", { class: "heat-line" }, line));
      for (const row of lineRows) {
        const value = measure(row);
        const title = row.line + " · " + slot(summary, row.slot_order);
        const choose = (event) => {
          selection = row;
          mark(grid, event.currentTarget);
          readout(result, title, element("div", { class: "heat-readout" },
            element("b", { class: "feature-number" }, format(value)),
            element("p", {}, day + " " + (unit === "mean" ? "일평균 승하차" : "호선 내부 비중") + " · " +
              number(row.denominator_days) + "일 기준"),
            element("p", {}, "이 구간 합계 " + number(row.group_total) + "건 · 호선 전체 " + number(row.line_scope_total) +
              "건 · 집중 시간대 " + slot(summary, peak.slot_order) + " (" + format(measure(peak)) + ")")),
          summary, [row.evidence_id, peak.evidence_id]);
        };
        const cell = hit(title + " " + format(value), choose);
        cell.style.setProperty("--cell", color(value));
        if (value === visibleMaximum) cell.classList.add("is-heat-peak");
        cell.dataset.slot = row.slot_order;
        cell.dataset.line = line;
        nodes.push(cell);
        if (selection.line === line && selection.slot_order === row.slot_order) cell.initial = choose;
      }
    }
    grid.replaceChildren(...nodes);
    const initial = nodes.find((item) => item.initial);
    initial.initial({ currentTarget: initial });
  }
  panel.replaceChildren(controls(
    toggles("요일 유형", options(scopes), (value) => { day = value; render(); }),
    toggles("표시 단위", [["mean", "일평균 건수"], ["share", "호선 내부 비중"]], (value) => { unit = value; render(); }),
  ), legend, scroll, result, scopeNote(summary, "게이트 승하차 건수 · 색상 범위는 같은 단위의 모든 요일 유형에 공통 적용"));
  render();
}

export async function ranking(panel, summary) {
  const [rows, catalog, lineHourly] = await Promise.all([load("station_ranking"), load("stations"), load("line_hourly")]);
  const stations = new Map(catalog.map((row) => [stationKey(row), row]));
  const maximum = Math.max(...rows.map((row) => row.daily_mean));
  const groups = new Map();
  for (const row of rows) {
    const key = row.day_type + "/" + row.slot_order;
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(row);
  }
  const length = summary.time_slots.length;
  const hourlyTotals = new Map();
  for (const row of lineHourly.filter((entry) => entry.day_type === "전체")) {
    hourlyTotals.set(row.slot_order, (hourlyTotals.get(row.slot_order) ?? 0) + row.group_total);
  }
  let day = scopes[0];
  let time = [...hourlyTotals].reduce((best, row) => row[1] > best[1] ? row : best)[0];
  let axisMode = "fixed";
  let timer;
  const label = element("output", { for: "race-slot", role: "status", class: "race-time" });
  const timeInput = element("input", { type: "range", min: 1, max: length, value: time, id: "race-slot", "aria-label": "순위 시간 구간" });
  const speed = select("재생 속도", [["1400", "느리게"], ["900", "보통"], ["550", "빠르게"]],
    () => { if (timer) { stop(); start(); } }, "900");
  speed.field.classList.add("ex-speed");
  const list = element("ol", { class: "rank-list", "aria-label": "시간대 상위 역" });
  const elements = new Map();
  const note = element("p", { class: "ex-note" });
  const evidence = detail();
  const play = button("재생", () => timer ? stop() : start(), { "aria-pressed": "false", id: "race-play" });
  const axis = element("div", { class: "ex-axis race-axis" });

  function render() {
    const current = groups.get(day + "/" + time);
    const old = new Map([...list.children].map((node) => [node, node.getBoundingClientRect().top]));
    const limit = axisMode === "fixed" ? maximum : current[0].daily_mean;
    axis.dataset.mode = axisMode;
    axis.replaceChildren(element("span", {}, "0건"),
      element("strong", {}, axisMode === "fixed" ? "전체 고정 축" : "선택 구간 축"),
      element("span", {}, decimal(limit, 1) + "건"));
    label.replaceChildren(element("strong", {}, shortSlot(slot(summary, time))),
      element("span", {}, day + " · 일평균 승하차"));
    timeInput.value = time;
    timeInput.setAttribute("aria-valuetext", slot(summary, time));
    const nodes = current.map((row) => {
      const key = stationKey(row);
      if (!elements.has(key)) {
        const station = stations.get(key);
        const name = element("span", {}, station.station_name, element("small", {}, row.line + " · " + row.station_code));
        const count = element("span");
        const rank = element("strong");
        const fill = element("i");
        elements.set(key, { rank, count, fill, node: element("li", { class: "rank-row", "data-station": key },
          rank, name, element("span", { class: "bar-track", "aria-hidden": "true" }, fill), count) });
      }
      const item = elements.get(key);
      item.rank.textContent = row.rank + "위";
      item.count.textContent = decimal(row.daily_mean, 1);
      item.fill.style.width = (100 * row.daily_mean / limit) + "%";
      item.node.classList.toggle("is-leader", row.rank === 1);
      item.node.dataset.evidence = row.evidence_id;
      item.node.title = stationLabel(stations.get(key)) + " · 일평균 " + decimal(row.daily_mean, 1) + "건 · " + row.evidence_id;
      return item.node;
    });
    list.replaceChildren(...nodes);
    if (!reducedMotion.matches) {
      for (const node of nodes) {
        node.getAnimations().forEach((animation) => animation.cancel());
        if (!old.has(node)) {
          node.animate([{ opacity: .65 }, { opacity: 1 }], { duration: 190 });
          continue;
        }
        const delta = old.get(node) - node.getBoundingClientRect().top;
        if (delta) node.animate([{ transform: "translateY(" + delta + "px)" }, { transform: "translateY(0)" }],
          { duration: 300, easing: "cubic-bezier(.2,.7,.25,1)" });
      }
    }
    note.textContent = current[0].top10_boundary_tie ?
      "10번째와 11번째가 동점입니다. 호선·문자열 역번호 순으로 10개를 표시합니다." :
      "동점은 공동순위이며 표시 순서는 호선·문자열 역번호 기준입니다.";
    readout(evidence, "이 구간의 근거", "일평균 승하차 건 · " + current[0].denominator_days + "일 기준", summary,
      current.map((row) => row.evidence_id));
  }

  function step(amount) {
    time = (time - 1 + amount + length) % length + 1;
    render();
  }
  function stop() {
    clearInterval(timer);
    timer = undefined;
    play.textContent = "재생";
    play.setAttribute("aria-pressed", "false");
  }
  function start() {
    timer = setInterval(() => {
      if (time === length) { stop(); return; }
      step(1);
    }, Number(speed.input.value));
    if (time === length) { time = 1; render(); }
    play.textContent = "일시정지";
    play.setAttribute("aria-pressed", "true");
  }
  timeInput.addEventListener("input", () => { stop(); time = Number(timeInput.value); render(); });
  document.addEventListener("visibilitychange", () => { if (document.hidden) stop(); });
  const picker = controls(play, button("이전", () => { stop(); step(-1); }),
    button("다음", () => { stop(); step(1); }), element("div", { class: "ex-field race-slider" }, timeInput), speed.field);
  picker.classList.add("rank-controls");
  panel.replaceChildren(controls(toggles("요일 유형", options(scopes), (value) => { stop(); day = value; render(); }),
    toggles("막대 축 범위", [["fixed", "전체 고정 축"], ["slot", "선택 구간 축"]],
      (value) => { axisMode = value; render(); })),
    label, picker, axis, list, note, evidence, scopeNote(summary, "게이트 일평균 승하차 건수"));
  render();
}

export async function profile(panel, summary, selection) {
  const [catalog, hourly, profiles, annual] = await Promise.all(
    ["stations", "station_hourly", "station_profiles", "station_distribution"].map(load));
  const names = [...new Set(catalog.map((row) => row.line))];
  const search = element("input", { type: "search", placeholder: "역명 또는 역번호", id: "station-search" });
  const searchLabel = element("label", { class: "ex-field" }, "역 검색", search);
  const matchCount = element("p", { class: "ex-note", role: "status" });
  const filter = select("호선 필터", [["", "모든 호선"], ...options(names)], rebuild);
  const picker = select("역 선택", [], (key) => {
    if (key) selection.set(catalog.find((row) => stationKey(row) === key));
  });
  picker.input.id = "profile-station";
  const spotlight = element("div", { class: "station-spotlight" });
  const plot = element("div", { class: "profile-plot" });
  const result = detail();
  const legend = element("div", { class: "ex-legend line-legend" }, ...scopes.map((scope, index) =>
    element("span", {}, element("i", { class: ["line-solid", "line-dash", "line-dot"][index], "aria-hidden": "true" }), scope)));
  let day = scopes[0];
  const timeline = select("시간대 수치 확인", summary.time_slots.map((time) => [time.slot_order, time.slot]), show);
  const chartData = element("div");
  const selectedScope = toggles("상세 요일 유형", options(scopes), (value) => { day = value; show(); });

  function rebuild() {
    const query = search.value.trim().toLocaleLowerCase("ko-KR").replaceAll(" ", "");
    const rows = catalog.filter((row) => (!filter.input.value || row.line === filter.input.value) &&
      [row.station_name, row.station_code, ...row.observed_names].some((value) =>
        value.toLocaleLowerCase("ko-KR").replaceAll(" ", "").includes(query)));
    picker.input.replaceChildren(element("option", { value: "" }, rows.length ? "역을 선택하세요" : "검색 결과 없음"),
      ...rows.map((row) => element("option", { value: stationKey(row) }, stationLabel(row))));
    picker.input.disabled = !rows.length;
    picker.input.value = stationKey(selection.current);
    if (picker.input.selectedIndex < 0) picker.input.selectedIndex = 0;
    matchCount.textContent = "검색 결과 " + rows.length + "개 · 현재 " + stationLabel(selection.current);
  }

  function show() {
    const key = stationKey(selection.current);
    const values = hourly.filter((row) => stationKey(row) === key);
    const overall = annual.find((row) => stationKey(row) === key);
    const scopesForStation = profiles.filter((row) => stationKey(row) === key);
    const current = values.filter((row) => row.day_type === day);
    const peak = current.reduce((best, row) => row.daily_mean > best.daily_mean ? row : best);
    const selected = current.find((row) => row.slot_order === Number(timeline.input.value));
    const station = selection.current;
    spotlight.replaceChildren(element("p", { class: "station-code" }, station.line + " / 역번호 " + station.station_code),
      element("h3", {}, station.station_name), metrics([
        ["연간 승하차 건수", number(overall.group_total) + "건"],
        ["전체 일평균 승하차", decimal(overall.daily_mean, 1) + "건"],
        [day + " 최고 이용 시간대", slot(summary, peak.slot_order)],
      ]));
    readout(result, day + " · " + slot(summary, selected.slot_order), "선택 구간 " + decimal(selected.daily_mean, 1) +
      "건 · 최고 구간 " + decimal(peak.daily_mean, 1) + "건", summary, [overall.evidence_id, peak.evidence_id, selected.evidence_id]);
    const colors = ["#e84135", "#f5f5f5", "#a69e9c"];
    const dashes = ["", "9 5", "2 5"];
    plot.replaceChildren(lines(summary, scopes.map((scope, i) => ({
      values: values.filter((row) => row.day_type === scope), color: colors[i], dash: dashes[i], width: scope === day ? 3 : 1.5,
    })), Math.ceil(Math.max(...values.map((row) => row.daily_mean)) / 1000) * 1000));
    const average = scopes.map((scope) => scope + " " + decimal(scope === "전체" ? overall.daily_mean :
      scopesForStation.find((row) => row.day_type === scope).daily_mean, 1) + "건");
    chartData.replaceChildren(element("p", { class: "ex-reading", "data-profile-key": key }, average.join(" · ")),
      evidence(summary, [overall.evidence_id, ...scopesForStation.map((row) => row.evidence_id)]),
      tableDisclosure(["시간대", ...scopes, "근거"], summary.time_slots.map((item) => {
        const atTime = scopes.map((scope) => values.find((row) => row.day_type === scope && row.slot_order === item.slot_order));
        return [item.slot, ...atTime.map((row) => decimal(row.daily_mean, 1)), atTime.map((row) => row.evidence_id).join(" / ")];
      })));
  }
  search.addEventListener("input", rebuild);
  panel.replaceChildren(controls(searchLabel, filter.field, picker.field), matchCount, spotlight,
    controls(selectedScope, timeline.field), legend, plot, result, chartData,
    scopeNote(summary, "게이트 일평균 승하차 건수 · 세 요일 유형의 Y축 공유"));
  selection.subscribe(() => { rebuild(); show(); });
}

export async function directions(panel, summary, selection) {
  const network = await load("direction_hourly");
  const chart = element("div");
  const result = detail();
  let mode = "network";
  let chosen = 1;
  let stationRows;
  let stationTotals;
  const grid = element("div", { "aria-label": "시간대별 승차와 하차" });
  arrowGrid(grid, 1);
  const scope = toggles("비교 범위", [["network", "전체 역"], ["station", "선택한 역"]], (value) => {
    mode = value;
    update();
  });
  const status = element("div");
  const axis = element("div", { class: "ex-axis mirror-axis" });
  const data = element("div");
  panel.replaceChildren(controls(scope), status, chart, result, data,
    scopeNote(summary, "게이트 일평균 승차 건수 · 게이트 일평균 하차 건수 · 공통 척도"));

  async function update() {
    if (mode === "station" && !stationRows) {
      chart.hidden = true;
      result.hidden = true;
      data.hidden = true;
      status.replaceChildren(element("p", { role: "status" }, "역별 승하차를 불러오는 중입니다."));
      try {
        [stationRows, stationTotals] = await Promise.all([load("station_direction_hourly"), load("station_direction")]);
      } catch {
        if (mode === "station") status.replaceChildren(element("p", { role: "alert" }, "역별 승하차를 불러오지 못했습니다."),
          button("다시 시도", update));
        return;
      }
    }
    if (mode === "station" && !selection.current) {
      try {
        await selection.ensure();
      } catch {
        if (mode === "station") status.replaceChildren(element("p", { role: "alert" }, "역 목록을 불러오지 못했습니다."),
          button("다시 시도", update));
        return;
      }
    }
    chart.hidden = false;
    result.hidden = false;
    data.hidden = false;
    status.replaceChildren();
    const local = mode === "station";
    const key = local ? stationKey(selection.current) : "";
    const values = local ? stationRows.filter((row) => stationKey(row) === key) : network;
    const totals = local ? stationTotals.filter((row) => stationKey(row) === key) : [];
    const identity = local ? stationLabel(selection.current) : "서울교통공사 관할 전체";
    const max = Math.max(...values.map((row) => row.daily_mean));
    const annual = Object.fromEntries(["승차", "하차"].map((kind) => [kind, local ?
      totals.find((row) => row.direction === kind).group_total :
      summary.direction_totals[kind]]));
    axis.replaceChildren(element("strong", {}, "승차 ← " + number(Math.round(max)) + "건"), element("span", {}, "0건"),
      element("strong", {}, number(Math.round(max)) + "건 → 하차"));
    const records = summary.time_slots.map((time) => {
      const [enter, exit] = ["승차", "하차"].map((kind) => values.find((row) =>
        row.slot_order === time.slot_order && row.direction === kind));
      const description = "승차 " + decimal(enter.daily_mean, 1) + "건 · 하차 " + decimal(exit.daily_mean, 1) + "건";
      const cell = hit(time.slot + " " + description, () => {
        chosen = time.slot_order;
        mark(grid, cell);
        readout(result, identity + " · " + time.slot, description + " · 연간 승차 " + number(annual["승차"]) +
          "건 · 연간 하차 " + number(annual["하차"]) + "건", summary,
          [enter.evidence_id, exit.evidence_id, ...totals.map((row) => row.evidence_id)]);
      });
      cell.textContent = shortSlot(time.slot);
      const bar = (side, value) => element("span", { class: "bar-track " + side, "aria-hidden": "true" },
        element("i", { style: "width:" + 100 * value / max + "%" }));
      return { item: element("div", { class: "mirror-row" }, bar("in", enter.daily_mean), cell, bar("out", exit.daily_mean)),
        cell, row: [time.slot, decimal(enter.daily_mean, 1), decimal(exit.daily_mean, 1), enter.evidence_id + " / " + exit.evidence_id] };
    });
    grid.replaceChildren(...records.map(({ item }) => item));
    records[chosen - 1].cell.click();
    chart.dataset.scope = local ? key : "network";
    chart.replaceChildren(axis, grid);
    data.replaceChildren(tableDisclosure(["시간대", "승차 일평균", "하차 일평균", "근거"], records.map(({ row }) => row)));
  }
  selection.subscribe(() => { if (mode === "station") update(); });
  await update();
}
