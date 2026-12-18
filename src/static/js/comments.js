import {api} from "./api.js";
import {describeError} from "./errors.js";
import {clearAlert, el, formatDate, hint, setBusy, showAlert} from "./dom.js";
import {state} from "./state.js";

export function commentSection(box, post, comments, onSaved) {
  const previous = box.querySelector("textarea")?.value || "";
  box.replaceChildren(el("h2", {class: "comments-title", text: "Комментарии (" + comments.length + ")"}));
  if (!comments.length) box.append(hint("Комментариев пока нет."));
  for (const comment of comments) {
    const author = comment.author_id === state.user?.id ? "Вы" : (comment.author_username || "Автор");
    box.append(el("article", {class: "comment"},
      el("p", {class: "meta", text: author + " · " + formatDate(comment.created_at)}),
      el("p", {class: "comment-text", text: comment.text}),
    ));
  }
  if (!post.is_published || !state.user) {
    box.append(hint(!post.is_published ? "Комментировать можно только опубликованные записи." : "Войдите, чтобы оставить комментарий."));
    return;
  }

  const text = el("textarea", {name: "text", rows: 3, placeholder: "Ваш комментарий", "aria-label": "Комментарий"});
  text.value = previous;
  const form = el("form", {class: "editor-form panel", novalidate: ""},
    text, el("button", {type: "submit", class: "btn btn-primary", text: "Добавить комментарий"}),
  );
  form.addEventListener("submit", async event => {
    event.preventDefault();
    clearAlert();
    setBusy(form, true);
    try {
      await api("/api/posts/" + post.id + "/comments", {method: "POST", body: {text: text.value}});
      const current = box.querySelector("textarea");
      if (current && current.value === text.value) current.value = "";
      showAlert("Комментарий добавлен.", "ok");
      await onSaved();
    } catch (error) {
      showAlert(describeError(error, "comment"));
    } finally {
      setBusy(form, false);
    }
  });
  box.append(form);
}
