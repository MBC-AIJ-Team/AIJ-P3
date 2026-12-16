import { button, element, slot } from "./explore-ui.js";

export function timeline(summary, id, change, { first = 1, delay = 1000 } = {}) {
  const end = summary.time_slots.length;
  const range = element("input", { id, type: "range", min: 1, max: end, step: 1, value: first });
  const time = element("span");
  const field = element("label", { class: "ex-field timeline-field" }, time, range);
  let timer;
  const play = button("재생", () => {
    if (timer !== undefined) {
      stop();
      return;
    }
    play.textContent = "정지";
    play.setAttribute("aria-pressed", "true");
    timer = setInterval(() => setOrder(Number(range.value) % end + 1), delay);
  }, { "aria-pressed": "false" });
  function stop() {
    clearInterval(timer);
    timer = undefined;
    play.textContent = "재생";
    play.setAttribute("aria-pressed", "false");
  }
  function updateLabel(order) {
    const label = slot(summary, order);
    time.textContent = "시간 구간 · " + label;
    range.setAttribute("aria-valuetext", label);
  }
  function setOrder(order) {
    range.value = order;
    updateLabel(order);
    change(order);
  }
  updateLabel(first);
  range.addEventListener("input", () => setOrder(Number(range.value)));
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) stop();
  });
  return { play, field, setOrder };
}
