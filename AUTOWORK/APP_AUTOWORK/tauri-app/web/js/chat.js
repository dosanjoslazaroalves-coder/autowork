import {$, node, button, time} from "./dom.js";
import {renderMessageContent} from "./message-content.js";

export function renderChat(messages, reconcile, attachments = []) {
  const container = $("#messages");
  const atBottom = container.scrollHeight - container.scrollTop - container.clientHeight < 90;
  const previous = container.scrollTop;
  container.replaceChildren();
  if (!messages.length) {
    const empty = node("div", undefined, "empty-messages");
    empty.append(node("span", "⏣"),node("strong", "Tudo começa com uma ideia."),node("p", "Digite uma pergunta, abra um aplicativo ou encontre seu próximo atalho."));
    container.append(empty); return;
  }
  for (const item of messages) {
    const article = node("article", undefined, `message ${item.role}`); article.dataset.id = item.id;
    const avatar = node("span", item.role === "user" ? "VOCÊ" : "AW", "message-avatar"); avatar.setAttribute("aria-hidden", "true");
    const body = node("div", undefined, "message-body");
    const meta = node("div", undefined, "message-meta");
    const timestamp = node("time", time(item.created_at)); timestamp.dateTime = item.created_at;
    meta.append(node("span", item.role === "user" ? `VOCÊ · ${item.source === "voice" ? "VOZ" : "TEXTO"}` : "AUTOWORK"),timestamp);
    const content = node("div", undefined, "message-text"); renderMessageContent(content, item.text);
    body.append(meta, content);
    if (item.role === "user") {
      const files = attachments.filter(file => file.request_id === item.request_id);
      if(files.length)body.append(node("p",files.map(file=>`▧ ${file.name} · anexo local`).join("\n"),"subtle"));
    }
    if (["pending", "unknown", "uncertain"].includes(item.status)) {
      const status = node("div", item.status === "pending" ? "Processando solicitação…" : "Resultado incerto. Nenhuma ação será repetida automaticamente.", "message-status");
      if (item.request_id) status.append(button("Consultar resultado original", () => reconcile(item)));
      body.append(status);
    }
    if (item.role === "assistant") {
      const actions = node("div", undefined, "message-actions");
      actions.append(button("Copiar resposta", () => navigator.clipboard.writeText(item.text)));
      body.append(actions);
    }
    article.append(avatar, body); container.append(article);
  }
  container.scrollTop = atBottom ? container.scrollHeight : previous;
}
