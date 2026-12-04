from datetime import datetime,timedelta,timezone
from unittest.mock import Mock
import json
import pytest
from core.agenda_local import AgendaLocal,horario
from core.acoes_locais import organizacao,executar,planejar,fingerprint

@pytest.fixture
def agenda(tmp_path):
    clock=Mock(return_value=datetime(2026,12,4,10,tzinfo=timezone(timedelta(hours=-3))))
    a=AgendaLocal(tmp_path,Mock(return_value={'status':'sucesso'}),clock)
    yield a
    a.stop.set();a.db.close()

@pytest.mark.parametrize('text,seconds', [('Daqui a um minuto abra Chrome',60),('Abra Chrome em cinco minutos',300),('Daqui a meia hora abra Chrome',1800),('Hoje às 18 horas abra Chrome',28800),('Amanhã às 14 horas abra Chrome',100800)])
def test_horarios(agenda,text,seconds):
    due,command=horario(text,agenda.clock());assert (due-agenda.clock()).total_seconds()==seconds;assert 'Chrome' in command

def test_confirmacao_edicao_e_cancelamento(agenda):
    a=agenda.save('Trabalho',[{'kind':'command','text':'abra chrome'}]);assert a['state']=='aguardando_confirmacao'
    agenda.execute.assert_not_called()
    agenda.update(a['id'],'confirmar');agenda.execute.assert_called_once_with('abra chrome')
    agenda.run(a['id']);assert agenda.execute.call_count==1
    with pytest.raises(ValueError):agenda.update(a['id'],'cancelar')

def test_tarefa_editar_concluir_e_persistir(tmp_path):
    a=AgendaLocal(tmp_path,Mock());r=a.save('Estudar');a.save('Estudar Python',id=r['id']);a.db.close()
    a=AgendaLocal(tmp_path,Mock());assert a.list()[0]['title']=='Estudar Python';a.update(r['id'],'concluir');assert a.list()[0]['state']=='concluido';a.db.close()

def test_agendar_cancelar_e_ambiguidade(agenda):
    due=(agenda.clock()+timedelta(minutes=1)).isoformat()
    a=agenda.save('A',due=due);b=agenda.save('B',due=due)
    assert agenda.handle('Cancele essa ação')['status']=='falha'
    agenda.update(a['id'],'confirmar');agenda.update(a['id'],'cancelar');agenda.clock.return_value+=timedelta(minutes=2);agenda.tick();agenda.execute.assert_not_called()

def test_recorrencia_e_duplicidade(agenda):
    a=agenda.save('Rotina',[{'kind':'command','text':'abra chrome'}],(agenda.clock()+timedelta(seconds=1)).isoformat(),'diaria');agenda.update(a['id'],'confirmar')
    agenda.clock.return_value+=timedelta(seconds=1);agenda.tick();agenda.tick();assert agenda.execute.call_count==1
    assert len(agenda.list())==2 and any(r['state']=='pendente' for r in agenda.list())

def test_atrasada_reabertura_e_suspensao(tmp_path,agenda):
    a=agenda.save('Agendada',due=(agenda.clock()+timedelta(seconds=1)).isoformat());agenda.update(a['id'],'confirmar');agenda.clock.return_value+=timedelta(minutes=1);agenda.tick();assert agenda.list()[0]['state']=='atrasado'
    with pytest.raises(ValueError):agenda.update(a['id'],'confirmar')
    agenda.execute.assert_not_called()

def test_perguntas_e_fechamento_confirmado(agenda):
    assert agenda.handle('Como faço para abrir o Chrome?') is None
    r=agenda.handle('Feche o Chrome');assert 'Plano' in r['mensagem'];agenda.execute.assert_not_called()

def test_alias_de_projeto(tmp_path,agenda):
    exe=tmp_path/'editor.exe';exe.write_bytes(b'exemplo');agenda.alias('meu projeto','projeto',str(tmp_path),str(exe));r=agenda.handle('Abra meu projeto');assert 'Plano' in r['mensagem'];agenda.execute.assert_not_called()

def test_organizacao_e_desfazer(tmp_path,agenda):
    d=tmp_path/'Downloads';d.mkdir();(d/'teste.txt').write_text('ficticio');a=agenda.save('Organizar',[organizacao(d)])
    assert (d/'teste.txt').exists();agenda.update(a['id'],'confirmar');assert (d/'Documentos/teste.txt').exists()
    undo=agenda.update(a['id'],'desfazer');agenda.update(undo['id'],'confirmar');assert (d/'teste.txt').read_text()=='ficticio'

@pytest.mark.parametrize('change',['source','destination','folder'])
def test_previa_imutavel_sem_sobrescrita(tmp_path,change):
    (tmp_path/'a.txt').write_text('A');action=organizacao(tmp_path)
    if change=='source':(tmp_path/'a.txt').write_text('B')
    if change=='destination':(tmp_path/'Documentos').mkdir();(tmp_path/'Documentos/a.txt').write_text('B')
    if change=='folder':(tmp_path/'b.txt').write_text('B')
    with pytest.raises(ValueError):executar(action)
    assert (tmp_path/'a.txt').exists()

def test_undo_conflito(tmp_path,agenda):
    d=tmp_path/'Downloads';d.mkdir();(d/'a.txt').write_text('A');a=agenda.save('Organizar',[organizacao(d)]);agenda.update(a['id'],'confirmar');(d/'Documentos/a.txt').write_text('alterado');undo=agenda.update(a['id'],'desfazer');r=agenda.update(undo['id'],'confirmar');assert r['state']=='erro';assert not (d/'a.txt').exists()

def test_permissao_e_falha_parcial(tmp_path,monkeypatch):
    (tmp_path/'a.txt').write_text('A');action=organizacao(tmp_path)
    from pathlib import Path
    old=Path.open
    def locked(self,*args,**kwargs):
        if args and args[0]=='xb':raise PermissionError('teste de permissão')
        return old(self,*args,**kwargs)
    monkeypatch.setattr(Path,'open',locked);r=executar(action);assert r['status']=='falha';assert (tmp_path/'a.txt').exists()

@pytest.mark.parametrize('command,target',[('Desligue o computador daqui a 30 minutos','shutdown'),('Reinicie o computador às 22 horas','restart')])
def test_energia_sem_acionar_windows(agenda,monkeypatch,command,target):
    system=Mock();monkeypatch.setattr('core.acoes_locais.subprocess.run',system)
    r=agenda.handle(command);assert 'Plano' in r['mensagem'];system.assert_not_called()
    a=agenda.list()[0];assert a['actions'][0]['target']==target;agenda.update(a['id'],'confirmar');agenda.update(a['id'],'cancelar');system.assert_not_called()

def test_criacao_natural(agenda):
    r=agenda.handle('Crie uma rotina de programação amanhã às 15h. Abra o Chrome e o VS Code.')
    assert 'Plano' in r['mensagem'];a=agenda.list()[0];assert a['actions'][0]['text'].startswith('Abra');assert a['due']

def test_busca_unica_ambigua_sem_varrer_computador(tmp_path):
    (tmp_path/'estudo.txt').write_text('A')
    a=planejar(f'Procure "estudo" em "{tmp_path}"',[]);assert a['kind']=='open'
    (tmp_path/'estudo2.txt').write_text('B')
    with pytest.raises(ValueError,match='Escolha'):planejar(f'Procure "estudo" em "{tmp_path}"',[])

@pytest.mark.parametrize('verb',['Copie','Mova','Renomeie'])
def test_operacoes_unitarias_com_previa(tmp_path,verb):
    source=tmp_path/'a.txt';dest=tmp_path/'b.txt';source.write_text('A')
    action=planejar(f'{verb} "{source}" para "{dest}"',[])
    assert not dest.exists();assert executar(action)['status']=='sucesso';assert dest.read_text()=='A'
    assert source.exists()==(verb=='Copie')

def test_chamada_energia_simulada_depois_confirmacao(agenda,monkeypatch):
    system=Mock();monkeypatch.setattr('core.acoes_locais.subprocess.run',system)
    a=agenda.save('Desligar',[{'kind':'power','target':'shutdown'}]);system.assert_not_called()
    agenda.update(a['id'],'confirmar');assert system.call_count==1
    assert '/f' not in system.call_args.args[0] and system.call_args.kwargs['shell'] is False

def test_timezone_e_tarefa_atrasada_em_reinicio(tmp_path):
    clock=Mock(return_value=datetime(2026,12,4,10,tzinfo=timezone(timedelta(hours=-3))))
    a=AgendaLocal(tmp_path,Mock(),clock);r=a.save('UTC',due='2026-12-04T13:01:00+00:00');a.update(r['id'],'confirmar');a.db.close()
    clock.return_value+=timedelta(minutes=2);a=AgendaLocal(tmp_path,Mock(),clock)
    assert a.list()[0]['state']=='atrasado';a.execute.assert_not_called();a.db.close()
