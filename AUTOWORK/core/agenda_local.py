"""Agenda SQLite local. Confirmações vinculam-se ao plano persistido, nunca à IA."""
import json
import logging
import re
import sqlite3
import threading
import unicodedata
from datetime import datetime, timedelta
from pathlib import Path
from uuid import uuid4


logger = logging.getLogger(__name__)


def chave(texto):
    return ''.join(c for c in unicodedata.normalize('NFD', texto.casefold()) if unicodedata.category(c) != 'Mn')


def _validate_title(title):
    if not isinstance(title, str) or not title.strip() or len(title) > 200:
        raise ValueError('Informe um nome de até 200 caracteres.')


def horario(texto, agora=None):
    agora = agora or datetime.now().astimezone()
    t = chave(texto)
    numeros = {'um': 1, 'uma': 1, 'dois': 2, 'duas': 2, 'tres': 3, 'quatro': 4, 'cinco': 5, 'dez': 10, 'quinze': 15, 'trinta': 30}
    m = re.search(r'\b(?:daqui a|em) (\d+|meia|\w+) (segundos?|minutos?|horas?)\b', t)
    if m:
        n = float(m[1]) if m[1].isdigit() else .5 if m[1] == 'meia' else numeros.get(m[1])
        if n is None: raise ValueError('Informe o intervalo em números.')
        return agora + timedelta(seconds=n * (3600 if m[2].startswith('hora') else 60 if m[2].startswith('minuto') else 1)), texto[:m.start()].strip(' .') + ' ' + texto[m.end():].strip(' .')
    m = re.search(r'\b(?:(hoje|amanha)\s+)?as\s+(\d{1,2})(?::(\d{2})|h(\d{2})?)?(?:\s*horas?)?\b', t)
    if m:
        h, minuto = int(m[2]), int(m[3] or m[4] or 0)
        if h > 23 or minuto > 59: raise ValueError('Horário inválido.')
        alvo = (agora + timedelta(days=m[1] == 'amanha')).replace(hour=h, minute=minuto, second=0, microsecond=0)
        if alvo <= agora: raise ValueError('Horário já passou. Informe explicitamente outro dia.')
        return alvo, (texto[:m.start()] + texto[m.end():]).strip(' .')
    return None, texto


class AgendaLocal:
    def __init__(self, directory, execute, clock=None):
        self.clock = clock or (lambda: datetime.now().astimezone())
        self.execute = execute
        self.lock = threading.RLock()
        self._execution_lock = threading.Lock()
        self._ready_condition = threading.Condition(self.lock)
        # Keep queued routines pending in SQLite until execution starts. On
        # restart, overdue pending routines still require a new confirmation.
        self._ready: dict[str, None] = {}
        self.executing = threading.local()
        self.stop = threading.Event()
        self.thread = None
        self.worker = None
        self.last_tick = self.clock()
        if directory: Path(directory).mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(Path(directory)/'agenda.sqlite3') if directory else ':memory:', check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.execute('CREATE TABLE IF NOT EXISTS agenda (id TEXT PRIMARY KEY, title TEXT, description TEXT, due TEXT, recurrence TEXT, reminder INTEGER, actions TEXT, state TEXT, result TEXT)')
        self.db.execute('CREATE TABLE IF NOT EXISTS aliases (name TEXT PRIMARY KEY, kind TEXT, target TEXT, program TEXT)')
        with self.db:
            self.db.execute("UPDATE agenda SET state='incerto', result='Interrompido; não será repetido automaticamente' WHERE state='executando'")
            for row in self.db.execute("SELECT id,due FROM agenda WHERE state='pendente' AND due IS NOT NULL").fetchall():
                if datetime.fromisoformat(row['due']) <= self.last_tick:self.db.execute("UPDATE agenda SET state='atrasado' WHERE id=?",(row['id'],))

    def list(self):
        with self.lock: return [dict(r) | {'actions': json.loads(r['actions'])} for r in self.db.execute('SELECT * FROM agenda ORDER BY due,id')]

    def save(self, title, actions=None, due=None, recurrence='', description='', reminder=0, id=None):
        _validate_title(title)
        if recurrence not in ('', 'diaria', 'semanal'): raise ValueError('Repetição: diária ou semanal.')
        if not 0 <= int(reminder) <= 10080:raise ValueError('Antecedência deve estar entre 0 e 10080 minutos.')
        if recurrence and not due:raise ValueError('Rotina recorrente exige data/hora inicial.')
        if due:
            due = datetime.fromisoformat(due)
            if due.tzinfo is None: due = due.astimezone()
            due = due.astimezone(self.clock().tzinfo)
            if due <= self.clock(): raise ValueError('Data já passou; informe uma data futura.')
        actions = actions or []
        if not isinstance(actions, list) or len(actions) > 30: raise ValueError('Até 30 ações por rotina.')
        for a in actions:
            if set(a) - {'kind','text','target','program','operations'} or a.get('kind') not in ('command','open','power','files','undo'): raise ValueError('Ação inválida.')
            if a['kind'] == 'command' and not str(a.get('text','')).strip(): raise ValueError('Comando vazio.')
        identificador = id or str(uuid4())
        with self.lock:
            with self.db:
                old = self.db.execute('SELECT state FROM agenda WHERE id=?', (identificador,)).fetchone()
                if id and (not old or old['state'] in ('executando','concluido','cancelado')): raise ValueError('Tarefa inexistente ou finalizada.')
                self.db.execute('INSERT OR REPLACE INTO agenda VALUES (?,?,?,?,?,?,?,?,?)', (identificador,title,description,due.isoformat() if due else None,recurrence,int(reminder),json.dumps(actions,ensure_ascii=False),'aguardando_confirmacao',''))
            self._ready.pop(identificador, None)
        return next(r for r in self.list() if r['id'] == identificador)

    def rename(self, id, title):
        _validate_title(title)
        with self.lock, self.db:
            row = self.db.execute('SELECT state FROM agenda WHERE id=?', (id,)).fetchone()
            if not row or row['state'] in ('executando', 'concluido', 'cancelado', 'incerto'):
                raise ValueError('Tarefa inexistente ou indisponível para edição.')
            self.db.execute('UPDATE agenda SET title=? WHERE id=?', (title, id))
            return {'id': id, 'state': row['state']}

    def update(self, id, operation):
        if operation == 'excluir':
            with self.lock, self.db:
                deleted = self.db.execute(
                    "DELETE FROM agenda WHERE id=? AND state='cancelado'", (id,),
                ).rowcount
                if not deleted:
                    raise ValueError('Só é possível excluir rotinas canceladas.')
                self._ready.pop(id, None)
            return {'id': id, 'state': 'excluido'}

        if operation == 'desfazer':
            row=next((r for r in self.list() if r['id']==id),None)
            if not row or row['state'] not in ('concluido','erro'):raise ValueError('Organização concluída não encontrada.')
            operations=[]
            for result in json.loads(row['result'] or '[]'):
                for item in result.get('items',[]):
                    if item.get('status')=='sucesso' and item.get('operation')=='move':
                        operations.append({'source':item['destination'],'destination':item['source'],'fingerprint':item['fingerprint'],'operation':'move'})
            if not operations:raise ValueError('Nenhuma movimentação reversível neste registro.')
            return self.save('Desfazer '+row['title'],[{'kind':'files','operations':operations}])
        with self.lock:
            with self.db:
                row = self.db.execute('SELECT * FROM agenda WHERE id=?', (id,)).fetchone()
                if not row: raise ValueError('Tarefa não encontrada.')
                if row['state'] in ('executando','concluido','cancelado','incerto'): raise ValueError('Operação não é cancelável/editável neste estado.')
                state = {'confirmar':'pendente','cancelar':'cancelado','concluir':'concluido','adiar':'aguardando_confirmacao'}.get(operation)
                if not state: raise ValueError('Operação inválida.')
                if operation == 'confirmar' and row['state'] == 'atrasado': raise ValueError('Ação atrasada: edite o horário e confirme novamente.')
                self.db.execute('UPDATE agenda SET state=? WHERE id=?', (state,id))
            if state != 'pendente':
                self._ready.pop(id, None)
        if operation == 'confirmar' and not row['due']:
            expected_plan = dict(row) | {'state': 'pendente'}
            del expected_plan['title']
            return self.run(id, expected_plan=expected_plan)
        return {'id':id,'state':state}

    def run(self, id=None, *, expected_plan=None):
        """Run a confirmed plan by ID, or take the next scheduled plan."""
        with self._execution_lock:
            with self.lock:
                if id is None:
                    id = next(iter(self._ready), None)
                if id is None or self.stop.is_set():
                    return {'state': 'ignorado'}
                if expected_plan is not None:
                    current = self.db.execute('SELECT * FROM agenda WHERE id=?', (id,)).fetchone()
                    if current is None or any(current[key] != value for key, value in expected_plan.items()):
                        return {'state': 'ignorado'}
                with self.db:
                    claimed = self.db.execute(
                        "UPDATE agenda SET state='executando' WHERE id=? AND state='pendente'",
                        (id,),
                    ).rowcount
                    if claimed:
                        row = self.db.execute('SELECT * FROM agenda WHERE id=?', (id,)).fetchone()
                self._ready.pop(id, None)
            if not claimed:
                return {'state': 'ignorado'}
            return self._execute_claimed(id, row)

    def _execute_claimed(self, id, row):
        results = []
        self.executing.value = True
        try:
            for action in json.loads(row['actions']):
                try:
                    if action['kind'] == 'command': result = self.execute(action['text'])
                    else:
                        from core.acoes_locais import executar
                        result = executar(action)
                    results.append(result)
                except Exception as e: results.append({'status':'falha','mensagem':str(e)})
            state = 'concluido' if all(r.get('status') == 'sucesso' for r in results) else 'erro'
        finally: self.executing.value = False
        with self.lock, self.db:
            self.db.execute('UPDATE agenda SET state=?,result=? WHERE id=?',(state,json.dumps(results,ensure_ascii=False),id))
        if row['recurrence'] and state == 'concluido':
            next_due = datetime.fromisoformat(row['due']) + timedelta(days=7 if row['recurrence']=='semanal' else 1)
            while next_due <= self.clock(): next_due += timedelta(days=7 if row['recurrence']=='semanal' else 1)
            new = self.save(row['title'],json.loads(row['actions']),next_due.isoformat(),row['recurrence'],row['description'],row['reminder'])
            # Only non-destructive command/open routines recur without a fresh preview.
            if all(a['kind'] in ('command','open') and not re.search(r'\b(feche|fechar|deslig|reinici)',chave(a.get('text',''))) for a in new['actions']):
                with self.lock,self.db: self.db.execute("UPDATE agenda SET state='pendente' WHERE id=?",(new['id'],))
        return {'id':id,'state':state,'results':results}

    def tick(self):
        with self._ready_condition:
            now = self.clock()
            resumed = now - self.last_tick > timedelta(seconds=5)
            ready = []
            with self.db:
                rows = self.db.execute(
                    "SELECT id, title, due, reminder, result FROM agenda "
                    "WHERE state='pendente' AND due IS NOT NULL ORDER BY julianday(due), id"
                ).fetchall()
                for row in rows:
                    id = row['id']
                    if id in self._ready:
                        continue
                    due = datetime.fromisoformat(row['due'])
                    if row['reminder'] > 0 and not row['result'] and now >= due - timedelta(minutes=row['reminder']):
                        self.db.execute('UPDATE agenda SET result=? WHERE id=?', ('Lembrete: ' + row['title'], id))
                    if due > now:
                        continue
                    if resumed or now - due > timedelta(seconds=5):
                        self.db.execute("UPDATE agenda SET state='atrasado' WHERE id=?", (id,))
                    else:
                        ready.append(id)
            self.last_tick = now
            if ready:
                self._ready.update(dict.fromkeys(ready))
                self._ready_condition.notify()

    def _poll_schedule(self):
        while not self.stop.wait(1):
            try:
                self.tick()
            except Exception:
                logger.exception('Erro ao verificar os horários da agenda')

    def _run_schedule(self):
        while not self.stop.is_set():
            with self._ready_condition:
                self._ready_condition.wait_for(lambda: self._ready or self.stop.is_set(), timeout=1)
                ready = bool(self._ready)
            if ready:
                try:
                    self.run()
                except Exception:
                    logger.exception('Erro ao executar rotina agendada')

    def start(self):
        with self.lock:
            if self.thread is not None:
                return
            self.thread = threading.Thread(target=self._poll_schedule, daemon=True, name='agenda-local')
            self.worker = threading.Thread(target=self._run_schedule, daemon=True, name='agenda-worker')
            self.thread.start()
            self.worker.start()

    def aliases(self):
        with self.lock: return [dict(r) for r in self.db.execute('SELECT * FROM aliases ORDER BY name')]

    def alias(self,name,kind,target,program=''):
        if not name.strip() or len(name)>100:raise ValueError('Apelido deve ter de 1 a 100 caracteres.')
        from core.acoes_locais import validar_alvo
        validar_alvo(kind,target,program)
        with self.lock,self.db: self.db.execute('INSERT INTO aliases VALUES (?,?,?,?) ON CONFLICT(name) DO UPDATE SET kind=excluded.kind,target=excluded.target,program=excluded.program',(chave(name),kind,target,program))

    def handle(self,text):
        if getattr(self.executing,'value',False): return None
        t = chave(text)
        if re.match(r'^(como|explique|nao|nunca)\b',t) or re.search(r'\b(explicar|ensinar|significa)\b',t): return None
        def response(message, ok=True): return {'tipo':'informacao','acao':'agenda_local','status':'sucesso' if ok else 'falha','mensagem':message,'falar':True}
        if re.search(r'\b(quais|liste|listar|mostre)\b.*\b(agend|rotina|tarefa|lembrete)',t):
            rows=self.list();day=self.clock().date()+timedelta(days='amanha' in t) if 'hoje' in t or 'amanha' in t else None
            explicit=re.search(r'\b\d{4}-\d{2}-\d{2}\b',t)
            if explicit:
                try:day=datetime.fromisoformat(explicit[0]).date()
                except ValueError:return response('Data inválida.',False)
            if day:rows=[r for r in rows if r['due'] and datetime.fromisoformat(r['due']).date()==day]
            if 'pendente' in t:rows=[r for r in rows if r['state'] in ('pendente','aguardando_confirmacao','atrasado')]
            return response('\n'.join(f"{r['id']}: {r['title']} — {r['due'] or 'sem horário'} — {r['state']}" for r in rows) or 'Nenhuma tarefa neste período.')
        if t.startswith('detalhes '):
            rows=[r for r in self.list() if r['id']==t.split()[-1]]
            return response(json.dumps(rows[0],ensure_ascii=False) if rows else 'Informe um ID válido.',bool(rows))
        m=re.match(r'^(confirme|confirmar|cancele|cancelar|conclua|concluir|desfaca|desfazer)\s+(?:a acao |a tarefa |o agendamento |essa acao )?(.*)$',t)
        if m:
            undo=m[1].startswith('desf')
            power='shutdown' if 'desligamento' in m[2] else 'restart' if 'reinicio' in m[2] else None
            candidates=[r for r in self.list() if (r['state'] in ('concluido','erro') if undo else r['state'] not in ('concluido','cancelado','erro','incerto')) and (not m[2] or m[2] in (chave(r['title']),r['id']) or (power and any(a.get('target')==power for a in r['actions'])))]
            if len(candidates)!=1:return response('Informe o ID de uma única ação na tela Rotinas.',False)
            try:return response(str(self.update(candidates[0]['id'],'desfazer' if undo else 'confirmar' if m[1].startswith('confirm') else 'concluir' if m[1].startswith('conclu') else 'cancelar')))
            except ValueError as e:return response(str(e),False)
        try: due,command=horario(text,self.clock())
        except ValueError as e:return response(str(e),False)
        creation=re.match(r'^(?:crie|criar)\s+(?:uma?\s+)?(?:rotina|tarefa|compromisso|lembrete)\s+(.+)$',command.strip(),re.I)
        if creation:
            parts=re.split(r'\.\s+',creation[1],maxsplit=1)
            recurrence='diaria' if re.search(r'\b(todo dia|diariamente)\b',t) else 'semanal' if 'semanalmente' in t else ''
            if recurrence and not due:return response('Informe data e horário da primeira ocorrência.',False)
            actions=[{'kind':'command','text':parts[1]}] if len(parts)>1 else []
            item=self.save(parts[0].strip(),actions,due.isoformat() if due else None,recurrence)
            return response(f"Plano {item['id']}: {item['title']}. Confira as ações e o horário na tela Rotinas e confirme o ID. Ainda não foi ativado.")
        from core.acoes_locais import planejar
        try: action=planejar(command.strip(),self.aliases())
        except (ValueError,OSError) as e:return response(str(e),False)
        if action is None and due: action={'kind':'command','text':command.strip()}
        if action is None and re.match(r'^(crie|criar|lembre|lembrete|tarefa|rotina)\b',t):action=[]
        if action is None:return None
        actions=action if isinstance(action,list) else [action]
        item=self.save(command.strip(),actions,due.isoformat() if due else None,'diaria' if 'todo dia' in t or 'diariamente' in t else 'semanal' if 'semanalmente' in t else '')
        return response(f"Plano {item['id']}: {item['title']}. Horário: {item['due'] or 'após confirmação'}. Confira a prévia na tela Rotinas e diga confirme {item['id']}. Nada foi executado.")
