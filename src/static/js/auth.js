import {api, clearTokens, hasSession, onSessionExpired, refreshToken, saveTokens} from "./api.js";
import {ApiError, describeError} from "./errors.js";
import {button, clearAlert, el, setBusy, showAlert} from "./dom.js";
import {state} from "./state.js";

const bar = document.getElementById("auth-bar");

export function setupAuth(onChange) {
  const changed = () => {
    render();
    onChange();
  };

  onSessionExpired(() => {
    state.user = null;
    changed();
    showAlert("Сессия истекла. Войдите снова.", "info");
  });

  async function loadUser() {
    state.user = hasSession() ? await api("/auth/me") : null;
  }

  async function authenticate(form, mode) {
    const fields = new FormData(form);
    const username = String(fields.get("username")).trim();
    const password = String(fields.get("password"));
    clearAlert();
    setBusy(form, true);
    try {
      if (mode === "register") {
        await api("/auth/register", {
          method: "POST", body: {username, password}, auth: false,
        });
      }
      saveTokens(await api("/auth/login", {
        method: "POST", auth: false, body: {username, password},
      }));
      await loadUser();
      changed();
      showAlert(mode === "register" ? "Аккаунт создан. Вы вошли." : "Вы вошли.", "ok");
    } catch (error) {
      showAlert(describeError(error, mode));
    } finally {
      setBusy(form, false);
    }
  }

  async function logout() {
    let revoked = true;
    try {
      if (refreshToken()) await api("/auth/logout", {
        method: "POST", body: {refresh_token: refreshToken()}, auth: false,
      });
    } catch {
      revoked = false;
    }
    clearTokens();
    state.user = null;
    changed();
    showAlert(revoked ? "Вы вышли." : "Вы вышли на этом устройстве. Не удалось завершить сеанс полностью.", revoked ? "info" : "error");
  }

  function render() {
    bar.replaceChildren();
    if (state.user) {
      const account = el("div", {class: "account"},
        el("strong", {text: state.user.username}),
      );
      if (state.user.role === "admin") {
        account.append(el("span", {class: "who", text: "Администратор"}));
      }
      bar.append(account, button("Выйти", logout));
      return;
    }
    const form = el("form", {class: "auth-form", novalidate: ""},
      el("input", {name: "username", type: "text", placeholder: "Логин", autocomplete: "username", "aria-label": "Логин"}),
      el("input", {name: "password", type: "password", placeholder: "Пароль", autocomplete: "current-password", "aria-label": "Пароль"}),
      el("button", {type: "submit", class: "btn btn-primary", text: "Войти"}),
      button("Регистрация", () => authenticate(form, "register")),
    );
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      authenticate(form, "login");
    });
    bar.append(form);
  }

  async function init() {
    try {
      await loadUser();
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) clearTokens();
      showAlert(describeError(error, "me"));
    }
    render();
  }

  window.addEventListener("storage", async (event) => {
    if (event.key !== "refresh_token") return;
    const previous = state.user;
    try {
      await loadUser();
      if (previous?.id !== state.user?.id || previous?.role !== state.user?.role) changed();
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        state.user = null;
        changed();
      }
    }
  });

  return {init};
}
