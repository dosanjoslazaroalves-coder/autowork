# Auditoria funcional — missão 07

Inventário integral de fontes: inventory-before.txt. Símbolos e chamadas Python: core-map-before.json. Alterações anteriores preservadas: git-status-before.txt. Baseline: 326 testes do núcleo, 17 da API e 74 subtestes aprovados.

| Capacidade | Responsável / fluxo | Situação de entrada | Integração 0.5 / dependências / verificação |
|---|---|---|---|
| Microfone | audio/captura.py → Orquestrador | Captura real; dispositivo padrão; frases até 10 s | Dispositivo selecionável, teste/calibração local, limiar validado, parada cooperativa; desktop 45 s/pausa 0,9 s; terminal preservado. Captura física passou; fala humana não avaliada. |
| STT | audio/reconhecimento.py | Google recognize_google pt-BR, frases completas | Timeout de rede mantido; métricas de captura/STT e fim de fala estimado. Referência sintética real reconhecida; internet necessária. |
| Ativação | audio/wake_word.py / modo escuta | Work/variantes, janela ativa 180 s | Correspondência de palavras completas, palavra configurável, modo uma frase por ativação; testes protegem contra workshop/automação. |
| Voz/texto | core/orquestrador.py; core/servico_api.py | Pipeline compartilhado; IDs apenas textuais | IDs também para voz; eventos correlacionados; persistência de ambos; half-duplex; fonte do áudio publicada. |
| Chatbot/contexto | dispatcher → conversa/chatbot.py → providers/gemini_client.py | Gemini só com elegibilidade; contexto volátil | Contexto de sessão restaurado do banco; memória somente com consentimento de envio; anexos não entram no interpretador. Provedor real não habilitado/testado. |
| Apresentação/personalidade | apresent.py; persn_emcoes; personalidade.py | Existentes, feedback e estilo de fala | Preservados; política de voz e caminho Piper existentes; sem segundo executor no frontend. |
| Operações | interpretador → normalizador/parser/resolvedor → executor/verificador | Catálogo e contratos com confirmação | Preservados; política de plugins antes da execução e reavaliada para agendamentos. Calculadora aberta com confirmação em teste de voz sintética/STT real. |
| Complexos/cancelamento | sist_comd_complex, gerenciador_tarefas, fila/agendador | Execução e controle no núcleo | Interface acompanha o resultado; cancelamento cooperativo de sequência via núcleo; atalhos/favoritos enviam comandos oficiais. Sem reversão de ações concluídas. |
| Piper | audio/tts.py, config_tts.py | Faber, carga única, PCM incremental, trava global | Blocos de 40 ms e RMS reais; sem WAV temporário no uso normal. Reprodução física passou; síntese e tempos medidos, sem alegar ganho em condições diferentes. |
| API | python/api.py, service.py / bridge.rs | FastAPI loopback e eventos polling, autenticação opcional manual | Autenticação falha fechada; handshake/protocolo/heartbeat; Channels Tauri a ~25 Hz; 1 operação, rejeição imediata de concorrência; limites de corpo; Origin web recusado. |
| Idempotência/recuperação | requests.sqlite3 / supervisor Rust | Registro durável e reinício do filho | GET de reconciliação sem executar; resultado incerto não é repetido; trava de perfil impede núcleos duplicados; contexto/histórico no banco independente. |
| Histórico | frontend localStorage | 500 mensagens na janela; sem sessões | SQLite desktop, sessões compartilhadas, paginação por cursor estável, busca/renomeação/exportação; legado importado sem apagar origem. |
| Memória | Sem API anterior | Página informava indisponibilidade | CRUD com origem e autorização individual; somente autorizadas integradas ao contexto Gemini. Conteúdo local não é anunciado como raciocínio. |
| Plugins | Sem catálogo anterior | Nenhum plugin exposto | Catálogo real de grupos integrados, versão/permissões/compatibilidade e bloqueio efetivo; nenhum código externo executado. |
| Anexos | Texto até 2 KB anexado ao comando | Texto limitado, risco de confundir dados com instrução operacional | Arquivos locais validados até 5 MiB, quota 200 MiB/1000; texto/código, PDF textual, XLSX valores; PNG/JPEG/WebP só armazenamento/miniatura. Texto extraído até 12000 caracteres, sem OCR, sem execução de macros/fórmulas, consentimento externo explícito. |
| Métricas | metricas.py / logs | Telemetria parcial, sem referência manual | Tarefas reais, confirmação separada de sucesso informativo; tempo economizado somente com duração manual informada e execução confirmada. |
| Gráficos | web/js/graphics.js, shaders, Canvas | Esfera WebGL, rede pequena | Núcleo mecânico segmentado, PCM real, rede artística particionada, 4 perfis, adaptação, pausa/minimização, descarte GPU. |
| Acessibilidade | HTML/CSS/JS | Controles básicos, fontes pequenas | Fontes locais, escala 100–200%, foco/semântica/teclado, diálogos nativos, labels, contraste monocromático, movimento/partículas/luminosidade; teste Narrador humano pendente. |
| Empacotamento | build-sidecar, Tauri 2 / NSIS | Sidecar onefile; instalador 0.4 | Migração para sidecar em diretório para evitar extração em cada abertura; recursos autônomos, sem segredos. Validação instalada ainda em execução. |

Não foram removidos módulos legados do usuário. O manifesto ativo usa exclusivamente Tauri; APP_AUTOWORK/src e scripts Electron históricos não são pontos de entrada nem são empacotados. Sem commit, tag ou push.
