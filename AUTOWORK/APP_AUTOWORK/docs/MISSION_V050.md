# MISSÃO 07 — AUTOWORK 0.5.0

Iniciada em 2026-12-01. Não declarar conclusão integral sem validação operacional e da cópia instalada.

## Preservação e baseline

Checkout: `C:/Users/dosan/Documents/autowork/AUTOWORK`. Muitas alterações preexistentes, registradas em mission07/git-status-before.txt. Inicialmente não havia autorização para publicar; em 2026-12-01 o usuário autorizou commit, tag v0.5.0 e envio ao repositório GitHub especificado. Versão de entrada Tauri/Cargo: 0.4.0; API: 0.3.1.

Baseline antes das modificações: núcleo 326 testes + 74 subtestes aprovados (9,00 s; 2 avisos); API 17 testes aprovados (4,24 s; 4 avisos). Serena e RTK não constam nas ferramentas disponíveis; leitura direcionada, AST e rg usados, sem alegar análise semântica por Serena.

## Dependências de execução

Auditoria → comunicação autenticada real → áudio e fluxo central → pesquisa/design → UX/produtividade/anexos/memória → segurança e testes completos → benchmarks → build sidecar/Tauri/NSIS → instalação e validação → relatório. Não gerar instalador final antes de testar os requisitos essenciais verificáveis.

## Rastreabilidade

Estados: PENDENTE, EM DESENVOLVIMENTO, IMPLEMENTADO, VALIDADO, BLOQUEADO. Código escrito não implica VALIDADO.

| Nº | Requisito | Estado | Evidência / arquivos / testes |
|---|---|---|---|
| 01 | LOCALIZAÇÃO E PRESERVAÇÃO DO PROJETO | VALIDADO | Ver registro de execução e matriz |
| 02 | TECNOLOGIAS OBRIGATÓRIAS | VALIDADO | Ver registro de execução e matriz |
| 03 | ECONOMIA DE TOKENS E EXECUÇÃO EFICIENTE | VALIDADO | Ver registro de execução e matriz |
| 04 | ORGANIZAÇÃO DAS TAREFAS | PENDENTE | Ver registro de execução e matriz |
| 05 | Auditoria completa | VALIDADO | Ver registro de execução e matriz |
| 06 | Arquitetura de comunicação | PENDENTE | Ver registro de execução e matriz |
| 07 | Gerenciamento do núcleo | PENDENTE | Ver registro de execução e matriz |
| 08 | Recuperação de falhas | PENDENTE | Ver registro de execução e matriz |
| 09 | Aprimoramento do SpeechRecognition | PENDENTE | Ver registro de execução e matriz |
| 10 | Controles de microfone | PENDENTE | Ver registro de execução e matriz |
| 11 | Síntese Piper TTS | PENDENTE | Ver registro de execução e matriz |
| 12 | Prevenção de conflitos de áudio | PENDENTE | Ver registro de execução e matriz |
| 13 | Fluxo centralizado | PENDENTE | Ver registro de execução e matriz |
| 14 | Chatbot | PENDENTE | Ver registro de execução e matriz |
| 15 | Automações | PENDENTE | Ver registro de execução e matriz |
| 16 | Pesquisa de referências desktop | PENDENTE | Ver registro de execução e matriz |
| 17 | Identidade visual | PENDENTE | Ver registro de execução e matriz |
| 18 | Substituição da esfera antiga | PENDENTE | Ver registro de execução e matriz |
| 19 | Reatividade real ao áudio | PENDENTE | Ver registro de execução e matriz |
| 20 | Estados visuais | PENDENTE | Ver registro de execução e matriz |
| 21 | Sistema neural de fundo | PENDENTE | Ver registro de execução e matriz |
| 22 | Tipografia | PENDENTE | Ver registro de execução e matriz |
| 23 | Layout principal | PENDENTE | Ver registro de execução e matriz |
| 24 | Sistema de conversa | PENDENTE | Ver registro de execução e matriz |
| 25 | Acessibilidade | PENDENTE | Ver registro de execução e matriz |
| 26 | Central de produtividade | PENDENTE | Ver registro de execução e matriz |
| 27 | Janela de acesso rápido | PENDENTE | Ver registro de execução e matriz |
| 28 | Economia de tempo | PENDENTE | Ver registro de execução e matriz |
| 29 | Sistema de anexos | PENDENTE | Ver registro de execução e matriz |
| 30 | Memória | PENDENTE | Ver registro de execução e matriz |
| 31 | Plugins e funcionalidades | PENDENTE | Ver registro de execução e matriz |
| 32 | Organização do código | PENDENTE | Ver registro de execução e matriz |
| 33 | Otimização computacional | PENDENTE | Ver registro de execução e matriz |
| 34 | Testes de ponta a ponta | PENDENTE | Ver registro de execução e matriz |
| 35 | Testes de usabilidade | PENDENTE | Ver registro de execução e matriz |
| 36 | Segurança | PENDENTE | Ver registro de execução e matriz |
| 37 | Métricas de reconhecimento e processamento | PENDENTE | Ver registro de execução e matriz |
| 38 | Comparação de desempenho | PENDENTE | Ver registro de execução e matriz |
| 39 | Versionamento | PENDENTE | Ver registro de execução e matriz |
| 40 | Geração do instalador | IMPLEMENTADO | Instalador Tauri/NSIS v0.5.0 gerado; relatório traz hash e limite do smoke test de instalação. |
| 41 | Testes da versão instalada | BLOQUEADO | O Windows de validação rejeitou o instalador antes de abri-lo com “Realocação Inválida da DLL do Sistema”; o mesmo ocorreu com o instalador 0.4 de controle. Instalação final não confirmada. |
| 42 | Relatório de conclusão | IMPLEMENTADO | Ver `mission07/FINAL_REPORT.md`. |
| 43 | Critérios finais de aprovação | BLOQUEADO | A instalação validada e a fala humana representativa continuam sem evidência. |

## Registro de execução

- Auditoria inicial: 326 testes do núcleo + 17 API + 74 subtestes passaram antes de editar.
- API HTTP real: startup 8,350 s, comando horário 0,628 s; autenticação e idempotência aprovadas. São observações de uma execução.
- Estado atual: 376 testes + 74 subtestes aprovados; 4 avisos. Captura física e Piper aprovados, além de STT Google de referência sintética e abertura real confirmada da Calculadora. Não inclui fala humana representativa.
- Tauri `cargo check` aprovado com Channels nativos e plugin oficial de atalhos globais.
- UI em Edge com API/núcleo reais e adaptador IPC: comando, deduplicação, memória, favoritos, anexos, Markdown seguro, WebGL, teclado Ctrl+K, ausência de microfone, estado de desconexão e histórico após recarregar aprovados. Cinco escalas de 100 a 200% sem overflow horizontal; movimento reduzido e partículas desativadas aprovados. Nenhum erro JavaScript. Ver mission07/ui-validation.json.
- Capturas: mission07/central-v050.png, acessibilidade-200.png; baseline real da versão 0.4 em baseline-v040.png (binário anterior preservado até esta medição).
- Fontes locais Space Grotesk, Inter, JetBrains Mono e licenças OFL incluídas. Dependências novas: pypdf 6.21.4, openpyxl 3.1.5, et-xmlfile 2.0.0; tauri-plugin-global-shortcut 2.4.1.
- Corrigida paginação com timestamps iguais usando cursor SQLite estável. Teste de concorrência exige rejeição imediata e apenas uma execução. Falha ao gravar métricas preserva resultado/idempotência.
- Código desktop permanece em APP_AUTOWORK; alterações no núcleo apenas nos pontos compartilhados de áudio, eventos, contexto e política de capacidades. Electron removido do manifesto ativo; fontes legadas preservadas e não empacotadas.
- Runtime Tauri de desenvolvimento aprovado: Channels, Piper/RMS 0,2224, microfone ligar/desligar, duas janelas/mesmo PID e sessão, reconexão em 4,851 s sem repetir ações e histórico preservado. Sidecar em diretório autônomo aprovado com frozen=True, autenticação e idempotência. UI também testada em larguras 1440/900/760 e escalas 100–200%. Próximo: compilar NSIS e validar a cópia instalada.
- Limites ainda não resolvidos: teste humano do microfone/Narrador, GPU, comparação de WER e intenção com corpus humano, provedores reais sem habilitação/autorização. SHA-256 do Faber local corresponde ao upstream atual; modelo usa a base hifi_tts_92 CC BY 4.0, com atribuição e cartões incluídos. Ver packaging/LICENSING.md; publicação não altera nem substitui as licenças GPL/CC BY dos componentes.
- Instalador v0.5.0 compilado e SHA-256 conferido. Tentativas de iniciar os instaladores 0.5.0 e 0.4.0 nesta sessão falharam no carregador do Windows antes de qualquer tela de instalação (“Realocação Inválida da DLL do Sistema”); o executável do Notepad x86 abriu normalmente. Resultado da instalação v0.5.0 permanece BLOQUEADO, sem alegar validação da cópia instalada. Hash e caminho público constam em `mission07/FINAL_REPORT.md`.

## Evidências complementares

- `mission07/FUNCTIONAL_AUDIT.md` — matriz de funcionalidades e dependências.
- `DESIGN_SYSTEM_V050.md` — referências, tipografia e contraste.
- `mission07/audio-validation.json`, `native-validation.json`, `ui-validation.json` — medições reais e seus limites.
- `mission07/benchmark-v040-*-controlled.json` — baseline do binário anterior; não inferir ganhos de uma única amostra.

## Requisitos integrais fornecidos pelo usuário

# MISSÃO 07 — AUTOWORK v0.5.0 | DESENVOLVIMENTO, INTEGRAÇÃO, DESIGN E DISTRIBUIÇÃO

Atue como uma equipe multidisciplinar de engenharia de software, assumindo as responsabilidades de:

- Arquiteto de software sênior.
- Engenheiro de integração de sistemas.
- Desenvolvedor Rust e Tauri 2.
- Desenvolvedor Python.
- Especialista em Creative Development.
- Especialista em UX/UI Design.
- Especialista em acessibilidade digital.
- Engenheiro de processamento de áudio.
- Engenheiro de segurança.
- Engenheiro de qualidade e testes.
- Especialista em empacotamento de aplicações desktop.

Sua missão é implementar integralmente os requisitos das duas propostas de desenvolvimento do AUTOWORK v0.5.0, consolidando-as em uma única aplicação funcional.

O objetivo é transformar o AUTOWORK em um assistente pessoal inteligente, visualmente sofisticado, acessível, confiável e capaz de economizar o tempo de trabalho do usuário.

Não entregue apenas planejamento, exemplos de código, protótipos visuais ou funcionalidades simuladas.

---

# 01. LOCALIZAÇÃO E PRESERVAÇÃO DO PROJETO

Localize o repositório AUTOWORK no computador, utilizando como referência:

`C:/Users/dosan/Documents/autowork/`

Antes de modificar qualquer arquivo:

- Inspecione a estrutura completa do repositório.
- Execute `git status`.
- Identifique alterações preexistentes.
- Preserve as modificações realizadas pelo usuário.
- Analise os arquivos de configuração e dependências.
- Identifique a versão atual do projeto.
- Verifique quais requisitos das missões anteriores já foram implementados.

Você possui autorização para criar pastas, subpastas, componentes, scripts, módulos, testes e documentação necessários.

Mantenha toda a aplicação desktop concentrada em `APP_AUTOWORK/`.

Não distribua arquivos desnecessariamente pelo computador.

Não reverta alterações existentes nem execute operações destrutivas de Git.

Não realize commit, tag ou push sem autorização. Autorização explícita para a publicação desta missão foi recebida do usuário em 2026-12-01.

---

# 02. TECNOLOGIAS OBRIGATÓRIAS

Preserve a arquitetura tecnológica estabelecida:

- Tauri 2.
- Rust.
- HTML5.
- CSS3.
- JavaScript puro com ES Modules.
- WebGL.
- Canvas 2D.
- API local.
- Python exclusivamente no núcleo operacional.
- SpeechRecognition.
- Piper TTS.
- Modelo `pt_BR-faber-medium`.
- GroqCloud para interpretação operacional.
- Gemini para conversação, respeitando seu estado de habilitação e elegibilidade.

Não utilize:

- Electron.
- React.
- PyWebView.
- Frameworks gráficos em Python.
- Dependências desnecessariamente pesadas.
- Ollama como provedor de inferência.

Preserve a independência entre a interface e o núcleo.

---

# 03. ECONOMIA DE TOKENS E EXECUÇÃO EFICIENTE

Caso a skill Codex Token Discipline esteja instalada no ambiente, utilize-a durante toda a missão.

Priorize:

- Leitura direcionada dos arquivos relevantes.
- Reutilização de informações já coletadas.
- Redução de operações redundantes.
- Saídas de terminal objetivas.
- Alterações incrementais.
- Reaproveitamento de componentes existentes.
- Testes específicos durante o desenvolvimento.
- Testes completos antes da entrega.

Não sacrifique a qualidade do código, a segurança ou a cobertura dos testes para economizar tokens.

Caso a skill não esteja disponível, aplique essas práticas diretamente.

---

# 04. ORGANIZAÇÃO DAS TAREFAS

Crie um arquivo `MISSION_V050.md` dentro da documentação do projeto.

Registre nele:

- Todos os requisitos desta missão.
- Dependências entre tarefas.
- Arquivos envolvidos.
- Estado de implementação.
- Testes necessários.
- Resultados obtidos.
- Problemas encontrados.
- Pendências.

Utilize os estados:

- PENDENTE.
- EM DESENVOLVIMENTO.
- IMPLEMENTADO.
- VALIDADO.
- BLOQUEADO.

Não marque uma tarefa como validada apenas porque seu código foi escrito.

Execute a missão seguindo as fases abaixo.

---

# FASE 01 — AUDITORIA E DIAGNÓSTICO DO NÚCLEO

## 05. Auditoria completa

Analise especialmente:

- app.py
- fala.py
- interpretador.py
- dispatcher.py
- metricas.py
- core/
- audio/
- providers/
- conversa/
- interface/
- sistema_toke/
- sist_comd_complex/
- APP_AUTOWORK/
- requirements.txt
- autowork.spec

Investigue o funcionamento real de:

- Captura do microfone.
- Reconhecimento de voz.
- Palavra de ativação.
- Transcrição.
- Chatbot.
- Apresentador.
- Personalidade.
- Interpretador.
- Normalizador.
- Parser.
- Resolvedor.
- Executor.
- Verificador.
- Comandos complexos.
- Síntese Piper.
- Histórico.
- Memória.
- Plugins.
- Anexos.
- Métricas.
- API local.

Crie uma matriz de funcionalidades indicando:

- Módulo responsável.
- Estado atual.
- Integração com a interface.
- Dependências.
- Problemas identificados.
- Testes existentes.
- Alterações necessárias.

Não considere uma funcionalidade operacional apenas porque possui um botão na interface.

Execute a suíte de testes existente e registre o resultado inicial antes das modificações.

---

# FASE 02 — ESTABILIZAÇÃO DA API E COMUNICAÇÃO

## 06. Arquitetura de comunicação

Preserve e aprimore a API local existente.

Investigue o reaproveitamento de FastAPI, Uvicorn e WebSocket, conforme a estrutura real do projeto.

A arquitetura deverá seguir o fluxo:

Interface JavaScript → Tauri/Rust → API local → Núcleo Python → Processamento → Eventos → Interface.

Utilize recursos nativos do Tauri para comunicação entre Rust e JavaScript.

Avalie os Channels do Tauri para transmissão contínua de eventos.

Documentação:

https://v2.tauri.app/develop/calling-frontend/

https://v2.tauri.app/develop/calling-rust/

Implemente:

- Comunicação bidirecional.
- Processamento assíncrono.
- Handshake.
- Heartbeat.
- Versionamento do protocolo.
- Autenticação local.
- Timeout.
- Identificadores únicos de solicitações.
- Identificadores de eventos.
- Deduplicação.
- Filas limitadas.
- Controle de concorrência.
- Recuperação de estado.
- Reconexão automática.
- Validação dos contratos JSON.
- Tratamento de falhas.
- Encerramento adequado dos processos.

Mantenha a API restrita ao ambiente local.

Não permita execução arbitrária de comandos diretamente pelo frontend.

## 07. Gerenciamento do núcleo

A aplicação desktop deverá inicializar e supervisionar o núcleo automaticamente.

Implemente:

- Detecção de instância existente.
- Inicialização controlada.
- Verificação de disponibilidade.
- Sincronização inicial.
- Supervisão do processo.
- Recuperação após falhas.
- Encerramento seguro.
- Prevenção de processos órfãos.
- Prevenção de instâncias duplicadas.

Investigue a utilização de um executável Python como sidecar do Tauri.

A janela principal e qualquer janela auxiliar deverão compartilhar o mesmo núcleo operacional.

## 08. Recuperação de falhas

Caso o núcleo seja interrompido:

- A interface deverá permanecer responsiva.
- O usuário deverá visualizar o estado da conexão.
- A reconexão deverá ocorrer de maneira controlada.
- O histórico deverá permanecer preservado.
- Solicitações pendentes deverão ser reconciliadas.
- Automações não deverão ser repetidas automaticamente.

Utilize identificadores de idempotência quando aplicável.

Quando não for possível determinar se uma automação foi executada, informe a incerteza ao usuário.

Não avance para a finalização da interface antes de comprovar a comunicação básica com o núcleo.

---

# FASE 03 — RECONHECIMENTO DE VOZ E ÁUDIO

## 09. Aprimoramento do SpeechRecognition

Preserve a biblioteca SpeechRecognition.

Melhore:

- Captura do microfone.
- Seleção de dispositivos.
- Calibração de ruído.
- Detecção de início da fala.
- Detecção de término da fala.
- Reconhecimento em português brasileiro.
- Tratamento de pausas naturais.
- Reconhecimento de frases longas.
- Recuperação de falhas.
- Tempo de reconhecimento.
- Retorno ao estado de escuta.

Revise:

- energy_threshold.
- dynamic_energy_threshold.
- pause_threshold.
- phrase_threshold.
- non_speaking_duration.
- timeout.
- phrase_time_limit.
- operation_timeout.

Não altere parâmetros aleatoriamente.

Compare o desempenho antes e depois.

Não reduza artificialmente o tempo de reconhecimento cortando a fala do usuário.

Caso o motor utilize recognize_google, documente suas limitações de conectividade e disponibilidade.

Não prometa transcrição palavra por palavra se o motor atual trabalhar com frases completas.

## 10. Controles de microfone

Implemente controles reais para:

- Ativar e desativar microfone.
- Selecionar dispositivo.
- Testar entrada de áudio.
- Ajustar sensibilidade.
- Configurar palavra de ativação.
- Configurar modo pressionar para falar.

A interface deverá refletir o estado real da captura.

Exiba mensagens claras quando o microfone estiver indisponível ou quando houver falha no reconhecimento.

O chat manual deverá continuar disponível nessas situações.

## 11. Síntese Piper TTS

Preserve obrigatoriamente:

- Piper TTS.
- Modelo pt_BR-faber-medium.
- Síntese local.
- Carregamento único do modelo.
- Streaming incremental de áudio.
- Reprodução PCM.
- Ausência de arquivos temporários durante o uso normal.

Verifique se todas as respostas que devem ser faladas estão corretamente encaminhadas ao Piper.

Centralize a reprodução para impedir que múltiplos módulos falem simultaneamente.

## 12. Prevenção de conflitos de áudio

Impeça que o AUTOWORK reconheça sua própria voz como comando.

Avalie inicialmente uma política half-duplex.

Suspenda o reconhecimento operacional durante a síntese e reprodução da resposta, retomando a escuta após o encerramento.

Investigue supressão de eco caso exista necessidade de conversação simultânea.

Não declare suporte a full-duplex sem testes reais.

Evite:

- Reprodução duplicada.
- Captura simultânea descontrolada.
- Loops de reconhecimento.
- Estados travados.
- Comandos involuntários.
- Conflitos entre voz e texto.

---

# FASE 04 — INTEGRAÇÃO DO CHATBOT E DAS AUTOMAÇÕES

## 13. Fluxo centralizado

Unifique a entrada por voz e texto no mesmo fluxo operacional.

O sistema deverá:

1. Receber a solicitação.
2. Identificar sua origem.
3. Registrar um identificador único.
4. Interpretar a intenção.
5. Encaminhar ao módulo correto.
6. Processar ou executar.
7. Verificar o resultado.
8. Gerar resposta textual.
9. Publicar a resposta na interface.
10. Reproduzir a resposta pelo Piper, quando habilitado.
11. Atualizar o estado final.

Não duplique a lógica operacional no frontend.

## 14. Chatbot

Valide:

- Mensagens digitadas.
- Mensagens faladas.
- Contexto da conversa.
- Encaminhamento para o chatbot.
- Geração de respostas.
- Exibição na interface.
- Reprodução da resposta.
- Tratamento de erros.
- Persistência do histórico.

Preserve a GroqCloud para interpretação operacional e o Gemini para conversação, conforme a arquitetura existente.

Não habilite serviços pagos.

Não habilite chamadas reais a provedores sem autorização e elegibilidade.

Não exponha credenciais.

## 15. Automações

Garanta a integração entre:

- Interpretador.
- Normalizador.
- Parser.
- Resolvedor.
- Executor.
- Verificador.
- Sistema de comandos complexos.
- Interface.

A interface deverá acompanhar o resultado real das ações.

Não declare sucesso quando a execução não tiver sido confirmada.

Preserve os mecanismos de segurança e validação existentes.

Atalhos, comandos favoritos e plugins não deverão contornar o fluxo oficial de execução.

---

# FASE 05 — PESQUISA E DESIGN SYSTEM

## 16. Pesquisa de referências desktop

Antes de reconstruir a camada visual, analise:

**ChatGPT Desktop**

https://chatgpt.com/download/

Estude chat, histórico, anexos, voz e acesso rápido.

**Raycast**

https://www.raycast.com/

Estude produtividade, comandos, atalhos e pesquisa centralizada.

**Microsoft PowerToys**

https://learn.microsoft.com/pt-br/windows/powertoys/command-palette/overview

Estude organização das funcionalidades, extensibilidade e navegação por teclado.

**Microsoft Fluent Design**

https://learn.microsoft.com/en-us/windows/apps/design/

Estude tipografia, hierarquia visual e experiência desktop.

**WCAG 2.2**

https://www.w3.org/TR/WCAG22/

Utilize os critérios aplicáveis de acessibilidade AA.

Não copie integralmente esses aplicativos.

Extraia princípios de design, organização e produtividade.

## 17. Identidade visual

Crie o design system:

**AUTOWORK — Neural Core Edition**

Paleta:

- Fundo absoluto: #000000.
- Superfícies: #0A0A0A.
- Campos de informação: #141414.
- Bordas: #404040.
- Prata metálico: #A6A6A6.
- Prata luminoso: #D9D9D9.
- Branco puro: #FFFFFF.

A interface deverá combinar:

- Futurismo.
- Robótica.
- Minimalismo.
- Sofisticação.
- Profundidade tridimensional.
- Iluminação metálica.
- Identidade tecnológica inspirada no JARVIS.

Não utilize azul ou neon colorido.

Mantenha o preto predominante, aumentando o brilho dos elementos gráficos.

Implemente reflexos metálicos, iluminação radial, brilho nas bordas e transições suaves.

---

# FASE 06 — NOVO NÚCLEO ROBÓTICO

## 18. Substituição da esfera antiga

Remova a representação visual da esfera antiga.

Desenvolva um núcleo robótico luminoso composto por:

- Núcleo branco de energia.
- Segmentos mecânicos independentes.
- Placas metálicas móveis.
- Listras geométricas.
- Anéis concêntricos luminosos.
- Estruturas orbitais.
- Linhas radiais.
- Partículas de energia.
- Conexões neurais.
- Camadas com diferentes velocidades de rotação.
- Iluminação tridimensional.
- Movimentos coordenados.

Não utilize apenas círculos estáticos ou anéis vazios.

Utilize WebGL e shaders para desenvolver uma estrutura visualmente sofisticada.

O núcleo deverá permanecer luminoso e visualmente presente mesmo em repouso.

## 19. Reatividade real ao áudio

Conecte o núcleo visual aos dados reais provenientes do microfone e do Piper.

Fluxo de entrada:

Microfone → Captura Python → RMS → API local → Interface → Núcleo robótico.

Fluxo de saída:

Piper → PCM → Reprodução → RMS → API local → Interface → Núcleo robótico.

Implemente:

- Interpolação temporal.
- Suavização de amplitude.
- Variação de brilho.
- Expansão mecânica.
- Movimentação dos segmentos.
- Ondas luminosas.
- Pulsos nas conexões neurais.

Utilize inicialmente entre 20 e 30 eventos de amplitude por segundo, com interpolação gráfica para até 60 FPS.

Caso represente frequências individuais, utilize FFT sobre áudio real.

Não simule níveis de áudio aleatórios.

A animação deverá acompanhar o áudio efetivamente reproduzido.

## 20. Estados visuais

Implemente representações coerentes para:

- STARTING.
- IDLE.
- LISTENING.
- TRANSCRIBING.
- THINKING.
- EXECUTING.
- SPEAKING.
- SUCCESS.
- ERROR.
- DISCONNECTED.
- RECONNECTING.

Mapeie esses estados aos eventos reais do núcleo.

Diferencie estado operacional e estado de conexão.

Durante uma desconexão, preserve uma animação decorativa discreta, sem simular atividade operacional.

## 21. Sistema neural de fundo

Aumente significativamente a quantidade de partículas e conexões.

Implemente:

- Partículas brancas luminosas.
- Linhas retas.
- Impulsos elétricos.
- Diferentes profundidades.
- Movimento fluido.
- Conexões temporárias com o núcleo.
- Reação discreta ao cursor.
- Atividade visual sincronizada com estados reais.

Durante a fala, propague impulsos luminosos pela rede.

Durante o processamento, permita a convergência visual de determinados impulsos para o núcleo.

Distribua as partículas de maneira equilibrada.

Utilize WebGL, Canvas e particionamento espacial para reduzir o custo computacional.

A rede neural visual deverá ser identificada como representação artística, não como monitoramento real dos modelos de IA.

---

# FASE 07 — INTERFACE E EXPERIÊNCIA DO USUÁRIO

## 22. Tipografia

Utilize preferencialmente:

- Space Grotesk para títulos.
- Inter para textos e mensagens.
- JetBrains Mono para códigos e informações técnicas.

Escala inicial:

| Elemento | Tamanho |
|---|---|
| Título principal | 32–36 px |
| Títulos de páginas | 26–30 px |
| Títulos de seções | 22–24 px |
| Mensagens | 18–20 px |
| Campo de digitação | 16–18 px |
| Menu lateral | 16 px |
| Botões | 16 px |
| Informações secundárias | 14 px |

Utilize unidades relativas e tokens CSS.

Disponibilize escalas de 100%, 125%, 150%, 175% e 200%.

Inclua as fontes localmente, respeitando suas licenças.

Não permita sobreposição de componentes, textos cortados ou perda de funcionalidade.

## 23. Layout principal

Organize a interface em três regiões.

**Barra lateral retrátil:**

- Novo chat.
- Central.
- Histórico.
- Memória.
- Automações.
- Funcionalidades.
- Plugins.
- Configurações.
- Diagnóstico.

**Área principal:**

- Núcleo robótico luminoso.
- Estado operacional.
- Indicador de conexão.
- Área de conversa ampliada.
- Atalhos de produtividade.

**Barra inferior compacta:**

- Campo de mensagem.
- Botão de enviar.
- Microfone.
- Anexar arquivos.
- Cancelar processamento, quando suportado.

Remova os grandes cartões de telemetria e transcrição recente da tela principal.

Mova as informações técnicas para o diagnóstico.

Integre as transcrições diretamente à conversa.

Permita reduzir ou ocultar o núcleo robótico para ampliar a leitura das mensagens.

## 24. Sistema de conversa

Implemente:

- Mensagens do usuário identificadas.
- Respostas do AUTOWORK identificadas.
- Histórico unificado de voz e texto.
- Markdown seguro.
- Blocos de código.
- Cópia de respostas.
- Pesquisa de conversas.
- Renomeação.
- Exportação.
- Organização por data.
- Rolagem otimizada.
- Respostas progressivas, quando suportadas.
- Persistência entre sessões.

A área de conversa deverá ser significativamente maior que na versão anterior.

Mantenha o campo de digitação compacto.

Não duplique mensagens ao receber eventos da API.

---

# FASE 08 — ACESSIBILIDADE E PRODUTIVIDADE

## 25. Acessibilidade

Adote os critérios aplicáveis da WCAG 2.2 AA.

Implemente:

- Contraste mínimo de 4,5:1 para textos comuns.
- Contraste de 3:1 para textos grandes e componentes essenciais, conforme os critérios aplicáveis.
- Navegação por teclado.
- Indicadores de foco.
- HTML semântico.
- Identificação acessível de botões.
- Compatibilidade com leitores de tela.
- Redimensionamento até 200%.
- Áreas de interação preferencialmente de 44 × 44 pixels.
- Controle de luminosidade.
- Redução de movimento.
- Desativação de partículas.
- Transcrição das respostas faladas.
- Indicadores textuais de estados.
- Atalhos configuráveis.

Evite flashes rápidos.

Não dependa exclusivamente de cores ou animações para comunicar informações importantes.

Teste diferentes escalas de exibição e o Narrador do Windows.

## 26. Central de produtividade

Implemente:

- Comandos favoritos.
- Automações frequentes.
- Aplicativos recentes.
- Histórico de tarefas.
- Pesquisa de funcionalidades.
- Atalhos personalizáveis.
- Sugestões de comandos suportados.
- Reutilização de sequências de automação autorizadas.
- Indicadores de tarefas concluídas.

Crie uma paleta de comandos acessível por Ctrl + K ou outro atalho configurável.

O usuário deverá encontrar e executar funcionalidades sem navegar por diversas páginas.

## 27. Janela de acesso rápido

Inspirando-se no Raycast e ChatGPT Desktop, desenvolva uma janela compacta de produtividade.

Permita:

- Digitar comandos.
- Ativar o microfone.
- Pesquisar funcionalidades.
- Abrir aplicativos.
- Acessar favoritos.
- Consultar respostas recentes.

Utilize um atalho global configurável.

Avalie Ctrl + Espaço como configuração inicial, verificando conflitos com o sistema.

Essa janela deverá compartilhar o mesmo núcleo e a mesma sessão da aplicação principal.

## 28. Economia de tempo

Crie indicadores de produtividade fundamentados em dados reais:

- Automações concluídas.
- Tarefas executadas.
- Comandos mais utilizados.
- Frequência de utilização.
- Taxa de sucesso.
- Tempo de execução.
- Estimativa de tempo economizado.

Calcule a economia de tempo somente quando existir uma duração manual medida ou informada pelo usuário para comparação.

Não invente estatísticas de produtividade.

---

# FASE 09 — ANEXOS, MEMÓRIA E PLUGINS

## 29. Sistema de anexos

Implemente ou preserve:

- Seleção de arquivos.
- Drag and drop.
- Colagem de imagens.
- Miniaturas.
- Remoção de anexos.
- Progresso de processamento.
- Associação dos arquivos às conversas.

Prepare suporte para formatos efetivamente processáveis pelo núcleo, incluindo imagens, PDFs, textos, planilhas e código-fonte.

Valide formatos, tamanhos e permissões.

Não execute arquivos recebidos.

Diferencie o armazenamento local do envio de conteúdo a provedores externos.

Solicite autorização adequada antes de transmitir conteúdo sensível.

Não simule análise de arquivos que os modelos configurados não conseguem processar.

## 30. Memória

Preserve ou implemente uma área que permita:

- Consultar informações armazenadas.
- Editar informações.
- Remover informações.
- Visualizar preferências.
- Identificar a origem das informações.
- Consultar contextos anteriores.

Diferencie memória persistente de histórico conversacional.

Não apresente dados armazenados como memória operacional se eles não estiverem integrados ao processamento do assistente.

## 31. Plugins e funcionalidades

Crie uma central integrada às capacidades reais do núcleo.

Apresente:

- Nome.
- Descrição.
- Versão.
- Permissões.
- Compatibilidade.
- Estado.
- Configurações.
- Ativação e desativação.

Prepare a arquitetura para expansão futura.

Não execute automaticamente código externo.

Não declare módulos inexistentes como operacionais.

---

# FASE 10 — ENGENHARIA DE SOFTWARE E DESEMPENHO

## 32. Organização do código

Mantenha toda a aplicação desktop em APP_AUTOWORK.

Separe:

- Componentes visuais.
- Páginas.
- Tipografia.
- Design system.
- Acessibilidade.
- Núcleo robótico.
- Animações.
- Shaders.
- Sistema neural.
- Comunicação.
- Áudio.
- Estados.
- Chat.
- Produtividade.
- Anexos.
- Memória.
- Plugins.
- Segurança.
- Testes.
- Empacotamento.
- Documentação.

Aplique baixo acoplamento, alta coesão, responsabilidade única e reutilização de componentes.

Evite arquivos monolíticos e refatorações desnecessárias.

Separe código-fonte dos dados pessoais gerados durante a execução.

Utilize os diretórios de dados apropriados do sistema operacional.

## 33. Otimização computacional

Implemente:

- Renderização acelerada por GPU, quando disponível.
- Carregamento sob demanda.
- Reutilização de componentes.
- Limitação de FPS.
- Redução adaptativa de partículas.
- Paginação do histórico.
- Filas e caches limitados.
- Suspensão de animações quando minimizado.
- Liberação de recursos gráficos.
- Prevenção de vazamentos de memória.
- Encerramento adequado de processos.

Disponibilize quatro perfis gráficos:

**Econômico:** até 30 FPS e efeitos reduzidos.

**Equilibrado:** até 60 FPS e qualidade adaptativa.

**Imersivo:** maior luminosidade, partículas e detalhes gráficos.

**Acessível:** movimento reduzido, contraste elevado e fontes maiores.

Mantenha o perfil equilibrado como padrão.

Prepare a camada gráfica para Windows, Linux e macOS, sem declarar compatibilidade com plataformas não testadas.

---

# FASE 11 — TESTES E VALIDAÇÃO

## 34. Testes de ponta a ponta

Execute obrigatoriamente:

| Cenário | Resultado esperado |
|---|---|
| Comando de voz | Reconhecimento, interpretação, execução, verificação e resposta |
| Conversação por voz | Chatbot, resposta textual e Piper |
| Comando por texto | Processamento pelo núcleo oficial |
| Desconexão | Interface responsiva e reconexão |
| Microfone indisponível | Chat manual permanece funcional |
| Falha do Piper | Resposta textual preservada |
| Falha de provedor externo | Tratamento de erro |
| Solicitações simultâneas | Concorrência controlada |
| Mensagem duplicada | Nenhuma automação repetida |
| Envio de arquivos | Processamento seguro ou limitação informada |
| Reinicialização | Histórico preservado |
| Janela minimizada | Redução do consumo gráfico |
| Encerramento | Ausência de processos órfãos |

Utilize mocks nos testes iniciais.

Realize testes operacionais reais somente em ações seguras e autorizadas.

Preserve e execute a suíte de testes do núcleo.

Investigue e corrija regressões.

## 35. Testes de usabilidade

Valide:

- Abrir aplicativos por voz.
- Enviar comandos escritos.
- Localizar funcionalidades.
- Consultar conversas anteriores.
- Anexar imagens.
- Ativar e desativar o microfone.
- Aumentar fontes.
- Navegar somente pelo teclado.
- Utilizar o aplicativo sem animações.
- Utilizar a janela rápida.
- Recuperar a conexão.

Compare a quantidade de interações e o tempo necessário para concluir tarefas equivalentes na versão anterior e na versão 0.5.

Identifique etapas desnecessárias e simplifique os fluxos.

## 36. Segurança

Verifique:

- Autenticação da API local.
- Validação de contratos.
- Permissões mínimas do Tauri.
- Proteção das credenciais.
- Segurança de arquivos anexados.
- Sanitização de Markdown.
- Prevenção de solicitações duplicadas.
- Isolamento de plugins.
- Preservação das confirmações de ações de alto impacto.

Nenhum elemento visual deverá contornar as regras operacionais do núcleo.

---

# FASE 12 — MÉTRICAS E BENCHMARKS

## 37. Métricas de reconhecimento e processamento

Registre:

- Tempo de captura.
- Tempo de reconhecimento.
- Tempo entre o final da fala e a transcrição.
- Latência da API local.
- Tempo de interpretação.
- Tempo de execução.
- Tempo de verificação.
- Tempo de geração da resposta.
- Tempo até o início da síntese.
- Tempo até o início da reprodução.
- Latência de reação visual.
- Tempo total da solicitação.

Avalie WER quando houver transcrições de referência suficientes.

Meça separadamente a precisão de reconhecimento e a taxa de acerto da intenção operacional.

## 38. Comparação de desempenho

Compare a versão anterior com a versão 0.5 utilizando condições equivalentes.

Registre:

- RAM em repouso.
- Pico de RAM.
- CPU.
- GPU.
- FPS.
- Tempo por quadro.
- Tempo de inicialização.
- Latência da API.
- Tempo de reconexão.
- Consumo durante automações.
- Consumo durante síntese.
- Consumo com a janela minimizada.

Inclua os processos filhos do WebView e do núcleo Python.

Diferencie medições reais de resultados simulados.

Não invente melhorias de desempenho.

---

# FASE 13 — VERSIONAMENTO E INSTALADOR

## 39. Versionamento

Atualize a identificação do AUTOWORK para:

**0.5.0**

Revise:

- tauri.conf.json.
- Cargo.toml.
- Metadados da aplicação.
- Tela de informações.
- Documentação.
- Notas de lançamento.
- Configurações de empacotamento.

Preserve os dados das versões anteriores.

Não apague conversas, memórias ou configurações.

## 40. Geração do instalador

Somente após validar os requisitos essenciais, gere um instalador Windows utilizando Tauri 2 e NSIS.

Nome desejado:

`AUTOWORK_v0.5.0_Setup.exe`

O instalador deverá incluir ou provisionar:

- Interface desktop.
- Núcleo Python.
- API local.
- Dependências operacionais.
- SpeechRecognition.
- Piper TTS.
- Modelo Faber Medium.
- Fontes.
- Recursos gráficos.
- Configurações padrão.
- WebView2 Runtime, quando necessário.

Verifique as licenças dos componentes distribuídos.

O aplicativo instalado deverá funcionar sem depender do VS Code, terminal ou diretório original do projeto.

Não inclua credenciais privadas.

Organize os artefatos finais em uma pasta exclusiva de distribuição, como:

    APP_AUTOWORK/
        releases/
            v0.5.0/
                AUTOWORK_v0.5.0_Setup.exe
                RELEASE_NOTES.md
                SHA256SUMS.txt

## 41. Testes da versão instalada

Valide, preferencialmente em ambiente isolado:

- Instalação.
- Primeira inicialização.
- Inicialização automática do núcleo.
- Comunicação pela API.
- Reconhecimento de voz.
- Chatbot, quando configurado e autorizado.
- Piper TTS.
- Animação reativa ao áudio.
- Execução de comandos seguros.
- Persistência de dados.
- Reinicialização.
- Encerramento.
- Desinstalação.

Não considere a geração do arquivo EXE como prova de funcionamento.

Caso não seja possível testar o instalador, identifique-o como não validado, explicando a limitação.

---

# FASE 14 — ENTREGA FINAL

## 42. Relatório de conclusão

Entregue um relatório contendo:

- Resumo executivo.
- Arquitetura anterior e atual.
- Matriz de funcionalidades.
- Referências de design utilizadas.
- Capturas de tela.
- Nova tipografia.
- Núcleo robótico luminoso.
- Sistema neural.
- Resultados do reconhecimento de voz.
- Resultados do chatbot.
- Resultados do Piper.
- Testes da API.
- Testes de integração.
- Testes de acessibilidade.
- Métricas de produtividade.
- Benchmarks.
- Arquivos criados e modificados.
- Dependências instaladas.
- Instalador gerado.
- Caminho absoluto do instalador.
- Instruções de instalação.
- Limitações.
- Pendências.

## 43. Critérios finais de aprovação

A missão somente poderá ser declarada integralmente concluída quando:

- O núcleo estiver integrado à interface.
- O reconhecimento de voz funcionar corretamente.
- Os comandos por texto e voz funcionarem.
- As respostas aparecerem na conversa.
- O Piper estiver integrado.
- O núcleo robótico reagir ao áudio real.
- A API possuir recuperação de falhas.
- A interface estiver visualmente aprimorada.
- As fontes estiverem maiores e acessíveis.
- As funcionalidades de produtividade estiverem integradas.
- Os testes essenciais estiverem aprovados.
- O instalador estiver gerado e validado.

Se algum requisito estiver bloqueado por hardware, credenciais, permissões ou dependências externas, documente-o.

Não declare sucesso integral enquanto existirem requisitos essenciais não validados.

---

# ORDEM FINAL DE EXECUÇÃO

Execute efetivamente todas as fases desta missão.

Comece pela auditoria do repositório, preserve as implementações existentes e corrija a comunicação entre a interface e o núcleo.

Em seguida, estabilize reconhecimento de voz, chatbot, respostas, síntese Piper e execução de automações.

Somente depois consolide a nova identidade visual, o núcleo robótico luminoso, as conexões neurais, a tipografia, a acessibilidade e os recursos de produtividade.

Realize testes, corrija regressões, execute benchmarks e finalize a versão 0.5.0.

Gere o instalador funcional para Windows após a validação.

Mantenha o arquivo MISSION_V050.md atualizado para permitir a continuidade do trabalho caso a execução seja interrompida.

Não encerre a missão apenas apresentando planejamento.

Implemente, teste, corrija, valide, compile e entregue.

O objetivo final é disponibilizar uma versão do AUTOWORK que seja bonita, eficiente, acessível, confiável e útil no ambiente profissional.
