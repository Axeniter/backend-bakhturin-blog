import {api} from "./api.js";
import {describeError} from "./errors.js";
import {button, clearAlert, el, field, hint, setBusy, showAlert} from "./dom.js";
import {state} from "./state.js";

export function renderEditor(box, {post = null, onSaved, onCancel} = {}) {
  box.replaceChildren();
  if (!state.user) {
    box.append(hint("Войдите, чтобы создать запись."));
    return;
  }
  const title = el("input", {type: "text", name: "title", placeholder: "Заголовок"});
  const content = el("textarea", {name: "content", rows: 5, placeholder: "Текст публикации"});
  const published = el("input", {name: "is_published", type: "checkbox"});
  title.value = post?.title || "";
  content.value = post?.content || "";
  published.checked = Boolean(post?.is_published);
  published.disabled = Boolean(post && post.author_id !== state.user.id);

  const actions = el("div", {class: "row"},
    el("button", {type: "submit", class: "btn btn-primary", text: post ? "Сохранить" : "Создать"}),
  );
  if (onCancel) actions.append(button("Отмена", onCancel));

  const form = el("form", {class: "editor-form", novalidate: ""},
    el("h2", {text: post ? "Редактирование записи" : "Новая запись"}),
    field("Заголовок", title),
    field("Текст", content),
    el("label", {class: "check"}, published, " Опубликовать"),
    actions,
  );

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearAlert();
    const body = {title: title.value, content: content.value, is_published: published.checked};
    setBusy(form, true);
    try {
      const saved = await api(post ? "/api/posts/" + post.id : "/api/posts", {
        method: post ? "PATCH" : "POST", body,
      });
      showAlert(post ? "Запись обновлена." : saved.is_published ? "Запись опубликована." : "Черновик сохранён.", "ok");
      await onSaved(saved);
    } catch (error) {
      showAlert(describeError(error, "post"));
    } finally {
      setBusy(form, false);
      published.disabled = Boolean(post && post.author_id !== state.user?.id);
    }
  });
  box.append(form);
}
