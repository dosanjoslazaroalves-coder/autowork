import './routines.js';
import {startGraphics} from './graphics.js';
import {api,invoke,subscribe} from './bridge.js';
import {$,node,button,notice,download} from './dom.js';
import {renderChat} from './chat.js';
import {attachmentsUI} from './attachments-ui.js';
import {pagesUI} from './pages.js';
import {settingsUI,matchesShortcut} from './settings.js';

const titles={routines:'Rotinas e agenda',home:'Central',history:'Histórico',memory:'Memória',productivity:'Automações',capabilities:'Funcionalidades',plugins:'Plugins',settings:'Configurações',diagnostics:'Diagnóstico'};
const operations={INICIALIZANDO:['STARTING','Iniciando o núcleo'],IDLE:['IDLE','Pronto para seu próximo passo'],OUVINDO:['LISTENING','Ouvindo o microfone'],TRANSCREVENDO:['TRANSCRIBING','Transcrevendo sua frase'],DETECTANDO_WAKE:['THINKING','Verificando ativação'],PROCESSANDO:['THINKING','Interpretando sua solicitação'],IDENTIFICANDO_JANELA:['THINKING','Identificando janela'],RECONHECENDO_INTERFACE:['THINKING','Reconhecendo interface'],LENDO_CONTEUDO:['THINKING','Lendo conteúdo'],VERIFICANDO_RESULTADO:['EXECUTING','Verificando resultado'],EXECUTANDO:['EXECUTING','Executando pelo núcleo'],FALANDO:['SPEAKING','Reproduzindo resposta com Piper'],SUCESSO:['SUCCESS','Resultado confirmado'],ERRO:['ERROR','A operação encontrou uma falha'],ENCERRANDO:['IDLE','Escuta encerrada']};
const state={connection:'initializing',core:null,desktop:null,messages:[],busy:false,voiceRunning:false,page:'home',eventKeys:new Set(),dropped:0};
const quick=new URLSearchParams(location.search).get('quick')==='1';document.body.classList.toggle('quick',quick);
const graphics=startGraphics(value=>{$('#diag-fps').textContent=`${value} FPS · ${value?(1000/value).toFixed(1):'—'} ms/quadro`;});
const settings=settingsUI(graphics,state);
const attachments=attachmentsUI();
let controlsKey='',operationKey='';
let syncing=null, refreshTimer=null, firstSync=true, lastPid=null,lastMetrics=0,lastAnnounced='',requestInFlight=false;
let cache={};try{cache=JSON.parse(localStorage.getItem('autowork.desktop.snapshot.v050')||'{}');}catch{}
if(Array.isArray(cache.messages))state.messages=cache.messages.filter(m=>m&&typeof m.text==='string'&&['user','assistant'].includes(m.role)).slice(-100).map(m=>m.status==='pending'?{...m,status:'unknown'}:m);
const pages=pagesUI(state,reload,send,selectConversation);

function setControls(){
  const ready=state.connection==='ready';
  const key=JSON.stringify([ready,state.busy,state.voiceRunning,state.core?.active_task?.task_id,$('#command-input').value.trim().length,state.desktop?.voice_settings?.push_to_talk]);
  if(key===controlsKey)return;controlsKey=key;
  $('#send-button').disabled=!ready||state.busy||!$('#command-input').value.trim();
  $('#toggle-voice').disabled=!ready||state.busy;
  $('#toggle-voice').setAttribute('aria-pressed',String(state.voiceRunning));
  $('#toggle-voice').setAttribute('aria-label',state.voiceRunning?'Desativar microfone':'Ativar microfone');
  $('#voice-label').textContent=state.voiceRunning?'Parar escuta':state.desktop?.voice_settings?.push_to_talk?'Pressionar para falar':'Microfone';
  $('#settings-mic-status').textContent=state.voiceRunning?'Captura ativa no núcleo':'Captura inativa';
  $('#cancel-task').hidden=!state.core?.active_task?.task_id;
}
function operation(value){
  const connection=state.connection;
  const current=connection==='ready'||connection==='partial'?(operations[value]||[value||'IDLE','Estado publicado pelo núcleo']):connection==='initializing'?['STARTING','Preparando núcleo local']:['RECONNECTING','Recuperando conexão com o núcleo'];
  const key=JSON.stringify([current,value]);if(key===operationKey)return;operationKey=key;
  $('#orb-state').textContent=current[0];$('#status-text').textContent=current[1];$('#diag-state').textContent=value||'—';graphics.setState(current[0]);
  if(lastAnnounced!==current[1]){$('#live-status').textContent=current[1];lastAnnounced=current[1];}
}
function connection(update){
  const previous=state.connection;state.connection=update.state;
  const label={ready:'Núcleo disponível',partial:'Núcleo parcial',initializing:'Inicializando',disconnected:'Reconectando'}[update.state]||'Reconectando';
  $('#connection-label').textContent=label;$('#sidebar-status').textContent=label;$('#diag-connection').textContent=label;
  for(const selector of ['#connection-dot','#sidebar-dot'])$(selector).classList.toggle('ready',update.state==='ready');
  if(update.state!=='ready')graphics.setLevel(0);
  operation(state.core?.state);setControls();
  if(update.state==='ready'&&previous!=='ready'){$('#message-hint').textContent='Enter para enviar · Shift + Enter para nova linha';notice('');void reload().catch(notice);}
}
function snapshot(value,rtt){
  if(!value||typeof value!=='object')return;
  if(lastPid&&value.pid!==lastPid){state.eventKeys.clear();scheduleReload();}lastPid=value.pid;
  state.core=value;state.voiceRunning=Boolean(value.voice_running);
  operation(value.state);graphics.setLevel(state.connection==='ready'?Math.min(1,Math.max(0,Number(value.audio_level)||0)*4):0);
  if(performance.now()-lastMetrics>500){
    lastMetrics=performance.now();$('#diag-pid').textContent=String(value.pid||'—');$('#audio-level').textContent=`${((Number(value.audio_level)||0)*100).toFixed(2)}% · ${value.audio_source||'silêncio'}`;
    $('#transcript-text').textContent=value.last_transcript||'—';if(Number.isFinite(rtt))$('#diag-rtt').textContent=`${rtt.toFixed(1)} ms`;
    $('#processing-metrics').textContent=JSON.stringify({voz:value.voice_metrics||{},processamento:value.processing_metrics||{},piper:value.tts_metrics||{},reacao_visual_ms:value.audio_timestamp?Math.max(0,Date.now()-Date.parse(value.audio_timestamp)):null},null,2);
  }
  setControls();
}
function batch(value){
  if(value?.version!==1||!Array.isArray(value.events))return;
  snapshot(value.snapshot,value.bridge_round_trip_ms);state.dropped+=Number(value.dropped)||0;$('#diag-dropped').textContent=String(state.dropped);
  if(value.dropped)scheduleReload();
  for(const event of value.events){
    if(event.version!==1||!Number.isInteger(event.event_id))continue;
    const key=`${value.snapshot?.pid}:${event.event_id}`;if(state.eventKeys.has(key))continue;state.eventKeys.add(key);
    if(state.eventKeys.size>1024)state.eventKeys.delete(state.eventKeys.values().next().value);
    if(['assistant.transcription','assistant.response'].includes(event.type))scheduleReload();
  }
}
function scheduleReload(){clearTimeout(refreshTimer);refreshTimer=setTimeout(()=>void reload().catch(notice),100);}
async function reload(){
  if(syncing)return syncing;
  syncing=(async()=>{
    const data=await api('desktop');if(!Array.isArray(data.messages)||!data.active_conversation)throw new Error('Contrato desktop inválido.');
    if(firstSync){
      firstSync=false;
      let legacy=[];try{legacy=JSON.parse(localStorage.getItem('autowork.desktop.transcript.v1')||'[]');}catch{}
      if(Array.isArray(legacy)&&legacy.length){await api('messages.import',{messages:legacy.slice(-500)});data.messages=(await api('messages')).items;}
    }
    state.desktop=data;state.messages=data.messages;
    $('#conversation-title').textContent=data.conversations.find(c=>c.id===data.active_conversation)?.title||'Conversa';
    $('#load-older').hidden=data.messages.length<100;
    $('#suggestions').replaceChildren(...data.suggestions.slice(0,2).map(item=>button(item.name,()=>send(item.command))));
    renderChat(state.messages,reconcile,state.desktop?.attachments||[]);setControls();
    try{localStorage.setItem('autowork.desktop.snapshot.v050',JSON.stringify({conversation:data.active_conversation,messages:data.messages.slice(-100)}));}catch{}
    renderPalette();
  })().finally(()=>{syncing=null;});return syncing;
}
async function reconcile(message){
  const value=await api('request.status',{id:message.request_id});
  if(value.state==='completed'){notice('Resultado original localizado. Nenhuma ação foi repetida.');await reload();}
  else notice(value.state==='not_found'?'Não há resultado registrado. O estado desta tentativa continua incerto; ela não foi repetida.':value.state==='running'?'A solicitação ainda está em processamento.':'Resultado incerto após interrupção. A automação não será repetida automaticamente.');
}
async function externalConsent(){
  const dialog=$('#external-dialog');dialog.showModal();
  return new Promise(resolve=>{
    let done=false;const finish=value=>{if(done)return;done=true;dialog.close();$('#attachment-local').removeEventListener('click',local);$('#attachment-authorize').removeEventListener('click',authorize);dialog.removeEventListener('cancel',cancel);resolve(value);};
    const local=()=>finish(false),authorize=()=>finish(true),cancel=()=>finish(null);
    $('#attachment-local').addEventListener('click',local);$('#attachment-authorize').addEventListener('click',authorize);dialog.addEventListener('cancel',cancel);
  });
}
async function send(text){
  text=String(text||'').trim();if(!text||state.busy||requestInFlight)return;
  if(state.connection!=='ready'){notice('Aguarde a reconexão. Seu texto permanece no campo.');return;}
  if(state.voiceRunning){notice('Desative o microfone antes de enviar texto. A captura e a síntese compartilham o mesmo áudio.');return;}
  const files=attachments.get();if(files.some(file=>file.status==='uploading')){notice('Aguarde o processamento local do anexo.');return;}
  requestInFlight=true;let allowExternal=false;
  try{if(files.length)allowExternal=await externalConsent();}finally{requestInFlight=false;}
  if(allowExternal===null)return;
  const requestId=crypto.randomUUID();state.busy=true;setControls();$('#command-form').setAttribute('aria-busy','true');
  const pending={id:requestId,request_id:requestId,role:'user',text,source:'text',status:'pending',created_at:new Date().toISOString()};
  state.messages.push(pending);renderChat(state.messages,reconcile,state.desktop?.attachments||[]);
  const ids=files.map(item=>item.id);$('#command-input').value='';$('#command-input').dispatchEvent(new Event('input'));attachments.clear();
  try{
    const result=await invoke('send_command',{texto:text,requestId,attachmentIds:ids,allowExternal});
    if(result.storage_warning)notice(result.storage_warning);
    await reload();
  }catch(error){pending.status='unknown';renderChat(state.messages,reconcile,state.desktop?.attachments||[]);notice(`Não foi possível confirmar o resultado: ${String(error)}`);}
  finally{state.busy=false;setControls();$('#command-form').setAttribute('aria-busy','false');}
}
async function showPage(page){
  if(!titles[page])return;state.page=page;
  for(const panel of document.querySelectorAll('[data-page-panel]'))panel.hidden=panel.dataset.pagePanel!==page;
  for(const item of document.querySelectorAll('[data-page]')){if(item.dataset.page===page)item.setAttribute('aria-current','page');else item.removeAttribute('aria-current');}
  $('#page-title').textContent=titles[page];graphics.setCoreVisible(page==='home'&&!document.body.classList.contains('core-hidden')&&!quick);
  try{if(page==='settings')await settings.show();else await pages.show(page);}catch(error){notice(error);}
}
async function selectConversation(id){await api('conversation.select',{id});attachments.clear();await reload();await showPage('home');$('#command-input').focus();}
async function newChat(){await api('conversation.new',{title:'Nova conversa'});attachments.clear();await reload();await showPage('home');$('#command-input').focus();}
async function toggleVoice(){
  if(state.connection!=='ready'||state.busy)return;
  try{snapshot(await invoke(state.voiceRunning?'stop_voice':'start_voice'));}catch(error){notice(`Microfone indisponível: ${String(error)}. O chat manual permanece disponível.`);}setControls();
}
function paletteItems(){return [...Object.entries(titles).map(([id,label])=>({label,action:()=>showPage(id)})),...(state.desktop?.suggestions||[]).map(item=>({label:item.name+' · '+item.command,action:()=>send(item.command)})),...(state.desktop?.favorites||[]).map(item=>({label:'★ '+item.name,action:()=>send(item.command)}))];}
function renderPalette(){const query=$('#palette-search').value.toLocaleLowerCase('pt-BR');$('#palette-results').replaceChildren(...paletteItems().filter(item=>item.label.toLocaleLowerCase('pt-BR').includes(query)).slice(0,30).map(item=>button(item.label,()=>{$('#command-palette').close();return item.action();})));}
function openPalette(){renderPalette();$('#command-palette').showModal();$('#palette-search').focus();}

for(const item of document.querySelectorAll('[data-page]'))item.addEventListener('click',()=>void showPage(item.dataset.page));
$('#new-chat').addEventListener('click',()=>void newChat().catch(notice));
$('#toggle-voice').addEventListener('click',()=>void toggleVoice());
$('#open-quick').addEventListener('click',()=>void invoke('open_quick').catch(notice));
$('#open-palette').addEventListener('click',openPalette);$('#close-palette').addEventListener('click',()=>$('#command-palette').close());$('#palette-search').addEventListener('input',renderPalette);
$('#command-palette').addEventListener('keydown',event=>{if(!['ArrowDown','ArrowUp'].includes(event.key))return;const options=[...$('#palette-results').querySelectorAll('button')];if(!options.length)return;event.preventDefault();let index=options.indexOf(document.activeElement);index=event.key==='ArrowDown'?(index+1)%options.length:(index-1+options.length)%options.length;options[index].focus();});
$('#collapse-sidebar').addEventListener('click',()=>{const collapsed=document.body.classList.toggle('sidebar-collapsed');$('#collapse-sidebar').setAttribute('aria-expanded',String(!collapsed));$('#collapse-sidebar').setAttribute('aria-label',collapsed?'Expandir barra lateral':'Recolher barra lateral');});
$('#toggle-core').addEventListener('click',()=>{const hidden=document.body.classList.toggle('core-hidden');$('#toggle-core').setAttribute('aria-pressed',String(hidden));$('#toggle-core').setAttribute('aria-label',hidden?'Exibir núcleo':'Ocultar núcleo');graphics.setCoreVisible(!hidden);});
$('#command-input').addEventListener('input',event=>{event.target.style.height='auto';event.target.style.height=`${Math.min(105,event.target.scrollHeight)}px`;$('#char-count').textContent=`${event.target.value.length} / 4000`;setControls();});
$('#command-input').addEventListener('keydown',event=>{if(event.key==='Enter'&&!event.shiftKey&&!event.isComposing){event.preventDefault();$('#command-form').requestSubmit();}});
$('#command-form').addEventListener('submit',event=>{event.preventDefault();void send($('#command-input').value).catch(notice);});
$('#cancel-task').addEventListener('click',()=>void api('task.cancel').then(result=>notice(result.mensagem)).catch(notice));
$('#load-older').addEventListener('click',()=>void(async()=>{const data=await api('messages',{before:String(state.messages[0]?.cursor||'')});const known=new Set(state.messages.map(m=>m.id));state.messages=[...data.items.filter(m=>!known.has(m.id)),...state.messages].slice(-500);renderChat(state.messages,reconcile,state.desktop?.attachments||[]);$('#load-older').hidden=data.items.length<100;})().catch(notice));
$('#export-chat').addEventListener('click',()=>void(async()=>{const data=await api('conversation.export',{id:state.desktop.active_conversation});download(`AUTOWORK_conversa_${state.desktop.active_conversation}.json`,data);})().catch(notice));
$('#rename-chat').addEventListener('click',()=>{if(!state.desktop)return;$('#edit-value').value=$('#conversation-title').textContent;$('#edit-dialog').returnValue='';$('#edit-dialog').showModal();});
$('#edit-dialog').addEventListener('close',()=>{if($('#edit-dialog').returnValue==='save')void api('conversation.rename',{id:state.desktop.active_conversation,title:$('#edit-value').value}).then(reload).catch(notice);});
document.addEventListener('keydown',event=>{if(matchesShortcut(event,settings.prefs.paletteShortcut)){event.preventDefault();if(!$('#command-palette').open)openPalette();return;}for(const favorite of state.desktop?.favorites||[]){if(matchesShortcut(event,favorite.shortcut)){event.preventDefault();void send(favorite.command).catch(notice);break;}}});
window.addEventListener('focus',()=>{if(state.connection==='ready')scheduleReload();});
renderChat(state.messages,reconcile,state.desktop?.attachments||[]);connection({state:'initializing'});
let unsubscribe=()=>{};
void subscribe(batch,connection,value=>graphics.setPaused(Boolean(value))).then(release=>{unsubscribe=release;return invoke('get_core_status');}).then(value=>{connection({state:value.ready?'ready':'partial'});snapshot(value);}).catch(error=>{connection({state:'disconnected'});$('#message-hint').textContent=String(error);});
window.addEventListener('beforeunload',()=>{unsubscribe();graphics.destroy();attachments.destroy();clearTimeout(refreshTimer);},{once:true});
if(quick){graphics.setCoreVisible(false);graphics.setParticles(false);$('#command-input').focus();}
