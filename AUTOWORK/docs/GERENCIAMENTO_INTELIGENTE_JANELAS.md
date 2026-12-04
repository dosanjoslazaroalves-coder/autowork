# AUTOWORK — gerenciamento inteligente de janelas e percepção de interfaces

Relatório de implementação local e validação, 2 de dezembro de 2026.

## 1. Diagnóstico da arquitetura anterior

O projeto já possuía um pipeline modular, contrato de confirmação, serialização de comandos, workflows e uma interface Tauri funcional. Não havia gerenciador de janelas por aplicativo nem uma camada Pywinauto/UIA. Os atalhos atuavam predominantemente na janela ativa. O caminho natural de fechamento identificava o nome do aplicativo, mas entregava `parametros={}` ao executor: o alvo se perdia antes do efeito no Windows. O resolvedor também descartava alvos dos atalhos. Esse comportamento foi corrigido.

| Responsabilidade | Componentes existentes preservados |
|---|---|
| Orquestração | `core/orquestrador.py`, tarefas, fila, agendador e eventos em `core/` |
| Captura e reconhecimento de voz | `audio/captura.py`, `audio/reconhecimento.py`, `audio/wake_word.py` |
| Entrada textual | `entrada_texto.py`, `app.py`, `core/servico_api.py`, formulário desktop |
| Filtro | `filtro.py`, com correções de transcrição e texto original |
| Normalização e parser | `sistema_toke/normalizador.py`, `sistema_toke/parser.py` |
| Resolvedor determinístico | `sistema_toke/resolvedor.py` |
| Resolvedor por IA anterior | `sistema_toke/resolvedor_ia.py`, usando Groq |
| Catálogos | `sistema_toke/catalogo/`, aplicativos, sites, verbos e atalhos |
| Interpretador | `interpretador.py` |
| Executor e contrato | `sistema_toke/executor.py`, `sistema_toke/contrato.py` |
| Verificador | `sistema_toke/verificador.py`, consultas Win32 e confirmação de fechamento |
| Conversa | `dispatcher.py`, `conversa/chatbot.py`, histórico e Gemini |
| Comandos complexos | `sist_comd_complex/interpretador_complex.py`, `executor_complexo.py` |
| Síntese | `audio/tts.py`, Piper e configuração existente |
| Interface gráfica | Tauri em `APP_AUTOWORK/tauri-app/`; renderer Electron anterior em `APP_AUTOWORK/src/renderer/` |
| Comunicação desktop–Python | `src-tauri/src/bridge.rs` → FastAPI `APP_AUTOWORK/python/api.py` → `service.py` → `core/servico_api.py` → mesmo Orquestrador |
| Métricas | `metricas.py`, métricas do Orquestrador, serviço HTTP e diagnósticos desktop |

## 2. Arquitetura implementada

O interpretador consulta uma gramática de operações de interface antes da normalização que reduz a frase a verbo/objeto. A gramática utiliza verbos, entidades do catálogo, referências simbólicas e restrições. Ela conserva nomes compostos e usa o filtro existente para corrigir transcrições como “crome”.

```text
Voz/texto → filtro → interpretador → gramática determinística de interface
  → ação + parâmetros → política de plugins → executor registrado
  → GerenciadorJanelas → resolução por HWND/processo/título/contexto
  → Win32 ou worker UIA isolado → verificador → resposta textual/Piper
```

`GerenciadorJanelas` reúne descoberta e identificação de processos com Psutil, operações Win32 e referências de sessão. Não foi criado um segundo gerenciador de processos. A identificação inclui HWND, PID, início do processo, executável, classe, título, retângulo e estado. Para UWP, identifica o processo do filho `Windows.UI.Core.CoreWindow` hospedado pelo `ApplicationFrameHost`, necessário para a Calculadora deste Windows.

`leitor_interface.py` compartilha o mapeamento, leitura e interação porque todos dependem da mesma árvore filtrada. Pywinauto/UIA é importado apenas no worker. O worker usa um entrypoint próprio: não reimporta a API nem disputa seus locks de perfil. Há limites de 300 controles, 12 níveis e prazo de exploração; o processo recebe prazo total de 6 segundos, ou 18 segundos para interpretação local. Encerrar esse worker não encerra o aplicativo inspecionado.

O contexto guarda até oito identidades recentes, alvo anterior, último aberto, última janela minimizada e estado observado. Não guarda conteúdo extraído da tela. Referências são revalidadas a cada operação. O escopo de contexto atravessa threads de workflow e agendamentos, que usam o mesmo bloqueio de processamento.

A leitura literal não chama IA. Resumo/explicação passa pelo Chatbot para um cliente Ollama exclusivamente em `127.0.0.1:11434`, sem ferramentas ou histórico de tela. O fallback linguístico local aceita apenas quatro ações de janela e ancora o alvo no aplicativo mencionado pelo usuário; não aceita código, comandos de terminal, campos extras ou alvos inventados. Os provedores anteriores de conversa e comandos existentes foram preservados.

## 3. Arquivos criados e modificados

Criados:

- `sistema_toke/gerenciador_janelas.py`: backend Windows, resolução, geometria, contexto e execução.
- `sistema_toke/intencoes_interface.py`: catálogo de ações e gramática de interface.
- `sistema_toke/leitor_interface.py`: UIA, proteção de conteúdo, leitura, interação e worker.
- `providers/ollama_local.py`: interpretação local e validação estrita do fallback.
- `tests/test_janelas_inteligentes.py`: testes de contratos, linguagem e segurança.
- `tests/windows_fixture.py`: aplicativo Win32 com conteúdo fictício e campo protegido.
- `tests/validar_janelas_windows.py`, `validar_apps_windows.py`, `validar_navegadores_windows.py`: validações funcionais opt-in.
- `APP_AUTOWORK/scripts/verify-windows-interface.cjs`: teste do desktop nativo por IPC real.
- Este relatório e evidências em `docs/validacao_janelas/`.

Modificados:

- Núcleo: `core/orquestrador.py`, `core/contexto_execucao.py`, `core/estados.py`, `core/servico_api.py`.
- Linguagem e execução: `interpretador.py`, `sistema_toke/{normalizador,parser,resolvedor,resolvedor_ia,executor,contrato,verificador}.py`.
- Integrações: `comd_rapidos/abrir_app.py`, `conversa/chatbot.py`, `sist_comd_complex/{interpretador_complex,executor_complexo}.py`.
- Desktop: `APP_AUTOWORK/tauri-app/web/js/main.js`, `APP_AUTOWORK/src/renderer/renderer.ts`, `APP_AUTOWORK/python/api.py`, `app.py`.
- Ambiente/empacotamento: `requirements.txt`, `.env.example`, `.gitignore`, `autowork.spec`, `APP_AUTOWORK/scripts/build-sidecar.ps1`.
- Regressão: `tests/test_catalogo_natural.py` agora espera minimização explícita, em vez de alternância minimizar/restaurar.

## 4. Dependências

Instaladas na `.venv` do projeto: Pywinauto 0.6.9, PyWin32 312, Comtypes 1.5.0 e Six 1.17.0. As duas primeiras constam de `requirements.txt` com marcador de Windows; as demais são dependências transitivas. Psutil, PyAutoGUI, SpeechRecognition, Piper e Requests existentes foram reutilizados.

`AUTOWORK_OLLAMA_MODEL` seleciona um modelo local já instalado. O endpoint respondeu nesta máquina, mas `/api/tags` não apresentou modelos. Nenhum modelo grande foi baixado. Não houve instalação de OCR.

## 5. Funcionalidades e classificação

“Implementada e testada” indica a evidência indicada, sem implicar validação em todas as versões de Windows ou aplicativos.

| Funcionalidade | Classificação | Evidência/alcance |
|---|---|---|
| Listar janelas, janela ativa e aplicativos com janelas em segundo plano | Implementada e testada | Consultas sem efeitos colaterais, enumeração real e testes controlados |
| Identificação de processo/executável e UWP | Implementada e testada | Calculadora, Chrome, Edge, Notepad e Explorador |
| Fechar janela específica em segundo plano | Implementada e testada | Três fixtures, outra janela mantida em foco |
| Fechar vários alvos | Implementada e testada | Unidade: preserva terceiro aplicativo e prevalidada todos os alvos |
| Minimizar, maximizar, restaurar e focar | Implementada e testada | Fixtures, Chrome, Edge e Explorador reais |
| Alternar entre aplicativos nomeados | Implementada e testada | Resolução de alvo e foco; atalho Alt+Tab anterior preservado |
| Mover, redimensionar, centralizar | Implementada e testada | Retângulos observados no Windows |
| Posicionar à esquerda/direita | Implementada e testada | Fixtures e Chrome/Edge lado a lado |
| Posicionar na metade superior/inferior | Implementada, mas não testada | Implementação de geometria; sem cenário funcional dedicado |
| Organizar dois ou mais aplicativos | Implementada e testada | Dois reais; contrato permite até oito, sem validação física de oito aplicativos |
| Resolução e área útil dos monitores | Implementada e testada | Monitor local e configuração simulada com coordenadas negativas |
| Transferir entre monitores | Implementada parcialmente | Implementada e testada com dois monitores simulados; só havia um monitor físico |
| Consultar estado e se aplicativo tem janela aberta | Implementada e testada | Consulta e metadados observados; ausência/ambiguidade distintas |
| Abrir se necessário | Implementada e testada | Testes de contrato: reutilização, abertura pelo executor e bloqueio por plugin; abertura real anterior preservada |
| Mapeamento hierárquico, propriedades e botão por nome | Implementada e testada | Árvore UIA real da fixture, botão identificado e invocado |
| Campos, texto, controles habilitados e proteção | Implementada e testada | UIA real e omissão de campo de senha fictício |
| Seleção de itens/checkbox e expansão de menus | Implementada, mas não testada | Métodos UIA presentes, sem cenário real dedicado |
| Leitura literal e opções disponíveis | Implementada e testada | Fixture; Notepad fictício; conteúdo local em Chrome/Edge; testes de intenções |
| Leitura do resultado da Calculadora | Implementada e testada | Cálculo 6×7 e extração do resultado 42 |
| Leitura de seleção de texto | Implementada parcialmente | GetSelection/SelectionItem implementados; sem validação funcional de seleção real |
| Resumo/explicação com Ollama | Implementada, mas não testada com modelo real | Contrato e indisponibilidade testados; não há modelo instalado |
| Fallback linguístico local | Implementada parcialmente | Contrato, alvo ancorado e rejeição de código testados; conjunto limitado de ações e sem modelo real |
| Contexto “ele”, “outro”, último alvo/minimizado | Implementada e testada | Sequência controlada, pronome no desktop e referência expirada |
| Histórico de foco de qualquer aplicativo usado fora do AUTOWORK | Implementada parcialmente | Contexto observa operações do assistente, sem um monitor global de todos os eventos de foco |
| Negação, exclusões e ambiguidades | Implementada e testada | Restrições compostas, “ou”, lista parcialmente desconhecida e HWND expirado |
| Conteúdo da tela sem autoridade para executar ações | Implementada e testada | Leitura não passa pelo interpretador operacional; contrato local sem ferramentas |
| OCR automático | Não implementada | Sem árvore acessível não é possível demonstrar ausência de credenciais antes da captura |
| Resposta textual e Piper no desktop | Implementada e testada | IPC nativo, histórico, RMS real e retorno ao estado IDLE |
| Voz via microfone | Implementada parcialmente | Captura/controles existentes preservados e início/parada reais testados; frase humana/STT não validada ponta a ponta |

## 6. Exemplos reconhecidos

```text
Você pode fechar o Chrome?
Feche o Excel, mas não feche o Chrome.
Encerra o Excel, mas deixa o Word aberto.
Tira o Chrome da minha frente.
Mostra novamente o Excel.
Quero continuar usando o VS Code.
Coloca o Word e o Excel lado a lado.
Agora coloca o outro do lado direito.
Minimiza ele.
Recupera a janela que você minimizou.
Joga o navegador para o segundo monitor.
Redimensione essa janela para 900 por 700.
Mostre o Chrome se não estiver aberto.
Leia o texto da janela "Título específico".
Leia o resultado da calculadora.
Quais opções estão disponíveis nessa janela?
Clique no botão Confirmar teste.
Resuma o conteúdo dessa janela.
Explica essa mensagem de erro.
```

“Como eu fecho o Chrome?” permanece explicação. “Não feche o Chrome” não executa. “Chrome ou Word”, referências inválidas, múltiplas janelas do mesmo aplicativo e exclusões de alvo genérico/contextual pedem esclarecimento. Uma seleção ambígua nunca escolhe a primeira janela da enumeração. Minimizar e restaurar são operações distintas e idempotentes.

## 7. Testes e evidências

- Baseline: **326 testes**, mais **74 subtestes**, passando antes da alteração.
- Suite final: **408 testes**, mais **74 subtestes**. A suíte de API/desktop tem **50 testes** adicionais. Timeout do worker e ausência de modelo sem envio externo também possuem testes dedicados.
- **18 verificações funcionais controladas**, todas confirmadas: [windows.json](validacao_janelas/windows.json).
- Desktop Tauri real: seis comandos, IPC Rust→HTTP autenticado→Python, leitura no chat, negação, contexto, Piper e controle de captura, sem erros de JavaScript: [desktop.json](validacao_janelas/desktop.json), [captura](validacao_janelas/desktop.png).
- Notepad: arquivo fictício contendo “Resultado fictício: 42” lido pelo núcleo. A resposta bruta não foi mantida no relatório: [apps.json](validacao_janelas/apps.json).
- Calculadora: primeira tentativa revelou o processo UWP hospedado; após a correção, leitura confirmada: [calculadora.json](validacao_janelas/calculadora.json).
- Chrome e Edge: perfis separados, apenas HTML local; estados, foco, leitura, organização e fechamento confirmados. O primeiro teste do Edge revelou profundidade insuficiente; a repetição passou: [navegadores.json](validacao_janelas/navegadores.json).
- Explorador: janela exclusiva de pasta vazia de teste, seis operações confirmadas: [explorador.json](validacao_janelas/explorador.json).
- Word, Excel e PowerPoint não foram encontrados em App Paths nas visões de registro consultadas; não houve testes nesses aplicativos.
- Tauri de desenvolvimento compilado com `cargo build --offline`. O primeiro rebuild enquanto o executável estava aberto falhou por bloqueio do Windows; após fechamento normal da instância de teste, a compilação passou.
- `git diff --check` sem erros. Sem publicação remota.

Os testes funcionais não são parte da coleta padrão do pytest, pois movimentam janelas. Eles criam alvos próprios e usam fechamento normal. Novas execuções do Notepad devem considerar que o Windows pode restaurar abas da sessão anterior; o validador evita reutilizar uma janela de Notepad que já esteja aberta. Não há descarte automático de documentos ou diálogos de salvar.

## 8. Métricas observadas

| Medida | Resultado | Alcance |
|---|---|---|
| Intenção determinística | Mediana **1,34 ms**, p95 **2,83 ms** | 200 amostras locais, após inicialização |
| Localização por título no desktop | Cerca de **3–24 ms** nas duas operações com alvo explícito | Não representa todo aplicativo existente |
| Operações simples na fixture | Aproximadamente **1–56 ms** | Inclui observação no Windows |
| Chamada de execução | Aproximadamente **0,01–19 ms** | Última rodada controlada |
| Verificação de fechamento | Aproximadamente **42 ms** na fixture | Desktop observado em cerca de 85 ms |
| Extração UIA da fixture | **27–40 ms** | Não inclui inicialização do worker |
| Leitura isolada completa da fixture | Cerca de **908 ms** | Inicialização + extração + IPC |
| Leitura UIA dos navegadores | Cerca de **2,95–3,32 s** | Perfis locais de teste, incluindo worker |
| Resposta observada na UI desktop | **190–1.853 ms** nos seis comandos | Inclui IPC, atualização visual e leitura; não a reprodução integral do áudio |
| RAM do processo de validação | **37.994.496 bytes**, cerca de **36,23 MiB** | Não é RAM do desktop completo, Piper ou soma dos workers |
| CPU do processo de validação | **11,8%** na amostra do Psutil | Não é uma média geral do computador |
| RMS real do Piper | Máximo **0,280**, seguido de IDLE | Evidência de produção/reprodução de áudio, não audição humana |
| Latência adicional do Ollama | Não medida com modelo real | Nenhum modelo instalado |

As metas de 100 ms para interpretação, 500 ms para localização, 2 segundos para operações simples e 5 segundos para resposta textual foram atendidas nas amostras indicadas. Não são garantias para aplicações elevadas, interfaces travadas, monitores diferentes ou modelos locais. A reprodução de uma leitura longa pode durar muito mais que cinco segundos. Não foi medido um benchmark agregado de RAM/CPU de toda a árvore de processos do desktop.

## 9. Integração desktop

O contrato HTTP e o protocolo IPC foram preservados. Texto e microfone continuam utilizando o mesmo Orquestrador. O serviço HTTP segue fora da thread de renderização e a inspeção UIA fica em outro processo. O bloqueio do núcleo serializa operações de voz/texto, workflows e agendamentos.

O frontend recebeu indicadores de identificação de janela, reconhecimento de interface, leitura e verificação. Avisos antigos de conexão são limpos ao reconectar. Os estados de ambiguidade e alvo ausente aparecem como erro e podem ser falados. A leitura carrega `falar=True`, preservando a política de voz existente para comandos comuns. O teste de desktop utiliza perfil de dados próprio; cache WebView existente pode aparecer transitoriamente antes da sincronização com o perfil, então o validador cria uma conversa de teste.

O build de desenvolvimento foi verificado. Os ajustes de dependências e entrypoint do worker para PyInstaller estão preparados, mas um novo sidecar congelado/instalador de release não foi gerado nem validado.

## 10. Limitações técnicas

- Aplicativos elevados ou provedores UIA incompletos podem impedir inspeção/interação. Falha de acesso nunca é confirmada como fechamento.
- Retângulos respeitam a área útil, mas aplicativos podem impor tamanho mínimo. A confirmação utiliza tolerância de oito pixels e pode retornar não confirmado.
- A exploração é limitada. Árvores profundas ou extensas podem ser truncadas; o retorno informa essa condição.
- Interação confirma mudança observável de propriedades/textos. Aplicativos sem mudança observável retornam não confirmado, mesmo que tenham recebido o clique.
- Proteção usa IsPassword, nomes/IDs sensíveis e redação conservadora do bloco inteiro. Um provedor que exponha credenciais sem proteção ou rótulo reconhecível permanece uma limitação; a implementação não consegue classificar todo texto secreto arbitrário.
- Nenhuma captura de tela/OCR é feita pela camada nova. Dados protegidos são omitidos antes do IPC, da resposta, da voz e do Ollama.
- O fallback local cobre um conjunto limitado de linguagem, sem fechamento por IA. Nem toda frase portuguesa ou sequência heterogênea possui resolução determinística.
- Não há observador global de histórico de foco nem validação física com mais de um monitor.

## 11. Pendências

Validar resumo/explicação com um modelo Ollama instalado; testar seleção, menus e checkbox em aplicativos reais; validar múltiplos monitores e DPI misto; executar comandos falados com uma fonte humana conhecida; validar Office quando disponível; gerar e testar o sidecar congelado antes de distribuir uma nova versão. OCR permanece ausente até existir uma política de captura que preserve a proteção de dados.

## 12. Próximas evoluções e referências

Adicionar cenários funcionais de controles selecionados e diálogos de salvar, um observador leve e limitado de mudanças de foco, execução cancelável de sequências de janela e benchmarks separados para núcleo, workers, Piper e WebView. Qualquer ampliação de IA deve manter catálogo fechado, alvos ancorados, política de plugins e verificação observável.

Referências oficiais consultadas: [Pywinauto](https://pywinauto.readthedocs.io/en/latest/), [controles UIA](https://pywinauto.readthedocs.io/en/latest/code/pywinauto.controls.uia_controls.html), [código Pywinauto](https://github.com/pywinauto/pywinauto), [Microsoft UI Automation](https://learn.microsoft.com/en-us/windows/win32/winauto/uiauto-uiautomationoverview), [PyAutoGUI](https://pyautogui.readthedocs.io/en/latest/), [Psutil](https://psutil.readthedocs.io/stable/), [API Ollama](https://docs.ollama.com/api/chat) e [saída estruturada](https://docs.ollama.com/capabilities/structured-outputs).
