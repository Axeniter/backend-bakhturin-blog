"use strict";

const PAGE_SIZE = 10;

const FIELD_LABELS = {
  title: "Заголовок",
  content: "Текст записи",
  text: "Текст комментария",
  username: "Логин",
  password: "Пароль",
  is_published: "Опубликовано",
};

const state = {
  user: null,
  view: "list",
  offset: 0,
  postId: null,
  editing: null,
};

const authBar = document.getElementById("auth-bar");
const alertBox = document.getElementById("alert");
const view = document.getElementById("view");
const byId = (id) => document.getElementById(id);

const store = {
  get(key) {
    try {
      return localStorage.getItem(key);
    } catch (e) {
      return null;
    }
  },
  set(key, value) {
    try {
      localStorage.setItem(key, value);
    } catch (e) {}
  },
  del(key) {
    try {
      localStorage.removeItem(key);
    } catch (e) {}
  },
};

function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key === "class") node.className = value;
    else if (key === "text") node.textContent = value;
    else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else node.setAttribute(key, value);
  }
  for (const child of children) node.append(child);
  return node;
}

function formatDate(iso) {
  const date = new Date(iso);
  return Number.isNaN(date.getTime()) ? "" : date.toLocaleString("ru-RU");
}

function showAlert(message, kind = "error") {
  alertBox.textContent = message;
  alertBox.className = "alert-" + kind;
  alertBox.hidden = false;
}

function clearAlert() {
  alertBox.textContent = "";
  alertBox.hidden = true;
}

class ApiError extends Error {
  constructor(status, body) {
    super("HTTP " + status);
    this.status = status;
    this.body = body;
  }
}

function translateValidation(message) {
  if (!message) return "";
  if (message === "Field required") return "поле обязательно";
  let m = /^String should have at least (\d+) character/.exec(message);
  if (m)
    return m[1] === "1" ? "не может быть пустым" : "минимум символов: " + m[1];
  m = /^String should have at most (\d+) character/.exec(message);
  if (m) return "максимум символов: " + m[1];
  if (/valid boolean/.test(message)) return "ожидается да или нет";
  return message;
}

function describeError(error, ctx) {
  if (!(error instanceof ApiError))
    return "Неожиданная ошибка: " + error.message;
  const { status, body } = error;
  switch (status) {
    case 0:
      return "Нет связи с сервером. Проверьте, что он запущен.";
    case 400: {
      const label = FIELD_LABELS[body && body.field];
      const reason = translateValidation(body && body.error);
      return label
        ? "Поле «" + label + "» заполнено неверно: " + reason + "."
        : "Некорректные данные: " + reason;
    }
    case 401:
      return ctx === "login"
        ? "Неверный логин или пароль."
        : "Нужно войти (или сессия истекла). Войдите и повторите действие.";
    case 403:
      return "Это чужая запись: изменять и удалять можно только свои.";
    case 404:
      return "Запись не найдена. Возможно, её уже удалили.";
    case 409:
      if (ctx === "register") return "Такой логин уже занят.";
      if (ctx === "comment")
        return "Комментировать можно только опубликованные записи.";
      return "Конфликт данных.";
    case 429:
      return "Слишком много неудачных попыток входа. Подождите минуту.";
    default:
      return status >= 500
        ? "Ошибка сервера. Попробуйте позже."
        : "Ошибка запроса (" + status + ").";
  }
}

async function rawFetch(path, { method = "GET", body, auth = true } = {}) {
  const headers = { Accept: "application/json" };
  const init = { method, headers };
  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(body);
  }
  const access = store.get("access_token");
  if (auth && access) headers.Authorization = "Bearer " + access;

  let response;
  try {
    response = await fetch(path, init);
  } catch (e) {
    throw new ApiError(0, null);
  }
  if (response.status === 204) return null;

  let data = null;
  try {
    data = await response.json();
  } catch (e) {
    data = null;
  }
  if (!response.ok) throw new ApiError(response.status, data);
  return data;
}

let refreshing = null;

function refreshTokens() {
  const refreshToken = store.get("refresh_token");
  if (!refreshToken) return Promise.resolve(false);
  if (!refreshing) {
    refreshing = rawFetch("/auth/refresh", {
      method: "POST",
      body: { refresh_token: refreshToken },
      auth: false,
    })
      .then((pair) => {
        saveTokens(pair);
        return true;
      })
      .catch(() => {
        clearSession();
        return false;
      })
      .finally(() => {
        refreshing = null;
      });
  }
  return refreshing;
}

async function api(path, options = {}) {
  try {
    return await rawFetch(path, options);
  } catch (error) {
    const canRetry =
      error instanceof ApiError &&
      error.status === 401 &&
      options.auth !== false &&
      store.get("refresh_token");
    if (canRetry) {
      if (await refreshTokens()) return rawFetch(path, options);

      if ((options.method || "GET") === "GET") return rawFetch(path, options);
    }
    throw error;
  }
}

function saveTokens(pair) {
  store.set("access_token", pair.access_token);
  store.set("refresh_token", pair.refresh_token);
}

function clearSession() {
  store.del("access_token");
  store.del("refresh_token");
  state.user = null;
  state.editing = null;
  renderAuth();
}

async function loadCurrentUser() {
  state.user = null;
  if (!store.get("access_token")) return;
  try {
    state.user = await api("/auth/me");
  } catch (e) {
    if (e instanceof ApiError && e.status === 401) clearSession();
  }
}

async function authenticate(mode, username, password) {
  clearAlert();
  try {
    if (mode === "register") {
      await api("/auth/register", {
        method: "POST",
        body: { username, password },
        auth: false,
      });
    }
    const pair = await api("/auth/login", {
      method: "POST",
      body: { username, password },
      auth: false,
    });
    saveTokens(pair);
    await loadCurrentUser();
    renderAuth();
    route();
    showAlert(
      mode === "register"
        ? "Регистрация прошла успешно, вы вошли."
        : "Вы вошли.",
      "ok",
    );
  } catch (e) {
    showAlert(describeError(e, mode));
  }
}

async function logout() {
  const refreshToken = store.get("refresh_token");
  if (refreshToken) {
    try {
      await rawFetch("/auth/logout", {
        method: "POST",
        body: { refresh_token: refreshToken },
        auth: false,
      });
    } catch (e) {}
  }
  clearSession();
  route();
  showAlert("Вы вышли.", "info");
}

function renderAuth() {
  authBar.replaceChildren();
  if (state.user) {
    authBar.append(
      el("span", {
        class: "who",
        text: state.user.username + " (" + state.user.role + ")",
      }),
      el("button", {
        type: "button",
        class: "btn",
        text: "Выйти",
        onclick: logout,
      }),
    );
    return;
  }
  const form = el(
    "form",
    { class: "auth-form", novalidate: "" },
    el("input", {
      name: "username",
      type: "text",
      placeholder: "Логин",
      autocomplete: "username",
      "aria-label": "Логин",
    }),
    el("input", {
      name: "password",
      type: "password",
      placeholder: "Пароль",
      autocomplete: "current-password",
      "aria-label": "Пароль",
    }),
    el("button", { type: "submit", class: "btn btn-primary", text: "Войти" }),
    el("button", {
      type: "button",
      class: "btn",
      text: "Регистрация",
      onclick: () => submitAuth(form, "register"),
    }),
  );
  form.addEventListener("submit", (ev) => {
    ev.preventDefault();
    submitAuth(form, "login");
  });
  authBar.append(form);
}

function submitAuth(form, mode) {
  const data = new FormData(form);
  authenticate(
    mode,
    String(data.get("username")).trim(),
    String(data.get("password")),
  );
}

function canModify(post) {
  return (
    Boolean(state.user) &&
    (state.user.role === "admin" || state.user.id === post.author_id)
  );
}

function renderPostCard(post, { link = true } = {}) {
  const heading = el(
    "h2",
    { class: "post-title" },
    link
      ? el("a", { href: "#/posts/" + Number(post.id), text: post.title })
      : post.title,
  );
  if (!post.is_published)
    heading.append(el("span", { class: "badge", text: "черновик" }));

  const card = el(
    "article",
    { class: "post" },
    heading,
    el("p", {
      class: "meta",
      text: "автор #" + post.author_id + " · " + formatDate(post.created_at),
    }),
    el("p", { class: "post-content", text: post.content }),
  );
  if (link && canModify(post)) {
    card.append(
      el(
        "div",
        { class: "row" },
        el("button", {
          type: "button",
          class: "btn",
          text: "Редактировать",
          onclick: () => startEdit(post),
        }),
        el("button", {
          type: "button",
          class: "btn btn-danger",
          text: "Удалить",
          onclick: () => removePost(post),
        }),
      ),
    );
  }
  return card;
}

async function showList() {
  state.view = "list";
  state.postId = null;
  view.replaceChildren(
    el("section", { id: "editor", class: "panel" }),
    el("section", { id: "posts" }),
    el("div", { id: "pager", class: "pager" }),
  );
  renderEditor();
  await loadList();
}

async function loadList() {
  const box = byId("posts");
  if (!box) return;
  try {
    const posts = await api(
      "/api/posts?limit=" + PAGE_SIZE + "&offset=" + state.offset,
    );
    if (posts.length === 0 && state.offset > 0) {
      state.offset = Math.max(0, state.offset - PAGE_SIZE);
      return loadList();
    }
    box.replaceChildren(
      ...(posts.length
        ? posts.map((post) => renderPostCard(post))
        : [el("p", { class: "hint", text: "Записей пока нет." })]),
    );
    renderPager(posts.length);
  } catch (e) {
    box.replaceChildren();
    showAlert(describeError(e, "list"));
  }
}

function renderPager(count) {
  const pager = byId("pager");
  if (!pager) return;
  pager.replaceChildren(
    el("button", {
      type: "button",
      class: "btn",
      text: "← Назад",
      disabled: "",
      onclick: () => {
        state.offset = Math.max(0, state.offset - PAGE_SIZE);
        loadList();
      },
    }),
    el("span", {
      class: "hint",
      text: "Страница " + (state.offset / PAGE_SIZE + 1),
    }),
    el("button", {
      type: "button",
      class: "btn",
      text: "Вперёд →",
      disabled: "",
      onclick: () => {
        state.offset += PAGE_SIZE;
        loadList();
      },
    }),
  );
  const [prev, , next] = pager.children;
  prev.disabled = state.offset === 0;
  next.disabled = count < PAGE_SIZE;
}

function renderEditor() {
  const box = byId("editor");
  if (!box) return;
  box.replaceChildren();

  if (!state.user) {
    box.append(
      el("p", {
        class: "hint",
        text: "Войдите, чтобы создавать, редактировать и удалять записи.",
      }),
    );
    return;
  }

  const editing = state.editing;
  const title = el("input", {
    name: "title",
    type: "text",
    placeholder: "Заголовок",
    "aria-label": "Заголовок",
  });
  const content = el("textarea", {
    name: "content",
    rows: "4",
    placeholder: "Текст записи",
    "aria-label": "Текст записи",
  });
  const published = el("input", { name: "is_published", type: "checkbox" });
  if (editing) {
    title.value = editing.title;
    content.value = editing.content;
    published.checked = editing.is_published;
  }

  const buttons = el(
    "div",
    { class: "row" },
    el("button", {
      type: "submit",
      class: "btn btn-primary",
      text: editing ? "Сохранить" : "Создать",
    }),
  );
  if (editing)
    buttons.append(
      el("button", {
        type: "button",
        class: "btn",
        text: "Отмена",
        onclick: cancelEdit,
      }),
    );

  const form = el(
    "form",
    { class: "editor-form", novalidate: "" },
    el("h2", {
      text: editing ? "Редактирование записи #" + editing.id : "Новая запись",
    }),
    title,
    content,
    el("label", { class: "check" }, published, " Опубликовать"),
    buttons,
  );

  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    clearAlert();
    const payload = {
      title: title.value,
      content: content.value,
      is_published: published.checked,
    };
    try {
      if (editing) {
        await api("/api/posts/" + Number(editing.id), {
          method: "PATCH",
          body: payload,
        });
        showAlert("Запись обновлена.", "ok");
      } else {
        await api("/api/posts", { method: "POST", body: payload });
        showAlert("Запись создана.", "ok");
      }
      state.editing = null;
      renderEditor();
      loadList();
    } catch (e) {
      showAlert(describeError(e, "post"));
      if (e instanceof ApiError && e.status === 404) {
        state.editing = null;
        renderEditor();
        loadList();
      }
    }
  });

  box.append(form);
}

function startEdit(post) {
  clearAlert();
  state.editing = post;
  renderEditor();
  byId("editor").scrollIntoView();
}

function cancelEdit() {
  state.editing = null;
  renderEditor();
}

async function removePost(post) {
  if (!window.confirm("Удалить запись «" + post.title + "»?")) return;
  clearAlert();
  try {
    await api("/api/posts/" + Number(post.id), { method: "DELETE" });
    showAlert("Запись удалена.", "ok");
  } catch (e) {
    showAlert(describeError(e, "post"));
  }
  loadList();
}

async function showPost(id) {
  state.view = "post";
  state.postId = id;
  view.replaceChildren(
    el("a", { href: "#/", class: "back", text: "← К списку" }),
    el("section", { id: "post-box" }),
    el("section", { id: "comments-box" }),
  );
  await loadPostPage();
}

async function loadPostPage() {
  const id = state.postId;
  const postBox = byId("post-box");
  const commentsBox = byId("comments-box");
  if (!postBox || !commentsBox) return;
  try {
    const [post, comments] = await Promise.all([
      api("/api/posts/" + id),
      api("/api/posts/" + id + "/comments"),
    ]);
    postBox.replaceChildren(renderPostCard(post, { link: false }));
    renderComments(commentsBox, post, comments);
  } catch (e) {
    postBox.replaceChildren();
    commentsBox.replaceChildren();
    showAlert(describeError(e, "post"));
  }
}

function renderComments(box, post, comments) {
  box.replaceChildren(
    el("h2", {
      class: "comments-title",
      text: "Комментарии (" + comments.length + ")",
    }),
  );

  if (comments.length === 0)
    box.append(el("p", { class: "hint", text: "Комментариев пока нет." }));
  for (const comment of comments) {
    box.append(
      el(
        "div",
        { class: "comment" },
        el("p", {
          class: "meta",
          text:
            "автор #" +
            comment.author_id +
            " · " +
            formatDate(comment.created_at),
        }),
        el("p", { class: "comment-text", text: comment.text }),
      ),
    );
  }

  if (!post.is_published) {
    box.append(
      el("p", {
        class: "hint",
        text: "Это черновик: комментировать можно только опубликованные записи.",
      }),
    );
    return;
  }
  if (!state.user) {
    box.append(
      el("p", { class: "hint", text: "Войдите, чтобы оставить комментарий." }),
    );
    return;
  }

  const text = el("textarea", {
    name: "text",
    rows: "3",
    placeholder: "Ваш комментарий",
    "aria-label": "Комментарий",
  });
  const form = el(
    "form",
    { class: "editor-form panel", novalidate: "" },
    text,
    el(
      "div",
      { class: "row" },
      el("button", {
        type: "submit",
        class: "btn btn-primary",
        text: "Добавить комментарий",
      }),
    ),
  );
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    clearAlert();
    try {
      await api("/api/posts/" + Number(post.id) + "/comments", {
        method: "POST",
        body: { text: text.value },
      });
      showAlert("Комментарий добавлен.", "ok");
      loadPostPage();
    } catch (e) {
      showAlert(describeError(e, "comment"));
    }
  });
  box.append(form);
}

let reloadTimer = null;

function scheduleListReload() {
  clearTimeout(reloadTimer);
  reloadTimer = setTimeout(loadList, 150);
}

function onPostEvent(name, ev) {
  let data;
  try {
    data = JSON.parse(ev.data);
  } catch (e) {
    return;
  }
  const id = Number(data.id);

  if (state.editing && state.editing.id === id && name === "post.deleted") {
    state.editing = null;
    renderEditor();
    showAlert("Запись, которую вы редактировали, удалили.", "info");
  }
  if (state.view === "list") {
    scheduleListReload();
  } else if (state.view === "post" && state.postId === id) {
    if (name === "post.deleted") {
      byId("post-box").replaceChildren();
      byId("comments-box").replaceChildren();
      showAlert("Эту запись удалили.", "info");
    } else {
      loadPostPage();
    }
  }
}

function connectEvents() {
  if (!("EventSource" in window)) return;
  const source = new EventSource("/api/events");
  for (const name of ["post.created", "post.updated", "post.deleted"]) {
    source.addEventListener(name, (ev) => onPostEvent(name, ev));
  }
  let wasOpen = false;
  source.addEventListener("open", () => {
    if (wasOpen) {
      if (state.view === "list") scheduleListReload();
      else loadPostPage();
    }
    wasOpen = true;
  });
}

function route() {
  const match = /^#\/posts\/(\d+)$/.exec(window.location.hash);
  if (match) showPost(Number(match[1]));
  else showList();
}

window.addEventListener("hashchange", () => {
  clearAlert();
  route();
});

async function init() {
  await loadCurrentUser();
  renderAuth();
  route();
  connectEvents();
}

init();
