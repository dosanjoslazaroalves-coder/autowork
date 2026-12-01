import {api} from "./bridge.js";
import {$, node, button, notice} from "./dom.js";

export function attachmentsUI() {
  let items = [];
  const urls = new Set();
  const render = () => {
    const box = $("#attachment-preview"); box.replaceChildren(); box.hidden = !items.length;
    for (const item of items) {
      const chip = node("div", undefined, "attachment-chip");
      if (item.url) { const image = node("img"); image.src = item.url; image.alt = `Miniatura de ${item.name}`; chip.append(image); }
      chip.append(node("span", `${item.name} · ${item.status === "uploading" ? "Processando…" : item.status === "text_ready" ? "Texto extraído, local" : "Armazenado localmente, análise indisponível"}`));
      chip.append(button(`Remover ${item.name}`, async () => {
        if (item.status === "uploading") return;
        if (item.id) await api("attachment.remove", {id:item.id});
        if(item.url){URL.revokeObjectURL(item.url);urls.delete(item.url);}
        items=items.filter(value=>value!==item); render();
      })); box.append(chip);
    }
  };
  async function add(files) {
    for (const file of [...files].slice(0, 4)) {
      if(items.length>=4){notice("Até quatro anexos por mensagem.");break;}
      if(!file.size||file.size>5*1024*1024){notice("Cada anexo deve conter entre 1 byte e 5 MiB.");continue;}
      const item={name:file.name,status:"uploading"};
      if(/^image\/(png|jpeg|webp)$/.test(file.type)){item.url=URL.createObjectURL(file);urls.add(item.url);}
      items.push(item);render();
      try{
        const base64=await new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(String(reader.result).split(",")[1]);reader.onerror=reject;reader.readAsDataURL(file);});
        Object.assign(item,await api("attachment.add",{name:file.name,base64}));
      }catch(error){items=items.filter(value=>value!==item);if(item.url){URL.revokeObjectURL(item.url);urls.delete(item.url);}notice(error);}
      render();
    }
  }
  $("#attach-button").addEventListener("click",()=>$("#attachment-input").click());
  $("#attachment-input").addEventListener("change",event=>{void add(event.target.files);event.target.value="";});
  const zone=$("#conversation-panel");
  zone.addEventListener("dragover",event=>{event.preventDefault();zone.classList.add("drop-active");});
  zone.addEventListener("dragleave",()=>zone.classList.remove("drop-active"));
  zone.addEventListener("drop",event=>{event.preventDefault();zone.classList.remove("drop-active");void add(event.dataTransfer.files);});
  $("#command-input").addEventListener("paste",event=>{const files=[...event.clipboardData.items].filter(i=>i.kind==="file").map(i=>i.getAsFile()).filter(Boolean);if(files.length){event.preventDefault();void add(files);}});
  return {get:()=>items, clear(){for(const url of urls)URL.revokeObjectURL(url);urls.clear();items=[];render();}, destroy(){for(const url of urls)URL.revokeObjectURL(url);}};
}
