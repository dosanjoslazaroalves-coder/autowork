import {api,invoke} from "./bridge.js";
import {$,node,notice} from "./dom.js";
export function matchesShortcut(event,value){
  const parts=String(value||"").toLowerCase().split("+");const key=parts.pop();
  if(!parts.length)return false;
  return Boolean(event.ctrlKey)===parts.includes("control")&&Boolean(event.metaKey)===parts.includes("meta")&&Boolean(event.altKey)===parts.includes("alt")&&Boolean(event.shiftKey)===parts.includes("shift")&&(event.key.toLowerCase()===key||(key==="space"&&event.code==="Space"));
}
export function settingsUI(graphics,state,profileKey){
  const preferenceKey=`autowork.desktop.preferences.v1.${profileKey}`;
  let saved={};try{saved=JSON.parse(localStorage.getItem(preferenceKey)||"{}");}catch{}
  const prefs={graphics:"balanced",scale:100,reducedMotion:matchMedia("(prefers-reduced-motion: reduce)").matches,particles:true,brightness:100,paletteShortcut:"Control+k",...saved};
  const persist=()=>{try{localStorage.setItem(preferenceKey,JSON.stringify(prefs));}catch{notice("Preferências ativas nesta sessão; o armazenamento local está indisponível.");}};
  function apply(){
    const scale=[100,125,150,175,200].includes(Number(prefs.scale))?Number(prefs.scale):100;
    document.documentElement.style.fontSize=`${16*scale/100}px`;
    document.documentElement.style.setProperty("--brightness",String(Math.max(.5,Math.min(1.4,prefs.brightness/100))));
    document.body.classList.toggle("large-scale",scale>=150);document.body.classList.toggle("reduced-motion",prefs.reducedMotion);document.body.classList.toggle("high-contrast",prefs.graphics==="accessible");
    graphics.setProfile(prefs.graphics);graphics.setReducedMotion(prefs.reducedMotion);graphics.setParticles(prefs.particles);graphics.setOptions({glow:prefs.brightness/100});
    $("#graphics-profile").value=prefs.graphics;$("#text-scale").value=String(scale);$("#reduce-motion").checked=prefs.reducedMotion;$("#particles-enabled").checked=prefs.particles;$("#brightness").value=prefs.brightness;$("#palette-shortcut").value=prefs.paletteShortcut;
  }
  for(const [selector,key,type] of [["#text-scale","scale","number"],["#graphics-profile","graphics","string"],["#reduce-motion","reducedMotion","check"],["#particles-enabled","particles","check"],["#brightness","brightness","number"]]){
    $(selector).addEventListener(type==="number"&&key==="brightness"?"input":"change",event=>{
      prefs[key]=type==="check"?event.target.checked:type==="number"?Number(event.target.value):event.target.value;
      if(key==="graphics"&&prefs.graphics==="accessible"){prefs.reducedMotion=true;prefs.particles=false;prefs.scale=Math.max(125,prefs.scale);}
      apply();persist();
    });
  }
  async function devices(){const data=await api("audio.devices");$("#audio-device").replaceChildren(new Option("Padrão do sistema",""),...data.items.map(item=>new Option(item.name,String(item.index))));const selected=state.desktop?.voice_settings?.device_index;$("#audio-device").value=selected==null?"":String(selected);}
  $("#refresh-devices").addEventListener("click",()=>void devices().catch(notice));
  $("#energy-threshold").addEventListener("input",event=>$("#energy-value").value=event.target.value);
  $("#voice-settings-form").addEventListener("submit",event=>{event.preventDefault();void(async()=>{
    const value={...state.desktop.voice_settings,device_index:$("#audio-device").value===""?null:Number($("#audio-device").value),energy_threshold:Number($("#energy-threshold").value),dynamic_energy_threshold:$("#dynamic-energy").checked,pause_threshold:Number($("#pause-threshold").value),phrase_time_limit:Number($("#phrase-limit").value),wake_word:$("#wake-word").value,push_to_talk:$("#push-to-talk").checked,tts_enabled:$("#tts-enabled").checked};
    state.desktop.voice_settings=await api("audio.settings",value);notice("Configurações de áudio aplicadas no núcleo.");
  })().catch(notice);});
  for(const [selector,action] of [["#test-audio","audio.test"],["#calibrate-audio","audio.calibrate"]])$(selector).addEventListener("click",()=>void(async()=>{
    $(selector).disabled=true;$("#audio-test-result").textContent="Medindo entrada local…";
    try{const data=await api(action);$("#audio-test-result").textContent=action==="audio.test"?`Entrada capturada: RMS médio ${(data.mean_rms*100).toFixed(2)}% · ${Math.round(data.duration_ms)} ms`:`Calibrado: limiar ${Math.round(data.energy_threshold)} · ${Math.round(data.duration_ms)} ms`;}finally{$(selector).disabled=false;}
  })().catch(error=>{$("#audio-test-result").textContent=String(error);notice(error);}));
  $("#save-shortcuts").addEventListener("click",()=>void(async()=>{
    const local=$("#palette-shortcut").value;if(!/^(Control|Alt|Meta|Shift)\+.+/i.test(local))throw new Error("Atalho da paleta precisa de um modificador.");
    prefs.paletteShortcut=local;persist();
    const value=await invoke("set_quick_shortcut",{shortcut:$("#global-shortcut").value});$("#shortcut-status").textContent=value.registered?`Atalho ${value.shortcut} registrado nesta máquina.`:"Atalho não registrado.";notice("Atalhos salvos.");
  })().catch(notice));
  apply();
  return {prefs,async show(){
    const v=state.desktop?.voice_settings;if(v){$("#energy-threshold").value=v.energy_threshold;$("#energy-value").value=v.energy_threshold;$("#dynamic-energy").checked=v.dynamic_energy_threshold;$("#pause-threshold").value=v.pause_threshold;$("#phrase-limit").value=v.phrase_time_limit;$("#wake-word").value=v.wake_word;$("#push-to-talk").checked=v.push_to_talk;$("#tts-enabled").checked=v.tts_enabled;}
    const p=state.desktop?.providers;if(p)$("#provider-status").textContent=`Groq: ${p.groq_configured?"credencial configurada":"sem credencial"}. Gemini: ${p.gemini_eligible&&p.gemini_configured?"elegível e configurado":"desabilitado ou não configurado"}. Nenhuma chamada de teste é realizada.`;
    void devices().catch(notice);
    try{const value=await invoke("quick_shortcut_status");$("#global-shortcut").value=value.shortcut;$("#shortcut-status").textContent=value.registered?`${value.shortcut} disponível e registrado.`:`Atalho indisponível: ${value.error||"possível conflito"}`;}catch(error){$("#shortcut-status").textContent=String(error);}
  }};
}
