import {ApiError} from "./errors.js";

const memory = new Map();

const store = {
  get(key) {
    try {
      return localStorage.getItem(key);
    } catch {
      return memory.get(key) || null;
    }
  },
  set(key, value) {
    memory.set(key, value);
    try { localStorage.setItem(key, value); } catch {}
  },
  del(key) {
    memory.delete(key);
    try { localStorage.removeItem(key); } catch {}
  },
};

export function saveTokens(pair) {
  store.set("access_token", pair.access_token);
  store.set("refresh_token", pair.refresh_token);
}

export function clearTokens() {
  store.del("access_token");
  store.del("refresh_token");
}

export function hasSession() {
  return Boolean(store.get("access_token") || store.get("refresh_token"));
}

export function refreshToken() {
  return store.get("refresh_token");
}

let onExpired = () => {};

export function onSessionExpired(callback) {
  onExpired = callback;
}

async function raw(path, {method = "GET", body, auth = true} = {}) {
  const headers = {Accept: "application/json"};
  const init = {method, headers, cache: "no-store", credentials: "omit"};
  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(body);
  }
  if (auth && store.get("access_token")) {
    headers.Authorization = "Bearer " + store.get("access_token");
  }

  let response;
  try {
    response = await fetch(path, init);
  } catch {
    throw new ApiError(0, null);
  }

  let data = null;
  if (response.status !== 204) {
    try { data = await response.json(); } catch {}
  }
  if (!response.ok) throw new ApiError(response.status, data);
  return data;
}

let refreshing = null;

async function rotate(previous) {
  const current = refreshToken();
  if (!current) return false;
  if (previous !== current) return true;
  try {
    const data = await raw("/auth/refresh", {
      method: "POST", body: {refresh_token: current}, auth: false,
    });
    if (refreshToken() !== current) return hasSession();
    saveTokens(data);
    return true;
  } catch (error) {
    if (error instanceof ApiError && [400, 401].includes(error.status)) {
      if (refreshToken() === current) {
        clearTokens();
        onExpired();
      }
      return false;
    }
    throw error;
  }
}

export function refreshSession() {
  const previous = refreshToken();
  if (!refreshing) {
    const work = () => rotate(previous);
    const operation = navigator.locks
      ? navigator.locks.request("blog-token-refresh", work)
      : work();
    refreshing = operation.finally(() => { refreshing = null; });
  }
  return refreshing;
}

export async function api(path, options = {}) {
  const previousAccess = store.get("access_token");
  try {
    return await raw(path, options);
  } catch (error) {
    if (error instanceof ApiError && error.status === 401 &&
        options.auth !== false && refreshToken()) {
      if (previousAccess !== store.get("access_token") || await refreshSession()) {
        return raw(path, options);
      }
    }
    throw error;
  }
}

