export const $ = selector => document.querySelector(selector);
export function node(tag, text, className) {
  const element = document.createElement(tag);
  if (text !== undefined) element.textContent = text;
  if (className) element.className = className;
  return element;
}
export function button(label, action, className) {
  const element = node("button", label, className); element.type = "button";
  element.addEventListener("click", () => Promise.resolve().then(action).catch(notice));
  return element;
}
let noticeTimer;
export function notice(value) {
  const message = typeof value === "string" ? value : value?.message || String(value);
  $("#toast").textContent = message; $("#toast").hidden = false;
  $("#live-status").textContent = message;
  clearTimeout(noticeTimer); noticeTimer = setTimeout(() => { $("#toast").hidden = true; }, 8000);
}
export function row(title, description, actions = []) {
  const element = node("article", undefined, "item-row");
  const content = node("div"); content.append(node("strong", title), node("p", description));
  const controls = node("div", undefined, "button-row"); controls.append(...actions);
  element.append(content, controls); return element;
}
export function time(value) {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "" : new Intl.DateTimeFormat("pt-BR", {dateStyle:"short",timeStyle:"short"}).format(date);
}
export function download(filename, data) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], {type:"application/json"}));
  const link = node("a"); link.href = url; link.download = filename; link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
