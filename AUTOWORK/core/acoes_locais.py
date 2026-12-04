"""Ações específicas de arquivo/sistema, executadas somente após confirmação."""
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess


def fingerprint(path):
    p=Path(path)
    if not p.is_file() or p.is_symlink(): raise ValueError('Arquivo ausente ou link não permitido.')
    with p.open('rb') as f: digest=hashlib.file_digest(f,'sha256').hexdigest()
    return {'size':p.stat().st_size,'hash':digest}


def validar_alvo(kind,target,program=''):
    if kind=='site':
        from urllib.parse import urlparse
        u=urlparse(target)
        if u.scheme not in ('http','https') or not u.hostname or u.username: raise ValueError('URL HTTP/HTTPS inválida.')
    elif kind in ('pasta','arquivo','projeto','app'):
        p=Path(target)
        if not p.is_absolute() or not p.exists(): raise ValueError('Informe um caminho absoluto existente.')
        if kind=='app' and p.suffix.lower()!='.exe': raise ValueError('Aplicativo deve ser um executável .exe.')
        if kind=='projeto' and (not Path(program).is_absolute() or Path(program).suffix.lower()!='.exe' or not Path(program).is_file()): raise ValueError('Selecione um executável compatível para o projeto.')
    else: raise ValueError('Tipo de apelido inválido.')


def organizacao(directory):
    root=Path(directory).resolve()
    if not root.is_dir():raise ValueError('Pasta não encontrada.')
    categories={'.pdf':'Documentos','.txt':'Documentos','.docx':'Documentos','.xlsx':'Documentos','.csv':'Documentos','.jpg':'Imagens','.jpeg':'Imagens','.png':'Imagens','.gif':'Imagens','.mp4':'Videos','.mkv':'Videos','.mp3':'Audios','.wav':'Audios','.zip':'Compactados','.rar':'Compactados','.7z':'Compactados','.exe':'Instaladores','.msi':'Instaladores'}
    operations=[]
    for p in sorted(root.iterdir()):
        if p.is_file() and not p.is_symlink():operations.append({'source':str(p),'destination':str(root/categories.get(p.suffix.lower(),'Outros')/p.name),'fingerprint':fingerprint(p),'operation':'move'})
    return {'kind':'files','target':str(root),'operations':operations}


def planejar(text,aliases):
    from core.agenda_local import chave
    t=chave(text).strip()
    for a in aliases:
        if t in ('abra '+a['name'],'abrir '+a['name'],'abra o '+a['name'],'abra a '+a['name']):return {'kind':'open','target':a['target'],'program':a['program']}
    if re.match(r'^(desligue|desligar|reinicie|reiniciar)\b',t):return {'kind':'power','target':'restart' if t.startswith('reini') else 'shutdown'}
    if re.search(r'\b(feche|fechar|encerre|fecha)\b',t):return {'kind':'command','text':text}
    if t in ('organize meus downloads','organizar downloads','organize downloads'):return organizacao(Path.home()/'Downloads')
    m=re.match(r'^(?:abra|abrir) (?:a pasta |meus |minhas )?(downloads|documentos|imagens)$',t)
    if m:return {'kind':'open','target':str(Path.home()/{'downloads':'Downloads','documentos':'Documents','imagens':'Pictures'}[m[1]]),'program':''}
    m=re.match(r'^(copie|mova|renomeie)\s+"([^"]+)"\s+para\s+"([^"]+)"$',text,re.I)
    if m:
        source=Path(m[2]);dest=Path(m[3])
        if not source.is_absolute() or not dest.is_absolute():raise ValueError('Informe caminhos absolutos entre aspas.')
        if dest.is_dir():dest/=source.name
        return {'kind':'files','operations':[{'source':str(source),'destination':str(dest),'fingerprint':fingerprint(source),'operation':'copy' if m[1].lower()=='copie' else 'move'}]}
    m=re.match(r'^(?:procure|busque|encontre)\s+"([^"]+)"\s+em\s+"([^"]+)"$',text,re.I)
    if m:
        root=Path(m[2])
        if not root.is_absolute() or not root.is_dir():raise ValueError('Informe uma pasta de busca absoluta existente.')
        results=[]
        for base,dirs,files in os.walk(root,followlinks=False):
            dirs[:]=[d for d in dirs if not Path(base,d).is_symlink()]
            for name in files:
                if chave(m[1]) in chave(name):results.append(str(Path(base,name)))
                if len(results)>=100:break
            if len(results)>=100:break
        # Searching never opens an ambiguous result automatically.
        return {'kind':'open','target':results[0],'program':''} if len(results)==1 else (_ for _ in ()).throw(ValueError('Escolha um arquivo pelo caminho completo: '+ '; '.join(results) if results else 'Nenhum arquivo encontrado.'))
    return None


def executar(action):
    kind=action['kind']
    if kind=='power':
        if os.name!='nt':raise ValueError('Ação disponível somente no Windows.')
        if action.get('target') not in ('shutdown','restart'):raise ValueError('Ação de energia inválida.')
        subprocess.run([str(Path(os.environ['SystemRoot'])/'System32/shutdown.exe'),'/r' if action['target']=='restart' else '/s','/t','0'],check=True,shell=False)
        return {'status':'sucesso','mensagem':'Pedido enviado ao Windows; não há garantia de cancelamento após o envio.'}
    if kind=='open':
        target=action['target'];program=action.get('program')
        if program:
            validar_alvo('projeto',target,program);subprocess.Popen([program,target],shell=False)
        elif target.startswith(('https://','http://')):
            validar_alvo('site',target);import webbrowser;webbrowser.open(target)
        else:
            if not Path(target).is_absolute() or not Path(target).exists():raise ValueError('Alvo não encontrado.')
            os.startfile(target)
        return {'status':'sucesso','mensagem':'Solicitação de abertura enviada; verifique a janela.'}
    if kind=='files':
        ops=action['operations'];out=[]
        # Verify every source before touching anything. A changed preview requires reconfirmation.
        for op in ops:
            if fingerprint(op['source'])!=op['fingerprint']:raise ValueError('A pasta/arquivo mudou. Gere uma nova prévia e confirme novamente.')
            if Path(op['destination']).exists():raise ValueError('Destino já existe; nada será sobrescrito.')
        if action.get('target'):
            expected={Path(o['source']).name for o in ops}
            actual={p.name for p in Path(action['target']).iterdir() if p.is_file() and not p.is_symlink()}
            if actual!=expected:raise ValueError('A pasta mudou após a prévia. Confirme uma nova prévia.')
        for op in ops:
            source,dest=Path(op['source']),Path(op['destination'])
            try:
                dest.parent.mkdir(parents=True,exist_ok=True)
                with source.open('rb') as src,dest.open('xb') as dst:shutil.copyfileobj(src,dst)
                if fingerprint(dest)!=op['fingerprint']:raise ValueError('Cópia divergente; origem preservada.')
                if op['operation']=='move':
                    if fingerprint(source)!=op['fingerprint']:raise ValueError('Origem mudou durante a cópia; preservada.')
                    source.unlink()
                out.append({'status':'sucesso','source':str(source),'destination':str(dest),'fingerprint':op['fingerprint'],'operation':op['operation']})
            except (OSError,ValueError) as e:out.append({'status':'falha','mensagem':str(e)})
        return {'status':'sucesso' if all(r['status']=='sucesso' for r in out) else 'falha','items':out,'mensagem':'Confira os resultados individuais.'}
    raise ValueError('Ação não suportada.')
