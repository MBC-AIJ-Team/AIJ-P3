import {
  controls, decimal, detail, element, options, readout, scopes, select, slot, stationKey, stationLabel, svgElement,
} from "./explore-ui.js";
import { timeline } from "./explore-playback.js";

const directions = ["승하차 합계", "승차", "하차"];

async function fetchLocal(name) {
  const response = await fetch("/__pulse_local__/" + name + ".json");
  if (!response.ok) throw Error("Local PULSE MAP HTTP " + response.status);
  return response.json();
}

function project(points) {
  const latitudes = points.map((point) => point.latitude);
  const longitudes = points.map((point) => point.longitude);
  const [south, north] = [Math.min(...latitudes), Math.max(...latitudes)];
  const [west, east] = [Math.min(...longitudes), Math.max(...longitudes)];
  const latitude = (south + north) / 2;
  const longitude = (west + east) / 2;
  const aspect = Math.cos(latitude * Math.PI / 180);
  const scale = Math.min(800 / ((east - west) * aspect), 460 / (north - south));
  return (point) => ({
    cx: 450 + (point.longitude - longitude) * aspect * scale,
    cy: 280 - (point.latitude - latitude) * scale,
  });
}

export async function pulseMap(target, summary) {
  const geometry = ["127.0.0.1", "localhost", "[::1]"].includes(location.hostname) ? await fetchLocal("geometry") : null;
  if (!geometry) {
    target.replaceChildren(element("p", { class: "ex-note" }, "공간정보가 포함된 PULSE MAP은 로컬 미리보기에서 열 수 있습니다."));
    return;
  }
  const cube = await fetchLocal("station_cube");
  if (cube?.schema_version !== "2.0") throw Error("Local station cube schema");

  const { time_slots: slots, day_counts: days } = summary;
  const stations = geometry.points.map(([line, station_code, station_name, latitude, longitude, source]) => ({
    line, station_code, station_name, latitude, longitude, source,
    bins: slots.map(() => ({ "평일": {}, "주말": {} })),
  }));
  const byKey = new Map(stations.map((station) => [stationKey(station), station]));
  for (const row of cube.rows) {
    const cell = Object.fromEntries(cube.columns.map((key, index) => [key, row[index]]));
    byKey.get(stationKey(cell)).bins[cell.slot_order - 1][cell.day_type][cell.direction] = cell;
  }
  function cells(station, scope, direction, order) {
    const groups = scope === scopes[0] ? scopes.slice(1) : [scope];
    const kinds = direction === directions[0] ? directions.slice(1) : [direction];
    return groups.flatMap((group) => kinds.map((kind) => station.bins[order - 1][group][kind]));
  }
  const sum = (rows) => rows.reduce((total, row) => total + row.group_total, 0);
  let maximum = 0;
  for (const station of stations) {
    for (const scope of scopes) {
      for (const { slot_order } of slots) {
        maximum = Math.max(maximum, sum(cells(station, scope, directions[0], slot_order)) / days[scope]);
      }
    }
  }

  const chart = svgElement("svg", { class: "pulse-map-view", viewBox: "0 0 900 560", role: "img",
    "aria-label": "행정구역·한강과 역별 게이트 이용량 버블 지도" });
  function layer(paths, className) {
    const group = svgElement("g", { class: className, "pointer-events": "none" });
    group.append(...paths.map((d) => svgElement("path", { d, "fill-rule": "evenodd" })));
    return group;
  }
  const bubbles = svgElement("g", { class: "map-bubbles" });
  chart.append(layer(geometry.boundaries, "map-boundaries"), layer(geometry.rivers, "map-river"), bubbles);
  const coordinates = project(stations);
  const marks = stations.map((station) => {
    const circle = svgElement("circle", { ...coordinates(station), "data-station": stationKey(station) });
    const title = svgElement("title");
    circle.append(title);
    circle.addEventListener("click", () => {
      picker.input.value = stationKey(station);
      render();
    });
    bubbles.append(circle);
    return { station, circle, title };
  });
  const pickLines = [scopes[0], ...new Set(stations.map(({ line }) => line))];
  const day = select("요일 유형", options(scopes), render);
  const direction = select("집계 구분", options(directions), render);
  const line = select("호선", options(pickLines), () => {
    updatePicker();
    render();
  });
  const picker = select("역 선택", [], render);
  const selected = detail();
  const total = element("p", { class: "timeline-total" });
  let order = 4;
  const time = timeline(summary, "map-slot", (value) => {
    order = value;
    render();
  }, { first: order });

  function updatePicker() {
    const previous = picker.input.value;
    picker.input.replaceChildren(...stations.filter(inScope).map((station) =>
      element("option", { value: stationKey(station) }, stationLabel(station))));
    if ([...picker.input.options].some(({ value }) => value === previous)) picker.input.value = previous;
  }
  function inScope(station) {
    return line.input.value === scopes[0] || line.input.value === station.line;
  }
  function render() {
    const scope = day.input.value;
    const kind = direction.input.value;
    const active = picker.input.value;
    const denominator = days[scope];
    let totalCount = 0;
    for (const { station, circle, title } of marks) {
      const visible = inScope(station);
      const count = sum(cells(station, scope, kind, order));
      const mean = count / denominator;
      if (visible) totalCount += count;
      circle.style.display = visible ? "" : "none";
      circle.classList.toggle("is-selected", active === stationKey(station));
      circle.setAttribute("r", 22 * Math.sqrt(mean / maximum));
      title.textContent = stationLabel(station) + " · " + decimal(mean, 1) + "건/일";
    }
    const station = byKey.get(active);
    const values = cells(station, scope, kind, order);
    const source = station.source === "GEOM" ? "서울시 역사마스터" : "전국도시철도역사정보";
    readout(selected, stationLabel(station), slot(summary, order) + " · " + kind + " " +
      decimal(sum(values) / denominator, 1) + "건/일 · 좌표 " + source, summary, values.map((cell) => cell.evidence_id));
    total.replaceChildren(element("strong", {}, decimal(totalCount / denominator, 1)),
      "건/일 · " + slot(summary, order) + " · " + line.input.value + " " + kind);
    total.dataset.count = totalCount;
    selected.dataset.count = sum(values);
  }
  target.replaceChildren(controls(day.field, line.field, direction.field, time.play), time.field, total, chart,
    element("p", { class: "ex-note" }, "공통 면적 척도 · 최대 " + decimal(maximum, 1) +
      "건/일 · 회색은 행정구역, 청회색은 한강 하천 공간정보입니다."),
    controls(picker.field), selected,
    element("p", { class: "ex-note" }, "역 좌표는 WGS84 가정의 후보 위치입니다. 한강 도형은 하천 공간정보를 단순화한 것입니다. " +
      "게이트 집계로 고유 이용자 수, 열차 위치, 이동 경로 또는 실제 혼잡도를 파악할 수 없습니다."));
  updatePicker();
  render();
}
