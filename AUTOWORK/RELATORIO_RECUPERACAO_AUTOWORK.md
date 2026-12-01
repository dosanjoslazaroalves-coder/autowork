# Relatório de recuperação AUTOWORK 0.3.1

Data: 28/11/2026. Estado geral: **PARCIAL**. A interface e o núcleo textual foram testados de ponta a ponta; voz completa e IA local ainda não foram comprovadas.

## Referência e estrutura

- **APROVADO** — GitHub MCP: tag `v0.3.1`, commit `5ed4e19ff02edcc2ab03c48b325e3b2867c26c27`. A cópia existente está nesse commit, na branch local `master`, com remoto `https://github.com/dosanjoslazaroalves-coder/autowork.git`. Não havia alterações rastreadas antes do trabalho.
- Documentos: `C:\Users\dosan\Documents`. Repositório: `C:\Users\dosan\Documents\autowork`. Núcleo: `C:\Users\dosan\Documents\autowork\AUTOWORK`; desktop em `APP_AUTOWORK`; ambiente em `.venv`. Arquivos originais mantidos. Foram acrescentados `.tools`, os dois scripts de apoio e este relatório; ambientes e artefatos de build foram gerados localmente.
- Arquitetura examinada: renderer → preload/IPC → processo principal Electron → FastAPI em loopback → `python/service.py` → `core/servico_api.py` → orquestrador e interpretador, parser, resolvedor, dispatcher e executor originais. `scripts/run-python.mjs` ainda usa um caminho padrão antigo `../Chat/AUTOWORK`; os scripts de apoio definem os dois caminhos corretos por ambiente, sem modificar fontes.

## Ferramentas e dependências

- **APROVADO** — Git 2.56.1, Node 26.13.1 em `C:\Program Files\nodejs`, npm 11.20.0; pnpm 11.19.0 em `.tools\pnpm`, instalado separadamente. Node 24.22.3 do runtime Codex foi usado para reparar o pós-instalador do Electron: com Node 26, a primeira instalação terminou sem `path.txt` e sem `electron.exe`, apesar do código zero. O Node 26 depois iniciou o aplicativo com o binário reparado.
- **APROVADO** — Python 3.11.9 oficial e pip 24.0, `.venv` exclusiva. Python Launcher não foi validado. A sessão inicialmente enxergava aliases de Python/Winget inacessíveis na sandbox; acesso autorizado fora dela permitiu instalações oficiais. O PATH é ajustado somente na sessão pelo script de inicialização.
- **APROVADO** — `pnpm install --frozen-lockfile`: Electron 38.8.6, TypeScript 5.9.3, electron-builder 26.15.3 e @types/node 22.20.4. `typecheck` passou.
- **APROVADO** — Requisitos principais e de voz instalados no `.venv`: SpeechRecognition 3.17.0, PyAudio 0.2.14, Textual 8.2.8, PyAutoGUI 0.9.54, psutil 7.2.2, OpenAI 3.60.0, requests 2.34.2, tzdata 2026.6, FastAPI 0.165.0, Uvicorn 0.55.0, Kokoro 0.9.4, PyTorch 2.15.0+cpu, SoundDevice 0.5.6, NumPy 2.4.6, SciPy 1.17.1, Misaki 0.9.4, phonemizer-fork 3.3.2 e espeakng-loader 0.2.4. Desenvolvimento: pytest 9.2.0 e HTTPX 0.29.0; empacotamento: PyInstaller 6.22.3. `python -m pip list` mostra também as dependências transitivas. `pip check`: sem conflitos.
- **APROVADO** — eSpeak NG 1.52.0 e Visual C++ Redistributable x64 14.52.37029 instalados. DLL e dados no caminho esperado. Imports de PyTorch, SoundDevice e Kokoro e configuração eSpeak passaram. O modelo original Kokoro-82M e voz `pm_santa` foram carregados; uma frase gerou 58.800 amostras e o SoundDevice concluiu a reprodução sem erro. A audibilidade física não foi confirmada pelo usuário.
- **APROVADO** — Ollama 0.40.19 instalado; `/api/tags` respondeu, sem modelos instalados. O código usa `qwen3:8b`, `http://localhost:11434/api/generate`, 512 tokens por padrão; os tempos são configuráveis em `conversa/ollama.py`, embora `InterpretadorComplexo` use timeout fixo de 60 s. O teste com modelo ausente gerou HTTP 404 e retornou `None`.

## Testes e problemas

- **APROVADO** — `pnpm run test:api`: 7 testes; FastAPI apresenta avisos de API depreciada. `GET /health`, `GET /api/status` e `POST /api/command` responderam HTTP 200 na porta 47100 local. Data, horário de Brasília e Tóquio retornaram dados reais com UTF-8. Os testes textuais usaram `AUTOWORK_TTS_ENABLED=0` apenas na sessão de teste.
- **APROVADO** — `pnpm start`: janela carregou, IPC e API comunicaram estado pronto; na interface, “que horas são” passou por processamento e mostrou a resposta real. Ao fechar, a API própria encerrou corretamente. O design original não foi editado.
- **PARCIAL** — Suíte `pytest tests -q`: 211 passaram e 7 falharam. Seis falhas do executor desapareceram ao executar os testes isoladamente: `tests/test_integracao_fluxo.py` substitui `sistema_toke.executor.executar` globalmente durante a coleta e contamina testes posteriores. A falha restante reproduzida classifica `abrir ollama` como site: o catálogo de sites inclui `ollama`, enquanto o alias do aplicativo é `ollama app`. Proposta para revisão: isolar/restaurar as substituições via fixture e definir explicitamente a precedência/aliases do catálogo com testes. Nenhuma fonte foi modificada.
- **APROVADO** — `app.py --texto 'que dia é hoje'` processou a data real e concluiu TTS em 18,2 segundos; o fonetizador emitiu aviso de divergência na contagem de palavras. A qualidade e audibilidade da fala não foram verificadas por escuta.
- **APROVADO/PARCIAL** — PyAudio listou dispositivos de entrada e saída e capturou um segundo, 32.000 bytes, RMS 260, sem salvar áudio, com autorização. Isso não comprova transcrição de fala nem audibilidade dos alto-falantes.
- **NÃO TESTADO** — Modo contínuo interativo `app.py --texto`, reconhecimento completo de voz, teste de indisponibilidade de API, porta ocupada, núcleo ausente e empacotamento/instalador. Testes de API utilizam o núcleo verdadeiro, mas os testes de endpoints de voz da suíte usam mocks e não demonstram captura real pelo aplicativo.

## Recursos e pendências

Windows x64, Intel Core i3-1305U, Intel UHD Graphics, cerca de 7,7 GiB de RAM utilizável. Na auditoria havia aproximadamente 0,6–0,75 GiB livres; na medição final havia cerca de 1,9 GiB livres e 153 GiB livres no disco. O modelo original Ollama ocupa 5,2 GB segundo [Ollama](https://ollama.com/library/qwen3:8b); a memória disponível na ocasião não permitiu garantir operação adequada. Ele não foi baixado nem substituído. Um modelo menor reduziria exigência de memória, mas mudaria o comportamento e exigiria alteração da configuração de modelo; não foi escolhido automaticamente.

Não houve testes de desempenho sustentado ou medição confiável de memória da interface. A saída de áudio foi confirmada pelo software, mas não por escuta humana.

## Como iniciar

No PowerShell, a partir do núcleo:

```powershell
cd "$([Environment]::GetFolderPath('MyDocuments'))\autowork\AUTOWORK"
.\diagnostico_autowork.ps1
.\iniciar_autowork.ps1
```

Se a política local impedir scripts, consulte a política aplicada antes de alterá-la. `iniciar_autowork.ps1 -Verificar` verifica dependências sem abrir a interface. O script usa os caminhos absolutos do núcleo e `.venv`, preserva as configurações normais de voz e não reinstala pacotes.
