import {button, el, field} from "./dom.js";
import {state} from "./state.js";

export function filters(onChange) {
  if (!state.user && state.query.scope !== "all") {
    state.query.scope = "all";
    state.query.offset = 0;
  }
  const q = el("input", {
    type: "search",
    placeholder: "Поиск по заголовку",
    value: state.query.q,
  });
  const scope = el("select", {name: "scope", "aria-label": "Записи"},
    el("option", {value: "all", text: "Все записи"}),
    el("option", {value: "mine", text: "Мои записи"}),
    el("option", {value: "drafts", text: "Мои черновики"}),
  );
  scope.value = state.query.scope;

  const apply = () => {
    Object.assign(state.query, {
      q: q.value.trim(),
      scope: state.user ? scope.value : "all",
      offset: 0,
    });
    onChange();
  };

  const form = el("form", {class: "filters"}, field("Поиск по заголовку", q));
  if (state.user) {
    form.append(field("Записи", scope));
    scope.addEventListener("change", apply);
  }

  form.append(el("div", {class: "row"},
    el("button", {class: "btn btn-primary", type: "submit", text: "Найти"}),
    button("Сбросить", () => {
      q.value = "";
      scope.value = "all";
      apply();
    }),
  ));

  form.addEventListener("submit", event => {
    event.preventDefault();
    apply();
  });
  return el("section", {class: "panel"}, form);
}
