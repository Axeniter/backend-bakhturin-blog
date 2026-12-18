const alertBox = document.getElementById("alert");

export function el(tag, props = {}, ...children) {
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

export function formatDate(iso) {
  const date = new Date(iso);
  return Number.isNaN(date.getTime()) ? "" : date.toLocaleString("ru-RU");
}

export function showAlert(message, kind = "error") {
  alertBox.textContent = message;
  alertBox.className = "alert-" + kind;
  alertBox.hidden = false;
}

export function clearAlert() {
  alertBox.textContent = "";
  alertBox.hidden = true;
}

export function button(text, onclick, style = "") {
  return el("button", {type: "button", class: "btn " + style, text, onclick});
}

export function link(text, href, style = "") {
  return el("a", {href, class: style, text});
}

export function hint(text) {
  return el("p", {class: "hint", text});
}

export function setBusy(form, busy) {
  for (const control of form.elements) control.disabled = busy;
}

export function field(caption, control) {
  return el("label", {class: "field"}, el("span", {text: caption}), control);
}
