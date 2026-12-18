import {api} from "./api.js";
import {describeError} from "./errors.js";
import {button, el, showAlert} from "./dom.js";
import {state} from "./state.js";

export function statsPage(view) {
  const numbers = el("div", {class: "metric-grid", "aria-live": "polite"});
  const status = el("p", {class: "hint", text: "Загрузка..."});
  view.replaceChildren(el("h1", {text: "Статистика блога"}),
    el("section", {class: "panel"}, numbers, status, button("Обновить", refresh)),
  );
  let requestId = 0;

  async function refresh() {
    const seq = ++requestId;
    try {
      const data = await api("/api/posts/stats");
      if (seq !== requestId || !numbers.isConnected) return;

      const metrics = [
        ["Опубликовано", data.published_posts],
        ["Комментарии", data.total_comments],
        ["Комментариев на запись", data.avg_comments_per_post],
      ];
      if (state.user) {
        metrics.push(["Мои черновики", data.total_posts - data.published_posts]);
      }

      numbers.replaceChildren(...metrics.map(([label, value]) => el("div", {class: "metric"},
        el("strong", {text: Number(value).toLocaleString("ru-RU")}),
        el("span", {text: label}),
      )));
      status.hidden = true;
    } catch (error) {
      if (seq !== requestId || !numbers.isConnected) return;
      numbers.replaceChildren();
      status.hidden = false;
      status.textContent = "Не удалось загрузить статистику.";
      showAlert(describeError(error, "stats"));
    }
  }

  refresh();
  return {refresh, onEvent: refresh};
}
