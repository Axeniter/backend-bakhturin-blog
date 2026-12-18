import {api} from "./api.js";
import {describeError} from "./errors.js";
import {button, el, hint, showAlert} from "./dom.js";
import {renderEditor} from "./editor.js";
import {filters} from "./filters.js";
import {postCard} from "./posts.js";
import {state} from "./state.js";

export function listPage(view) {
  const editor = el("section", {class: "panel", id: "editor"});
  const list = el("section", {"aria-live": "polite", id: "posts"}, hint("Загрузка..."));
  const pager = el("div", {class: "pager"});
  view.replaceChildren(el("h1", {text: "Записи"}), editor, filters(refresh), list, pager);
  let editing = null;
  let requestId = 0;

  function edit(post = null) {
    editing = post;
    renderEditor(editor, {
      post,
      onCancel: post ? () => edit() : null,
      onSaved: async () => {
        if (!post) state.query.offset = 0;
        edit();
        await refresh();
      },
    });
    if (post) editor.scrollIntoView({behavior: "smooth"});
  }

  function pagination(count) {
    const {offset, limit} = state.query;
    const prev = button("← Назад", () => {
      state.query.offset = Math.max(0, offset - limit);
      refresh();
    });
    prev.disabled = offset === 0;
    const next = button("Вперёд →", () => {
      state.query.offset += limit;
      refresh();
    });
    next.disabled = count < limit;
    pager.replaceChildren(prev, next);
  }

  async function refresh() {
    const seq = ++requestId;
    const {q, scope, limit, offset} = state.query;
    const params = new URLSearchParams({limit, offset});
    if (q) params.set("q", q);
    if (state.user && scope !== "all") params.set("author_id", state.user.id);
    if (state.user && scope === "drafts") params.set("is_published", "false");
    try {
      const posts = await api("/api/posts?" + params);
      if (seq !== requestId || !list.isConnected) return;
      if (!posts.length && state.query.offset > 0) {
        state.query.offset = Math.max(0, state.query.offset - state.query.limit);
        return refresh();
      }
      list.replaceChildren(...(posts.length ? posts.map(post => postCard(post, {
        onEdit: edit,
        onDeleted: async deleted => {
          if (editing?.id === deleted.id) edit();
          await refresh();
        },
      })) : [hint("Записей не найдено.")]));
      pagination(posts.length);
    } catch (error) {
      if (seq === requestId && list.isConnected) {
        list.replaceChildren(hint("Не удалось загрузить список."));
        pager.replaceChildren();
        showAlert(describeError(error, "list"));
      }
    }
  }

  edit();
  refresh();
  return {
    refresh,
    onEvent(name, data) {
      if (name === "post.deleted" && editing?.id === data.id) {
        edit();
        showAlert("Редактируемая запись удалена.", "info");
      }
      if (name.startsWith("post.")) refresh();
    },
  };
}
