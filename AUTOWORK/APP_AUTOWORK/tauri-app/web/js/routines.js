import {api} from './bridge.js';
import {$,node,button,notice} from './dom.js';
const form = $('#routine-form');
const actionsInput = $('#routine-actions');
const actionsLabel = $('#routine-actions-label');
const actionsNotice = $('#routine-actions-note');
const saveButton = $('#routine-save');
const deleteDialog = $('#delete-routine-dialog');
let editing = null;
let routineToDelete = null;
let refreshInProgress;

function readForm() {
  return {
    title: $('#routine-title').value,
    description: $('#routine-description').value,
    due: $('#routine-due').value,
    reminder: Number($('#routine-reminder').value),
    recurrence: $('#routine-repeat').value,
    actionText: actionsInput.value,
  };
}

function editRoutine(item) {
  const due = item.due ? new Date(item.due) : null;
  $('#routine-title').value = item.title;
  $('#routine-description').value = item.description;
  $('#routine-due').value = due
    ? new Date(due.getTime() - due.getTimezoneOffset() * 60000).toISOString().slice(0, 16)
    : '';
  $('#routine-reminder').value = item.reminder;
  $('#routine-repeat').value = item.recurrence;
  const structured = item.actions.some(action => action.kind !== 'command');
  actionsInput.readOnly = structured;
  actionsInput.value = structured
    ? JSON.stringify(item.actions, null, 2)
    : item.actions.map(action => action.text).join('\n');
  actionsLabel.textContent = structured ? 'Ações do plano' : 'Ações: um comando por linha';
  actionsNotice.hidden = !structured;
  saveButton.textContent = 'Salvar alterações';
  editing = { item, original: readForm() };
  $('#routine-title').focus();
}

function resetForm() {
  form.reset();
  editing = null;
  actionsInput.readOnly = false;
  actionsLabel.textContent = 'Ações: um comando por linha';
  actionsNotice.hidden = true;
  saveButton.textContent = 'Salvar plano para revisão';
}

function refresh() {
  refreshInProgress ??= loadRoutines().finally(() => {
    refreshInProgress = undefined;
  });
  return refreshInProgress;
}

async function loadRoutines() {
  try{
    const data=await api('routines');
    $('#routine-list').replaceChildren(...data.items.map(item=>{
      const box=node('article');box.className='panel';box.append(node('h3',item.title),node('p',`${item.id} · ${item.state} · ${item.due?new Date(item.due).toLocaleString():'Sem horário'}`),node('p',item.description));
      const preview=node('pre',JSON.stringify(item.actions,null,2));box.append(preview,node('p',item.result||''));
      const change=async operation=>{await api('routine.change',{id:item.id,operation});await refresh();};
      if(item.state==='aguardando_confirmacao')box.append(button('Confirmar este plano',async()=>{try{await change('confirmar');}catch(e){notice(e);}}));
      if(!['executando','concluido','cancelado','incerto'].includes(item.state)){
        box.append(button('Cancelar',()=>change('cancelar').catch(notice)),button('Concluir tarefa',()=>change('concluir').catch(notice)));
        box.append(button('Editar plano', () => editRoutine(item)));
      }
      if (item.state === 'cancelado') {
        box.append(button('Excluir rotina', () => {
          routineToDelete = item.id;
          $('#delete-routine-name').textContent = item.title;
          deleteDialog.returnValue = '';
          deleteDialog.showModal();
        }));
      }
      if(['concluido','erro'].includes(item.state))box.append(button('Preparar desfazer movimentações',()=>change('desfazer').catch(notice)));
      return box;
    }));
    $('#alias-list').replaceChildren(...data.aliases.map(a=>node('p',`${a.name} · ${a.kind} · ${a.target}`)));
  }catch(e){notice(e);}
}
deleteDialog.addEventListener('close', async () => {
  const id = routineToDelete;
  routineToDelete = null;
  if (deleteDialog.returnValue !== 'delete') return;
  try {
    await api('routine.change', {id, operation: 'excluir'});
    if (editing?.item.id === id) resetForm();
    await refreshInProgress;
    await refresh();
  } catch (error) {
    notice(error);
  }
});
$('#routine-refresh').addEventListener('click',refresh);
$('#routine-plan').addEventListener('submit',async e=>{e.preventDefault();try{await api('routine.plan',{text:$('#routine-request').value});await refresh();}catch(err){notice(err);}});
form.addEventListener('submit', async event => {
  event.preventDefault();
  const currentEdit = editing;
  const original = currentEdit?.original;
  const draft = readForm();
  const { title, description, due, reminder, recurrence, actionText } = draft;
  try {
    const titleOnly = original && Object.entries(draft).every(
      ([field, value]) => field === 'title' || value === original[field],
    );
    if (titleOnly) {
      if (title !== original.title) {
        await api('routine.change', { id: currentEdit.item.id, operation: 'renomear', title });
      }
    } else {
      const keepActions = original && (actionsInput.readOnly || actionText === original.actionText);
      const keepDue = original && due === original.due;
      await api('routine.save', {
        id: currentEdit?.item.id ?? null,
        title,
        description,
        due: keepDue ? currentEdit.item.due : due ? new Date(due).toISOString() : null,
        recurrence,
        reminder,
        actions: keepActions
          ? currentEdit.item.actions
          : actionText.split('\n').filter(text => text.trim()).map(text => ({ kind: 'command', text })),
      });
    }
    if (editing === currentEdit) resetForm();
    await refresh();
  } catch (error) {
    notice(error);
  }
});
$('#alias-form').addEventListener('submit',async e=>{e.preventDefault();try{await api('routine.alias',{name:$('#alias-name').value,kind:$('#alias-kind').value,target:$('#alias-target').value,program:$('#alias-program').value});await refresh();}catch(err){notice(err);}});
document.querySelector('[data-page="routines"]').addEventListener('click',refresh);
setInterval(()=>{if(!$('#page-routines').hidden)void refresh();},10000);
