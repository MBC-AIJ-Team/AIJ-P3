// Run after scripts/serve_web.py --port 8002. Uses the installed Chrome directly.
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createHash } from "node:crypto";
import fs from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { setTimeout as pause } from "node:timers/promises";

const root = process.env.PULSE_TEST_URL || "http://127.0.0.1:8002/";
const finalPreview = process.env.PULSE_FINAL_PREVIEW === "1";
const output = "outputs/pulse-v2/" + (finalPreview ? "final-preview" : "preview");
const sectionIds = ["city-clock", "heatmap", "ranking", "profile", "directions", "calendar", "monthly", "distribution",
  "concentration"];
const withMap = process.env.PULSE_TEST_MAP === "1";
if (withMap) sectionIds.splice(3, 0, "pulse-map");
const browserPath = process.env.PULSE_CHROME || "C:/Program Files/Google/Chrome/Application/chrome.exe";
const browserProfile = await fs.mkdtemp(path.join(os.tmpdir(), "pulse-explore-"));
await fs.mkdir(output, { recursive: true });

const processHandle = spawn(browserPath, [
  "--headless=new", "--remote-debugging-port=0", "--user-data-dir=" + browserProfile,
  "--disable-background-networking", "--no-first-run", "--no-default-browser-check", "about:blank",
], { windowsHide: true, stdio: "ignore" });

async function until(test, label, timeout = 12000) {
  const deadline = Date.now() + timeout;
  while (Date.now() < deadline) {
    const hit = await test();
    if (hit) return hit;
    await pause(85);
  }
  throw Error("Timed out: " + label);
}

let ws;
const pending = new Map();
const failures = [];
let expectedFailure = false;
let sequence = 0;

function cdp(method, params = {}) {
  const id = ++sequence;
  return new Promise((resolve, reject) => {
    pending.set(id, { resolve, reject });
    ws.send(JSON.stringify({ id, method, params }));
  });
}

async function evaluate(fn, ...args) {
  const expression = "(" + fn.toString() + ")(..." + JSON.stringify(args) + ")";
  const reply = await cdp("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });
  if (reply.exceptionDetails) throw Error(reply.exceptionDetails.exception?.description || reply.exceptionDetails.text);
  return reply.result.value;
}

async function loadSection(id) {
  await evaluate((name) => document.getElementById(name).scrollIntoView(), id);
  await until(() => evaluate((name) => document.querySelector('[data-panel="' + name + '"]').dataset.ready === "true",
    id), id);
}

async function capture(name, selector) {
  const rect = await evaluate((target) => {
    const box = document.querySelector(target).getBoundingClientRect();
    const x = Math.max(0, Math.floor(box.left - 12));
    const right = Math.min(innerWidth, Math.ceil(box.right + 12));
    return { x, y: Math.floor(box.top + scrollY), width: right - x, height: Math.ceil(box.height) };
  }, selector);
  await screenshot(name, rect);
}

async function viewport(width, height, mobile = false) {
  await cdp("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: 1, mobile });
  await cdp("Emulation.setTouchEmulationEnabled", { enabled: mobile });
}

async function screenshot(name, rect) {
  const response = await cdp("Page.captureScreenshot", { format: "png", captureBeyondViewport: true, fromSurface: true,
    clip: { ...rect, scale: 1 } });
  await fs.writeFile(path.join(output, name + ".png"), Buffer.from(response.data, "base64"));
}

try {
  const port = await until(async () => (await fs.readFile(path.join(browserProfile, "DevToolsActivePort"), "utf8")
    .catch(() => "")).split(/\r?\n/)[0], "Chrome DevTools");
  const tabs = await (await fetch("http://127.0.0.1:" + port + "/json/list")).json();
  ws = new WebSocket(tabs.find((tab) => tab.type === "page").webSocketDebuggerUrl);
  await new Promise((resolve, reject) => { ws.addEventListener("open", resolve); ws.addEventListener("error", reject); });
  ws.addEventListener("message", ({ data }) => {
    const msg = JSON.parse(data);
    if (msg.id) {
      const reply = pending.get(msg.id);
      if (msg.error) reply.reject(Error(msg.error.message)); else reply.resolve(msg.result);
      pending.delete(msg.id);
    }
    if (msg.method === "Runtime.exceptionThrown") failures.push(msg.params.exceptionDetails);
    if (msg.method === "Runtime.consoleAPICalled" && msg.params.type === "warning") {
      console.log("Browser warning:", ...msg.params.args.map((arg) => arg.value));
    }
    if (msg.method === "Runtime.consoleAPICalled" && msg.params.type === "error") failures.push(msg.params);
    if (msg.method === "Network.responseReceived" && msg.params.response.status >= 400 &&
        !(expectedFailure && msg.params.response.url.endsWith("/line_hourly.json"))) failures.push(msg.params.response);
    if (msg.method === "Network.loadingFailed" && !msg.params.canceled &&
        !(expectedFailure && msg.params.blockedReason === "inspector")) failures.push(msg.params);
  });
  for (const domain of ["Runtime", "Page", "Network"]) await cdp(domain + ".enable");
  await viewport(1920, 1080);
  await cdp("Page.navigate", { url: root + "explore.html" });
  await until(() => evaluate(() => Boolean(document.querySelector(".explore-annual"))), "hero");
  const initial = await evaluate(() => performance.getEntriesByType("resource").map((r) => r.name)
    .filter((url) => url.includes("/data/explorer/")).map((url) => url.split("/").at(-1)).sort());
  assert.deepEqual(initial, ["explorer_summary.json", "line_hourly.json"]);
  assert.ok(await evaluate(() => performance.getEntriesByType("resource").every(({ name }) =>
    !name.includes("/__pulse_local__/") && !name.endsWith("/explore-map.js") && !name.endsWith("/explore-clock.js"))),
    "new panels stay lazy");
  for (const name of await fs.readdir("web/data/explorer")) {
    const sha = (bytes) => createHash("sha256").update(bytes).digest("hex");
    const analysis = sha(await fs.readFile("data/analysis/pulse-v2/json/" + name));
    const served = await fetch(root + "data/explorer/" + name);
    assert.equal(served.status, 200);
    assert.equal(sha(Buffer.from(await served.arrayBuffer())), analysis, name);
  }
  console.log("PASS: 13 HTTP JSON hashes and metadata-only first load");

  for (const id of sectionIds) await loadSection(id);
  for (const [id, value] of [["weekday", "1.83배"], ["calendar", "−71.56%"], ["concentration", "13.74%"]]) {
    await evaluate((name) => document.getElementById("break-" + name).scrollIntoView(), id);
    await until(() => evaluate((name) => document.querySelector('[data-break="' + name + '"]').dataset.ready, id),
      "data break " + id);
    assert.equal(await evaluate((name) => document.querySelector("#break-" + name + " .break-value").textContent, id), value);
  }
  for (const id of ["time", "place", "days", "balance"]) {
    await evaluate((name) => document.querySelector('.chapter-nav a[href="#' + name + '"]').click(), id);
    await until(() => evaluate((name) => location.hash === "#" + name &&
      document.querySelector('.chapter-nav a[aria-current="location"]')?.hash === "#" + name, id), "chapter " + id);
  }
  console.log("PASS: three data breaks and four chapter links with current location");
  const cityTotals = {};
  const cube = JSON.parse(await fs.readFile("data/analysis/pulse-v2/json/station_cube.json", "utf8"));
  for (const row of cube.rows) {
    const cell = Object.fromEntries(cube.columns.map((name, index) => [name, row[index]]));
    for (const day of ["전체", cell.day_type]) {
      for (const line of ["전체", cell.line]) {
        const key = day + "/" + line;
        const slots = cityTotals[key] ??= Array(20).fill(0);
        slots[cell.slot_order - 1] += cell.group_total;
      }
    }
  }
  const city = await evaluate(async (expected) => {
    const clock = document.querySelector("#city-clock");
    const route = clock.querySelector("select");
    const range = clock.querySelector("input");
    const detail = clock.querySelector(".ex-detail");
    const play = clock.querySelector("button[aria-pressed]:not([data-choice])");
    const bars = [...clock.querySelectorAll(".clock-bars line")];
    const dayCounts = { "전체": 365, "평일": 261, "주말": 104 };
    const maximum = Math.max(...Object.entries(expected).flatMap(([key, values]) =>
      values.map((total) => total / dayCounts[key.split("/")[0]])));
    const format = (value) => value.toLocaleString("ko-KR", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
    const event = (field, value, kind) => {
      field.value = value;
      field.dispatchEvent(new Event(kind, { bubbles: true }));
    };
    let verified = 0;
    let firstAngle;
    for (const [key, totals] of Object.entries(expected)) {
      const [day, line] = key.split("/");
      clock.querySelector('[data-choice="' + day + '"]').click();
      event(route, line, "change");
      const peak = totals.indexOf(Math.max(...totals));
      for (const [index, total] of totals.entries()) {
        event(range, index + 1, "input");
        const bar = bars[index];
        const x = Number(bar.getAttribute("x1"));
        const y = Number(bar.getAttribute("y1"));
        const angle = Math.atan2(y - 250, x - 250);
        firstAngle ??= angle;
        const intended = firstAngle + index * Math.PI / 10;
        const distance = Math.hypot(x - Number(bar.getAttribute("x2")), y - Number(bar.getAttribute("y2")));
        if (Number(detail.dataset.count) !== total || Number(detail.dataset.peak) !== peak + 1 ||
            !detail.textContent.includes(format(total / dayCounts[day]) + "건/일") ||
            !bar.classList.contains("is-selected") || !bars[peak].classList.contains("is-peak") ||
            Math.abs(Math.sin(angle) - Math.sin(intended)) > 1e-9 ||
            Math.abs(Math.cos(angle) - Math.cos(intended)) > 1e-9 ||
            Math.abs(distance - 137 * (total / dayCounts[day]) / maximum) > 1e-9) throw Error("Clock state " + key + "/" + index);
        verified++;
      }
    }
    if (range.getAttribute("aria-valuetext") !== "24시이후") throw Error("Clock late aggregate label");
    play.click();
    await new Promise((resolve) => setTimeout(resolve, 1020));
    play.click();
    if (range.value !== "1" || range.getAttribute("aria-valuetext") !== "06시이전" ||
        play.getAttribute("aria-pressed") !== "false") throw Error("Clock playback and early aggregate label");
    clock.querySelectorAll(".clock-hits line")[3].dispatchEvent(new MouseEvent("click"));
    if (range.value !== "4") throw Error("Clock bar selection");
    return verified;
  }, cityTotals);
  assert.equal(city, 540);
  console.log("PASS: clock 540 time/filter states from the station cube, peak, fixed scale, selection and playback");
  if (withMap) {
    const mapStates = await evaluate(async () => {
      const read = (name) => fetch("/__pulse_local__/" + name + ".json").then((response) => response.json());
      const [geometry, cube] = await Promise.all([read("geometry"), read("station_cube")]);
      const map = document.querySelector("#pulse-map");
      const [day, line, direction, station] = map.querySelectorAll("select");
      const range = map.querySelector("input");
      const select = (field, value, type = "change") => {
        field.value = value;
        field.dispatchEvent(new Event(type, { bubbles: true }));
      };
      const rows = cube.rows.map((row) => Object.fromEntries(cube.columns.map((column, i) => [column, row[i]])));
      const marks = [...map.querySelectorAll("circle")];
      if (geometry.points.length !== 273 || marks.length !== 273 ||
          map.querySelectorAll(".map-boundaries path").length !== 55 || map.querySelectorAll(".map-river path").length !== 1 ||
          line.options.length !== 9 || station.options.length !== 273 || range.max !== "20") {
        throw Error("Map coverage and controls");
      }
      let checked = 0;
      let scale;
      for (const [scope, days] of [["전체", 365], ["평일", 261], ["주말", 104]]) {
        select(day, scope);
        for (const kind of ["승하차 합계", "승차", "하차"]) {
          select(direction, kind);
          for (const [route, time] of [["전체", 1], ["전체", 4], ["2호선", 14], ["8호선", 20]]) {
            select(line, route);
            select(range, time, "input");
            const expected = new Map();
            for (const cell of rows) {
              if (cell.slot_order !== time || (scope !== "전체" && cell.day_type !== scope) ||
                  (route !== "전체" && cell.line !== route) || (kind !== "승하차 합계" && cell.direction !== kind)) continue;
              const key = cell.line + "/" + cell.station_code;
              expected.set(key, (expected.get(key) || 0) + cell.group_total);
            }
            if (Number(map.querySelector(".timeline-total").dataset.count) !==
                [...expected.values()].reduce((sum, count) => sum + count, 0) ||
                Number(map.querySelector(".ex-detail").dataset.count) !== expected.get(station.value)) {
              throw Error("Map aggregate or station detail");
            }
            for (const mark of marks) {
              const count = expected.get(mark.dataset.station);
              if ((mark.style.display !== "none") !== (count !== undefined)) throw Error("Map line filter");
              if (!count) continue;
              const ratio = Number(mark.getAttribute("r")) ** 2 / (count / days);
              scale ??= ratio;
              if (Math.abs(ratio - scale) > 1e-12) throw Error("Map area scale");
            }
            checked++;
          }
        }
      }
      const last = marks.findLast((mark) => mark.style.display !== "none");
      last.dispatchEvent(new MouseEvent("click"));
      if (station.value !== last.dataset.station) throw Error("Map click selection");
      const play = map.querySelector("button");
      play.click();
      await new Promise((resolve) => setTimeout(resolve, 1150));
      play.click();
      if (range.value !== "1" || play.getAttribute("aria-pressed") !== "false") throw Error("Map playback");
      return checked;
    });
    assert.equal(mapStates, 36);
    console.log("PASS: map routes, directions, exact station counts, common bubble area and playback (36 states)");
  } else {
    await loadSection("pulse-map");
    assert.ok(await evaluate(() => document.querySelector('#pulse-map [data-panel]').textContent.includes("로컬 미리보기")));
    if (process.env.PULSE_TEST_PUBLIC === "1") {
      await evaluate(() => document.querySelector('#pulse-map [data-panel] a[href="#profile"]').click());
      await until(() => evaluate(() => location.hash === "#profile"), "public station profile replacement");
      await loadSection("profile");
    }
    console.log("PASS: PULSE MAP unavailable message with the default server");
  }
  const explorerChecks = await evaluate(async () => {
    const read = async (name) => {
      const { columns, rows } = await (await fetch("./data/explorer/" + name + ".json")).json();
      return rows.map((row) => Object.fromEntries(columns.map((key, i) => [key, row[i]])));
    };
    const ok = (value, message) => { if (!value) throw Error(message); };
    const num = (value, precision) => value.toLocaleString("ko-KR", {
      minimumFractionDigits: precision, maximumFractionDigits: precision,
    });
    const all = (selector) => [...document.querySelectorAll(selector)];
    const choice = (id, key) => document.querySelector("#" + id + " [data-choice='" + key + "']");
    const input = (field, value, event = "input") => {
      field.value = value;
      field.dispatchEvent(new Event(event, { bubbles: true }));
    };
    const summary = await (await fetch("./data/explorer/explorer_summary.json")).json();
    ok(document.querySelector(".explore-annual").textContent === num(summary.annual_total, 0), "annual");
    ok(all(".hero-mini polyline").length === 8, "hero series");
    const heat = await read("line_hourly");
    const rank = await read("station_ranking");
    const race = document.querySelector("#race-slot");
    const racePlay = document.querySelector("#race-play");
    const groups = ["전체", "평일", "주말"];
    for (const scope of groups) {
      choice("heatmap", scope).click();
      for (const mode of ["mean", "share"]) {
        choice("heatmap", mode).click();
        const entries = heat.filter((row) => row.day_type === scope);
        const active = all(".heat-grid button");
        ok(active.length === entries.length && active.length === 160, "heatmap dimensions");
        for (const row of entries) {
          const cell = active.find((item) => item.dataset.slot == row.slot_order && item.dataset.line === row.line);
          const expected = mode === "mean" ? num(row.daily_mean, 1) + "건" : num(100 * row.group_total / row.line_scope_total, 2) + "%";
          ok(cell?.getAttribute("aria-label").endsWith(expected), "heatmap rendered count/share");
        }
        active[19].click();
        ok(document.querySelector("#heatmap .ex-detail a").textContent.includes(entries[19].evidence_id), "heatmap evidence");
      }
      choice("ranking", scope).click();
      for (const time of summary.time_slots) {
        input(race, time.slot_order);
        const expected = rank.filter((row) => row.day_type === scope && row.slot_order === time.slot_order);
        const current = all(".rank-row");
        ok(current.length === 10 && current.every((node, i) => node.dataset.evidence === expected[i].evidence_id &&
          node.dataset.station === expected[i].line + "/" + expected[i].station_code &&
          node.lastElementChild.textContent === num(expected[i].daily_mean, 1)), "ranking evidence, keys, order and count");
      }
    }
    input(race, 1);
    const raceButtons = all(".rank-controls button");
    raceButtons.find((item) => item.textContent === "다음").click();
    ok(race.value === "2", "ranking next");
    raceButtons.find((item) => item.textContent === "이전").click();
    ok(race.value === "1", "ranking previous");
    racePlay.click();
    await new Promise((resolve) => setTimeout(resolve, 1100));
    ok(Number(race.value) > 1, "explicit ranking playback");
    racePlay.click();
    ok(racePlay.getAttribute("aria-pressed") === "false", "ranking pause");
    const picker = document.querySelector("#profile-station");
    const defaultKey = picker.value;
    const [stations, stationHourly, stationDirection] = await Promise.all(["stations", "station_hourly",
      "station_direction_hourly"].map(read));
    const anyKey = (row) => row.line + "/" + row.station_code;
    ok(picker.options.length === 274 && stations.length === 273, "station catalog in UI");
    const annual = await read("station_distribution");
    ok(defaultKey === anyKey(annual[0]), "default top station");
    ok(stations.every((row) => stationHourly.filter((item) => anyKey(item) === anyKey(row)).length === 60 &&
      stationDirection.filter((item) => anyKey(item) === anyKey(row)).length === 40), "every station has linked data");
    input(document.querySelector("#station-search"), "서울역");
    ok(picker.options.length > 1 && picker.options.length < 274, "station search short list");
    input(document.querySelector("#profile select"), "1호선", "change");
    ok([...picker.options].slice(1).every((option) => option.value.startsWith("1호선/")), "station line filter");
    const stationKey = picker.options[1].value;
    input(picker, stationKey, "change");
    choice("directions", "station").click();
    await new Promise((resolve) => {
      const interval = setInterval(() => {
        if (document.querySelector("#directions [data-scope]")?.dataset.scope === stationKey) {
          clearInterval(interval);
          resolve();
        }
      }, 35);
      setTimeout(() => { clearInterval(interval); resolve(); }, 4000);
    });
    ok(document.querySelector("#directions [data-scope]")?.dataset.scope === stationKey, "direction selection linked");
    ok(all(".mirror-row").length === 20, "direction slots");
    ok(all("#profile .explore-svg polyline").length === 3, "profile shared graph");
    const days = await read("daily_calendar");
    ok(all(".cal-cells button").map((item) => item.dataset.date).join() === days.map((row) => row.date).join(),
      "calendar exact dates");
    choice("calendar", "delta").click();
    all(".cal-cells button").find((item) => item.dataset.date === "2025-01-29").click();
    ok(document.querySelector("#calendar .ex-detail").textContent.includes("−71.56%".replace("−", "-")), "calendar deviation");
    ok(document.querySelector("#calendar .ex-detail").textContent.includes("52일"), "calendar peer count");
    const month = document.querySelector("#monthly");
    ok(all("#monthly [data-unit] .column-item").length === 12 && all("#monthly .column-chart .column-item").length === 19,
      "months and weekdays");
    ok(["946.0", "771.2", "1,019.0", "556.6"].every((value) => month.textContent.includes(value)), "published findings");
    choice("monthly", "total").click();
    ok(Boolean(month.querySelector("[data-unit='total']")), "monthly total toggle");
    const bins = summary.distribution.bins;
    ok(bins.reduce((sum, bin) => sum + bin.station_count, 0) === 273, "histogram bin sum");
    ok(all("#distribution .column-item button").every((item, i) => item.getAttribute("aria-label")
      .endsWith(bins[i].station_count + "개")), "histogram rendered bins");
    const tiles = all("#concentration rect");
    const areas = tiles.map((tile) => Number(tile.getAttribute("width")) * Number(tile.getAttribute("height")));
    const sumArea = areas.reduce((sum, area) => sum + area, 0);
    ok(tiles.length === 273 && tiles.every((tile, i) => Math.abs(areas[i] / sumArea -
      Number(tile.dataset.total) / summary.annual_total) < 1e-11), "treemap actual area shares");
    ok(["13.74%", "23.20%"].every((part) => document.querySelector("#concentration").textContent.includes(part)), "top shares");
    return { heatmapStates: 6, rankingStates: 60, stationLinks: stations.length, days: days.length, treemapTiles: tiles.length };
  });
  console.log("PASS: explorer data and interactions", explorerChecks);

  for (const [width, height] of [[1920, 1080], [1366, 768], [768, 1024], [390, 844], [360, 800]]) {
    await viewport(width, height, width < 600);
    await pause(230);
    const layout = await evaluate(() => ({
      viewport: innerWidth, document: document.documentElement.scrollWidth,
      panels: [...document.querySelectorAll(".explore-section, .data-break, .chapter-nav")]
        .filter((item) => item.scrollWidth > item.clientWidth + 2)
        .map((item) => item.id),
    }));
    assert.equal(layout.viewport, width);
    assert.ok(layout.document <= width, "Page overflow " + width + ": " + layout.document);
    assert.deepEqual(layout.panels, [], "Section overflow " + width);
  }
  assert.ok(await evaluate(() => {
    const bars = [...document.querySelectorAll(".clock-bars line")];
    const first = getComputedStyle(bars[0]);
    const last = getComputedStyle(bars.at(-1));
    return first.animationName === "clock-grow" && first.animationDelay === "0s" && parseFloat(last.animationDelay) > 0;
  }), "staggered clock entrance animation");
  await cdp("Emulation.setEmulatedMedia", { features: [{ name: "prefers-reduced-motion", value: "reduce" }] });
  assert.ok(await evaluate(() => getComputedStyle(document.querySelector(".bar-track i")).transitionDuration === "0s"));
  assert.ok(await evaluate(() => ["#city-clock .clock-bars line", ".hero-mini polyline"].every((selector) =>
    getComputedStyle(document.querySelector(selector)).animationName === "none")));
  for (const id of withMap ? ["clock-slot", "map-slot"] : ["clock-slot"]) {
    const value = await evaluate((name) => {
      const slider = document.getElementById(name);
      slider.focus();
      return Number(slider.value);
    }, id);
    await cdp("Input.dispatchKeyEvent", { type: "rawKeyDown", key: "ArrowRight", code: "ArrowRight", windowsVirtualKeyCode: 39 });
    await cdp("Input.dispatchKeyEvent", { type: "keyUp", key: "ArrowRight", code: "ArrowRight", windowsVirtualKeyCode: 39 });
    assert.equal(await evaluate((name) => Number(document.getElementById(name).value), id), value + 1);
  }
  await evaluate(() => {
    document.querySelector("#heatmap").scrollIntoView();
    document.querySelector(".heat-grid button").focus();
  });
  await cdp("Input.dispatchKeyEvent", { type: "rawKeyDown", key: "ArrowRight", code: "ArrowRight", windowsVirtualKeyCode: 39 });
  await cdp("Input.dispatchKeyEvent", { type: "keyUp", key: "ArrowRight", code: "ArrowRight", windowsVirtualKeyCode: 39 });
  assert.equal(await evaluate(() => document.activeElement.dataset.slot), "2");
  await cdp("Input.dispatchKeyEvent", { type: "keyDown", key: " ", code: "Space", text: " ", windowsVirtualKeyCode: 32 });
  await cdp("Input.dispatchKeyEvent", { type: "keyUp", key: " ", code: "Space", windowsVirtualKeyCode: 32 });
  assert.equal(await evaluate(() => document.querySelector(".heat-grid button[aria-pressed=true]").dataset.slot), "2");
  const point = await evaluate(() => {
    const target = document.querySelector(".heat-grid button[data-slot='3']");
    target.scrollIntoView({ block: "center", inline: "center" });
    const rect = target.getBoundingClientRect();
    return { x: rect.left + rect.width / 2, y: rect.top + rect.height / 2 };
  });
  await cdp("Input.dispatchTouchEvent", { type: "touchStart", touchPoints: [point] });
  await cdp("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] });
  await until(() => evaluate(() => document.querySelector(".heat-grid button[aria-pressed=true]").dataset.slot === "3"), "touch cell");
  console.log("PASS: five viewport widths, keyboard, emulated touch and reduced motion");

  if (process.env.PULSE_SKIP_CAPTURES !== "1") {
    await viewport(1920, 1080);
    await cdp("Page.navigate", { url: root + "explore.html" });
    await until(() => evaluate(() => Boolean(document.querySelector(".explore-annual"))), "capture hero");
    for (const id of sectionIds) await loadSection(id);
    const breaks = ["weekday", "calendar", "concentration"];
    for (const id of breaks) {
      await evaluate((name) => document.getElementById("break-" + name).scrollIntoView(), id);
      await until(() => evaluate((name) => document.querySelector('[data-break="' + name + '"]').dataset.ready, id),
        "capture break " + id);
    }
    await evaluate(async () => {
      await document.fonts.ready;
      window.scrollTo(0, 0);
    });
    await pause(250);
    const fullSize = () => evaluate(() => ({ x: 0, y: 0, width: innerWidth, height: document.documentElement.scrollHeight }));
    await screenshot("EXPLORE_DESKTOP_1920", await fullSize());
    for (const id of sectionIds) await capture(id.toUpperCase(), "#" + id);
    if (finalPreview) {
      await capture("HERO", ".explore-hero");
      for (const id of breaks) await capture("DATA_BREAK_" + id.toUpperCase(), "#break-" + id);
      if (withMap) {
        for (const [name, scope, order] of [["MORNING", "전체", 4], ["EVENING", "평일", 14], ["WEEKEND", "주말", 9]]) {
          await evaluate((day, slot) => {
            const [select] = document.querySelectorAll("#pulse-map select");
            select.value = day;
            select.dispatchEvent(new Event("change", { bubbles: true }));
            const input = document.getElementById("map-slot");
            input.value = slot;
            input.dispatchEvent(new Event("input", { bubbles: true }));
          }, scope, order);
          await capture("PULSE_MAP_" + name, "#pulse-map");
        }
      }
      const overall = cityTotals["전체/전체"];
      const peakSlot = overall.indexOf(Math.max(...overall)) + 1;
      for (const [name, day, line, order] of [["ALL_PEAK", "전체", "전체", peakSlot], ["WEEKEND_LATE", "주말", "2호선", 20]]) {
        await evaluate((day, line, order) => {
          const clock = document.getElementById("city-clock");
          clock.querySelector('[data-choice="' + day + '"]').click();
          const select = clock.querySelector("select");
          select.value = line;
          select.dispatchEvent(new Event("change", { bubbles: true }));
          const input = document.getElementById("clock-slot");
          input.value = order;
          input.dispatchEvent(new Event("input", { bubbles: true }));
        }, day, line, order);
        await capture("CITY_CLOCK_" + name, "#city-clock");
      }
      await evaluate(() => {
        const input = document.getElementById("race-slot");
        input.value = 4;
        input.dispatchEvent(new Event("input", { bubbles: true }));
        document.getElementById("race-play").click();
      });
      await until(() => evaluate(() => Number(document.getElementById("race-slot").value) > 4), "ranking capture playback");
      await capture("RANKING_PLAYING", "#ranking");
      await evaluate(() => document.getElementById("race-play").click());
      await capture("RANKING_PAUSED", "#ranking");
      await cdp("Page.navigate", { url: root + "explore.html" });
      await until(() => evaluate(() => Boolean(document.querySelector(".explore-annual"))), "mobile capture hero");
      for (const id of sectionIds) await loadSection(id);
      for (const id of breaks) {
        await evaluate((name) => document.getElementById("break-" + name).scrollIntoView(), id);
        await until(() => evaluate((name) => document.querySelector('[data-break="' + name + '"]').dataset.ready, id),
          "mobile capture break " + id);
      }
    }
    await viewport(390, 844, true);
    await evaluate(() => window.scrollTo(0, 0));
    await pause(250);
    await screenshot("EXPLORE_MOBILE_390", await fullSize());
    console.log("PASS: PNG captures");
  }

  await cdp("Page.navigate", { url: root + "index.html" });
  await until(() => evaluate(() => Boolean(document.querySelector(".masthead a[href='./explore.html']"))), "STORY navigation");
  await evaluate(() => document.querySelector(".masthead a[href='./explore.html']").click());
  await until(() => evaluate(() => location.pathname.endsWith("/explore.html") && Boolean(document.querySelector(".explore-annual"))), "STORY to EXPLORE");
  await evaluate(() => document.querySelector(".masthead a[href='./index.html']").click());
  await until(() => evaluate(() => location.pathname.endsWith("/index.html") && Boolean(document.querySelector("#journal"))), "EXPLORE to STORY");
  for (const [id, chapter] of withMap ? [["pulse-map", "place"], ["city-clock", "time"]] : [["city-clock", "time"]]) {
    await cdp("Page.navigate", { url: root + "explore.html#" + id });
    await until(() => evaluate((name) => document.querySelector('[data-panel="' + name + '"]')?.dataset.ready, id), id + " ready");
    await pause(450);
    const link = await evaluate((name) => ({
      active: document.querySelector('.chapter-nav a[aria-current="location"]')?.hash,
      top: document.getElementById(name).getBoundingClientRect().top,
    }), id);
    assert.equal(link.active, "#" + chapter, id + " chapter");
    assert.ok(link.top >= 0 && link.top <= 100, id + " anchor position");
    await cdp("Page.navigate", { url: root + "index.html" });
  }
  console.log("PASS: STORY and EXPLORE links, direct links and current chapter in a fresh navigation");

  await viewport(1366, 768);
  await cdp("Page.navigate", { url: root + "index.html" });
  await until(() => evaluate(() => document.querySelector("#time-slot")?.max === "19"), "story slider");
  await cdp("Input.dispatchMouseEvent", { type: "mousePressed", x: 10, y: 100, button: "left", clickCount: 1 });
  await cdp("Input.dispatchMouseEvent", { type: "mouseReleased", x: 10, y: 100, button: "left", clickCount: 1 });
  const story = await evaluate(async () => {
    const { tables } = await (await fetch("./data/pulse_2025.json")).json();
    const slider = document.querySelector("#time-slot");
    const radios = [...document.querySelectorAll("input[name='day-type']")];
    let verified = 0;
    for (const radio of radios) {
      radio.click();
      const rows = radio.value === "전체" ? tables.hourly : tables.day_type.filter((row) => row.day_type === radio.value);
      for (let i = 0; i < rows.length; i++) {
        slider.value = i;
        slider.dispatchEvent(new Event("input", { bubbles: true }));
        const expected = rows[i].daily_mean.toLocaleString("ko-KR", { maximumFractionDigits: 0 });
        const rendered = document.querySelector("#selected-value").textContent;
        if (!rendered.includes(expected)) throw Error("STORY value " + rendered + " expected " + expected);
        verified++;
      }
    }
    const pdf = [...document.querySelectorAll(".journal-links a")];
    const video = document.querySelector("video");
    const response = await fetch(pdf[0].href, { method: "HEAD" });
    let film = null;
    if (video) {
      const partial = await fetch(video.currentSrc || video.querySelector("source").src, { headers: { Range: "bytes=0-63" } });
      video.scrollIntoView({ block: "center" });
      await video.play();
      const deadline = performance.now() + 5000;
      while (video.currentTime === 0 && performance.now() < deadline) {
        await new Promise((resolve) => setTimeout(resolve, 75));
      }
      const played = video.currentTime > 0 && !video.paused;
      video.pause();
      video.currentTime = 29;
      film = { duration: video.duration, range: partial.status, played, seek: video.currentTime };
    }
    return { verified, pdf: response.ok && response.headers.get("content-type") === "application/pdf",
      download: pdf[0].target === "_blank" && pdf[0].href === pdf[1].href ? pdf[1].download : "",
      film, link: document.querySelector(".masthead a[href='./explore.html']") !== null,
      cover: document.querySelector("#journal-cover").naturalWidth > 0 };
  });
  const journal = process.env.PULSE_TEST_JOURNAL || "PULSE_JOURNAL.pdf";
  const publicCandidate = process.env.PULSE_TEST_PUBLIC === "1";
  assert.deepEqual(story, { verified: 60, pdf: true, download: journal,
    film: publicCandidate ? null : { duration: 60, range: 206, played: true, seek: 29 }, link: true, cover: true });
  const downloads = path.join(browserProfile, "downloads");
  await cdp("Browser.setDownloadBehavior", { behavior: "allow", downloadPath: downloads });
  const approvedPdf = await fs.readFile(path.join(process.env.PULSE_TEST_WEB || "web", "assets", "journal", journal));
  if (process.env.PULSE_TEST_JOURNAL) {
    await viewport(390, 844, true);
    assert.ok(await evaluate(() => document.querySelector(".media-status").textContent.includes("16페이지")));
    const openUrl = await evaluate(() => {
      const link = document.querySelector(".journal-links a[target='_blank']");
      link.scrollIntoView();
      link.click();
      return link.href;
    });
    const pdfTab = await until(async () => (await (await fetch("http://127.0.0.1:" + port + "/json/list")).json())
      .find((target) => target.type === "page" && target.url === openUrl), "PDF opened in a new tab");
    await cdp("Target.closeTarget", { targetId: pdfTab.id });
    await cdp("Page.bringToFront");
  }
  await evaluate(() => {
    const link = document.querySelector(".journal-links a[download]");
    link.scrollIntoView();
    link.click();
  });
  const downloaded = await until(async () => {
    const bytes = await fs.readFile(path.join(downloads, journal)).catch(() => null);
    return bytes?.length === approvedPdf.length ? bytes : null;
  }, "PDF download");
  assert.ok(downloaded.equals(approvedPdf), "Downloaded PDF matches original");
  assert.deepEqual(failures, [], "Normal console and HTTP log");
  console.log("PASS: STORY 60 states, PDF and actual download, cover, clean console and HTTP" +
    (publicCandidate ? ", no video asset" : ", video playback and seek"));

  expectedFailure = true;
  await cdp("Network.setCacheDisabled", { cacheDisabled: true });
  await cdp("Network.setBlockedURLs", { urls: [root + "data/explorer/line_hourly.json"] });
  await cdp("Page.navigate", { url: root + "explore.html" });
  await until(() => evaluate(() => Boolean(document.querySelector("#explore-intro [role='alert']"))), "data error notice");
  await cdp("Network.setBlockedURLs", { urls: [] });
  await evaluate(() => document.querySelector("#explore-intro button").click());
  await until(() => evaluate(() => Boolean(document.querySelector(".explore-annual"))), "data retry success");
  if (withMap) {
    await cdp("Network.setBlockedURLs", { urls: [root + "__pulse_local__/geometry.json"] });
    await viewport(1366, 768);
    await cdp("Page.navigate", { url: root + "explore.html?map-retry#pulse-map" });
    await until(() => evaluate(() => Boolean(document.querySelector(".explore-annual"))), "map retry page");
    await evaluate(() => document.getElementById("pulse-map").scrollIntoView({ behavior: "instant", block: "center" }));
    await until(() => evaluate(() => Boolean(document.querySelector('#pulse-map [role="alert"]'))), "map error notice");
    await cdp("Network.setBlockedURLs", { urls: [] });
    await evaluate(() => document.querySelector("#pulse-map .ex-error button").click());
    await until(() => evaluate(() => document.querySelector('[data-panel="pulse-map"]').dataset.ready), "map retry success");
  }
  console.log("PASS: forced JSON failure message and successful retry");
} finally {
  if (ws?.readyState === WebSocket.OPEN) await Promise.race([cdp("Browser.close").catch(() => {}), pause(500)]);
  ws?.close();
  if (processHandle.exitCode === null) processHandle.kill();
  await pause(400);
  await fs.rm(browserProfile, { recursive: true, force: true, maxRetries: 4, retryDelay: 150 });
}
