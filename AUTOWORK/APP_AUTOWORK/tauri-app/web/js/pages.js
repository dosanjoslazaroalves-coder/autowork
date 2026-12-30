import {api} from "./bridge.js";
import {$, node, button, row, time, notice} from "./dom.js";

export function pagesUI(state, reload, send, selectConversation) {
  let memoryItems=[];
  const list=(selector, items, empty)=>{const box=$(selector);box.replaceChildren(...items);if(!items.length)box.append(node("p",empty));};
  const historyMore = $("#history-more");
  let historyOffset = null;
  let historyRequest = 0;
  async function history(append = false) {
    if (append && (historyOffset === null || historyMore.disabled)) return;
    if (!append) historyOffset = null;
    const request = ++historyRequest;
    historyMore.disabled = true;
    try {
      const {items, next_offset} = await api("conversations", {
        search: $("#history-search").value.trim(),
        offset: historyOffset ?? 0
      });
      if (request !== historyRequest) return;
      const rows = items.map(item => row(
        item.title,
        `${new Date(item.created_at).toLocaleDateString("pt-BR", {dateStyle: "long"})} · ${item.count} mensagens`,
        [button("Abrir conversa", () => selectConversation(item.id))]
      ));
      if (append) $("#history-list").append(...rows);
      else list("#history-list", rows, "Nenhuma conversa encontrada.");
      historyOffset = next_offset ?? null;
    } finally {
      if (request === historyRequest) {
        historyMore.hidden = historyOffset === null;
        historyMore.disabled = false;
      }
    }
  }
  async function memory() {
    const value=await api("memory");memoryItems=value.items;
    list("#memory-list",memoryItems.map(item=>row(item.content,`${item.source} · ${time(item.updated_at)}\n${item.use_external?"Integrada ao contexto Gemini, com envio autorizado":"Somente armazenamento local; não usada pelo Gemini"}`,[
      button("Editar",()=>{$("#memory-id").value=item.id;$("#memory-content").value=item.content;$("#memory-source").value=item.source;$("#memory-external").checked=Boolean(item.use_external);$("#memory-content").focus();}),
      button("Remover",async()=>{await api("memory.delete",{id:item.id});await memory();})])),"Nenhuma memória salva.");
  }
  function favorites() {
    list("#favorites-list",state.desktop.favorites.map(item=>row(item.name,`${item.command}${item.shortcut?` · ${item.shortcut}`:""}${item.manual_seconds?`\nReferência manual: ${item.manual_seconds} s (informada pelo usuário)`:""}`,[
      button("Executar",()=>send(item.command)),
      button("Editar",()=>{for(const [field,key] of [["id","id"],["name","name"],["command","command"],["manual","manual_seconds"],["shortcut","shortcut"]])$("#favorite-"+field).value=item[key]??"";$("#favorite-name").focus();}),
      button("Remover",async()=>{await api("favorite.delete",{id:item.id});await reload();await productivity();})])),"Salve um comando ou uma sequência que você já utiliza.");
  }
  async function productivity() {
    const data=await api("productivity");
    const values=[[String(data.total),"Solicitações registradas"],[String(data.confirmed||0),"Automações confirmadas"],[data.success_rate===null?"—":`${Math.round(data.success_rate*100)}%`,"Respostas com sucesso"],[data.average_ms==null?"—":`${Math.round(data.average_ms)} ms`,"Tempo médio do núcleo"],[data.saved_seconds==null?"Sem referência":`${Math.round(data.saved_seconds)} s`,"Economia estimada vs. duração manual"]];
    $("#productivity-metrics").replaceChildren(...values.map(([v,label])=>{const box=node("div",undefined,"metric");box.append(node("strong",v),node("span",label));return box;}));
    favorites();
    list("#tasks-list",data.recent.map(item=>row(item.command,`${item.status} · ${item.confirmed?"Execução confirmada":"Sem confirmação de automação"} · ${Math.round(item.duration_ms)} ms · ${time(item.created_at)}`)),"As tarefas aparecem após o processamento real.");
    list("#recent-apps",data.recent_apps.map(item=>row(item.command,time(item.last_used),[button("Executar novamente",()=>send(item.command))])),"Nenhuma abertura de aplicativo confirmada.");
  }
  function capabilities() {
    const query=$("#capabilities-search").value.toLocaleLowerCase("pt-BR");
    const suggestions=state.desktop?.suggestions||[];
    list("#capabilities-list",suggestions.filter(i=>`${i.name} ${i.command}`.toLocaleLowerCase("pt-BR").includes(query)).map(item=>row(item.name,item.command,[button("Executar",()=>send(item.command))])),"Nenhum comando sugerido corresponde à pesquisa.");
  }
  function plugins() {
    list("#plugins-list",(state.desktop?.plugins||[]).map(item=>row(`${item.name} · ${item.enabled?"Ativo":"Desativado"}`,`${item.description}\nVersão ${item.version} · ${item.compatibility}\nPermissões: ${item.permissions.join(", ")}`, [button(item.enabled?"Desativar":"Ativar",async()=>{await api("plugin.set",{id:item.id,enabled:!item.enabled});await reload();plugins();})])),"Catálogo aguardando o núcleo.");
  }
  $("#memory-form").addEventListener("submit",event=>{event.preventDefault();void (async()=>{
    const id=$("#memory-id").value;
    await api("memory.save",{...(id?{id}:{}),content:$("#memory-content").value,source:$("#memory-source").value,use_external:$("#memory-external").checked});
    $("#memory-form").reset();$("#memory-id").value="";await memory();notice("Memória salva.");
  })().catch(notice);});
  $("#memory-form").addEventListener("reset",()=>{$("#memory-id").value="";});
  $("#favorite-form").addEventListener("submit",event=>{event.preventDefault();void(async()=>{
    const id=$("#favorite-id").value;const manual=$("#favorite-manual").value;
    const shortcut=$("#favorite-shortcut").value;
    if(shortcut&&!/^(Control|Alt|Meta|Shift)\+/i.test(shortcut))throw new Error("Use um modificador no atalho, como Control+Shift+1.");
    await api("favorite.save",{...(id?{id}:{}),name:$("#favorite-name").value,command:$("#favorite-command").value,manual_seconds:manual?Number(manual):null,shortcut});
    $("#favorite-form").reset();$("#favorite-id").value="";await reload();await productivity();notice("Favorito salvo.");
  })().catch(notice);});
  let searchTimer;
  $("#history-search").addEventListener("input", () => {
    clearTimeout(searchTimer);
    historyRequest++;
    historyMore.hidden = true;
    searchTimer = setTimeout(() => void history().catch(notice), 180);
  });
  historyMore.addEventListener("click", () => void history(true).catch(notice));
  $("#capabilities-search").addEventListener("input",capabilities);
  return {show(page){return ({history,memory,productivity,capabilities,plugins}[page]||(()=>{}))();}};
}
