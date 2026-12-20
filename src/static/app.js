import {setupAuth} from "./js/auth.js";
import {clearAlert} from "./js/dom.js";
import {listPage} from "./js/list.js";
import {detailPage} from "./js/detail.js";
import {statsPage} from "./js/stats.js";
import {connectEvents} from "./js/realtime.js";

const view = document.getElementById("view");
let page;

function route() {
  const hash = window.location.hash;
  const match = /^#\/posts\/(\d+)$/.exec(hash);
  for (const link of document.querySelectorAll("nav a")) {
    if (link.getAttribute("href") === (hash === "#/stats" ? "#/stats" : "#/")) {
      link.setAttribute("aria-current", "page");
    } else link.removeAttribute("aria-current");
  }
  if (match) page = detailPage(view, Number(match[1]));
  else if (hash === "#/stats") page = statsPage(view);
  else page = listPage(view);
}

async function init() {
  const auth = setupAuth(route);
  await auth.init();
  route();
  connectEvents((name, data) => page?.onEvent(name, data), () => page?.refresh());
  window.addEventListener("hashchange", () => {
    clearAlert();
    route();
  });
}

init();
