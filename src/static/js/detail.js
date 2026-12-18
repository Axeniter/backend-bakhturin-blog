import {api} from "./api.js";
import {describeError} from "./errors.js";
import {el, hint, link, showAlert} from "./dom.js";
import {renderEditor} from "./editor.js";
import {postCard} from "./posts.js";
import {commentSection} from "./comments.js";

export function detailPage(view, id) {
  const postBox = el("section", {id: "post-box"}, hint("Загрузка..."));
  const editor = el("section", {class: "panel", hidden: ""});
  const comments = el("section", {id: "comments-box"});
  view.replaceChildren(link("← К списку", "#/", "back"), postBox, editor, comments);
  let requestId = 0;

  function cancelEdit() {
    editor.hidden = true;
    editor.replaceChildren();
  }

  function edit(post) {
    editor.hidden = false;
    renderEditor(editor, {post, onCancel: cancelEdit, onSaved: async () => {
      cancelEdit();
      await refresh();
    }});
    editor.scrollIntoView({behavior: "smooth"});
  }

  async function refresh() {
    const seq = ++requestId;
    try {
      const [post, children] = await Promise.all([
        api("/api/posts/" + id),
        api("/api/posts/" + id + "/comments"),
      ]);
      if (seq !== requestId || !postBox.isConnected) return;
      postBox.replaceChildren(postCard(post, {
        detail: true, onEdit: edit,
        onDeleted: () => { window.location.hash = "#/"; },
      }));
      commentSection(comments, post, children, refresh);
    } catch (error) {
      if (seq !== requestId || !postBox.isConnected) return;
      cancelEdit();
      postBox.replaceChildren(hint("Не удалось открыть запись."));
      comments.replaceChildren();
      showAlert(describeError(error, "post"));
    }
  }

  refresh();
  return {
    refresh,
    onEvent(name, data) {
      const target = name === "comment.created" ? data.post_id : data.id;
      if (name === "post.changed" || target === id) refresh();
    },
  };
}
