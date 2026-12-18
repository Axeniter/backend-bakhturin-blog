import {api} from "./api.js";
import {describeError} from "./errors.js";
import {button, clearAlert, el, formatDate, link, showAlert} from "./dom.js";
import {canModify, state} from "./state.js";

export function postCard(post, {detail = false, onEdit, onDeleted} = {}) {
  const title = el(detail ? "h1" : "h2", {class: "post-title"},
    detail ? post.title : link(post.title, "#/posts/" + post.id),
  );
  if (!post.is_published) title.append(el("span", {class: "badge", text: "черновик"}));
  const author = post.author_id === state.user?.id ? "Вы" : (post.author_username || "Автор");
  const card = el("article", {class: "post"},
    title,
    el("p", {class: "meta", text: author + " · " + formatDate(post.created_at)}),
    el("p", {class: "post-content", text: post.content}),
  );
  if (canModify(post)) {
    card.append(el("div", {class: "row"},
      button("Редактировать", () => onEdit(post)),
      button("Удалить", async () => {
        if (!window.confirm("Удалить запись «" + post.title + "»?")) return;
        clearAlert();
        try {
          await api("/api/posts/" + post.id, {method: "DELETE"});
          await onDeleted(post);
          showAlert("Запись удалена.", "ok");
        } catch (error) {
          showAlert(describeError(error, "post"));
        }
      }, "btn-danger"),
    ));
  }
  return card;
}
