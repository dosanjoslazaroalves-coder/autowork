import {api} from './bridge.js';
import {$,node,button,notice} from './dom.js';
let loading=false;
async function refresh(){
  if(loading)return;loading=true;
  try{
    const data=await api('routines');
    $('#routine-list').replaceChildren(...data.items.map(item=>{
      const box=node('article');box.className='panel';box.append(node('h3',item.title),node('p',`${item.id} · ${item.state} · ${item.due?new Date(item.due).toLocaleString():'Sem horário'}`),node('p',item.description));
      const preview=node('pre',JSON.stringify(item.actions,null,2));box.append(preview,node('p',item.result||''));
      const change=async operation=>{await api('routine.change',{id:item.id,operation});await refresh();};
      if(item.state==='aguardando_confirmacao')box.append(button('Confirmar este plano',async()=>{try{await change('confirmar');}catch(e){notice(e);}}));
      if(!['executando','concluido','cancelado','incerto'].includes(item.state)){
        box.append(button('Cancelar',()=>change('cancelar').catch(notice)),button('Concluir tarefa',()=>change('concluir').catch(notice)));
        box.append(button('Editar plano',()=>{$('#routine-id').value=item.id;$('#routine-title').value=item.title;$('#routine-description').value=item.description;$('#routine-repeat').value=item.recurrence;$('#routine-actions').value=item.actions.map(a=>a.text||'').join('\n');$('#routine-due').value=item.due?new Date(new Date(item.due).getTime()-new Date(item.due).getTimezoneOffset()*60000).toISOString().slice(0,16):'';notice('Editar ações de arquivo exige nova prévia pelo campo de pedido.');}));
      }
      if(['concluido','erro'].includes(item.state))box.append(button('Preparar desfazer movimentações',()=>change('desfazer').catch(notice)));
      return box;
    }));
    $('#alias-list').replaceChildren(...data.aliases.map(a=>node('p',`${a.name} · ${a.kind} · ${a.target}`)));
  }catch(e){notice(e);}finally{loading=false;}
}
$('#routine-refresh').addEventListener('click',refresh);
$('#routine-plan').addEventListener('submit',async e=>{e.preventDefault();try{await api('routine.plan',{text:$('#routine-request').value});await refresh();}catch(err){notice(err);}});
$('#routine-form').addEventListener('submit',async e=>{e.preventDefault();try{
  await api('routine.save',{id:$('#routine-id').value||null,title:$('#routine-title').value,description:$('#routine-description').value,due:$('#routine-due').value?new Date($('#routine-due').value).toISOString():null,recurrence:$('#routine-repeat').value,reminder:Number($('#routine-reminder')?.value||0),actions:$('#routine-actions').value.split('\n').filter(x=>x.trim()).map(text=>({kind:'command',text}))});$('#routine-form').reset();await refresh();
}catch(err){notice(err);}});
$('#alias-form').addEventListener('submit',async e=>{e.preventDefault();try{await api('routine.alias',{name:$('#alias-name').value,kind:$('#alias-kind').value,target:$('#alias-target').value,program:$('#alias-program').value});await refresh();}catch(err){notice(err);}});
document.querySelector('[data-page="routines"]').addEventListener('click',refresh);
setInterval(()=>{if(!$('#page-routines').hidden)void refresh();},10000);
