# Missão 06 — progresso

- Pedido: refinamento Tauri 2, integração real, NSIS validado; sem commit/push.
- Usuário autorizou instalação de Rust, Tauri CLI e componentes Windows de build.
- Alterações preexistentes amplas preservadas. Interface ativa: tauri-app/web; backend python/api.py -> service.py -> core/servico_api.py. Rust bridge.rs supervisiona API autenticada.
- Skill codex-token-discipline carregada; Serena ausente no registro completo; RTK ausente. Modelo/configuração não alterados.
- Baseline: 16 testes API passaram em 6,62s; testes de voz nesses testes usam monkeypatch, não validam hardware.
- Corrigido estado desconectado e RMS residual; visualização browser sem bridge informa indisponibilidade, não simula núcleo.
- Telemetria/transcrição movidas a diagnóstico; conversa maior, composição compacta/autoaltura; shader mais luminoso; rede aumentada com células espaciais; Markdown limitado seguro e cópia; eventos de voz integrados ao histórico com chaves de evento e correlação de comandos.
- Empacotador removido Kokoro/misaki e adaptado para Piper/onnxruntime/provedores/modelo existente. Build em andamento, não validado.
- Render Edge via Playwright: zero erros JS; DISCONNECTED real em preview sem Tauri; captura after.png inspecionada. Não há captura antes; não inventar baseline.
- Compilação: Rustup instalado via winget; MSVC e cargo install tauri-cli em andamento.
- Pendências: concluir builds, testes gráficos/interações/segurança, controles gráficos individuais, anexos reais, runtime API/Rust/voz, benchmarks, NSIS, instalação isolada e desinstalação. Não declarar missão concluída.

## Verificações adicionais
- Suíte completa: 342 testes + 74 subtestes passaram em 45,92s (4 avisos).
- Smoke HTTP real: startup 22,722s; comando horário 1,611s; autenticação e idempotência passaram; TTS desligado somente nesse smoke. Scripts verify-local-api.py e verify-desktop-ui.cjs adicionados.
- Piper real: síntese/reprodução OK; 39 amostras RMS, pico 0,3314; duração áudio 2,252s; síntese 4,616s; pico RSS amostrado 194846720 bytes. Ambiente sob compilação concorrente.
- UI: sete controles, Markdown seguro, diagnóstico, composição e desconexão passaram no Edge; captura after.png atualizada. Sem baseline anterior mensurado.
- Rustup instalado. Tauri CLI falhou por link.exe ausente enquanto MSVC instala; esperar conclusão do SDK antes de repetir.
- Primeiro PyInstaller interrompido de forma direcionada após coletar módulos de treinamento. Build corrigido em execução com exclusão torch/tensorflow/transformers/pytest/piper.train e coleta restrita Piper/onnxruntime.

## Continuação
- Sidecar final gerado: python/autowork-api.exe, 189762058 bytes. Smoke a partir de pasta temporária passou: startup 57,679s; comando 2,873s; autenticação e idempotência OK. TTS desligado nesse smoke.
- MSVC/Windows SDK concluídos, Rustup instalado, CLI oficial pré-compilado @tauri-apps/cli 2.13.0 via pnpm dlx disponível. cargo check passou em 4m31s.
- NSIS release em compilação (sessão 68626), log tauri-build.log. Frontend ainda pode mudar antes da macro tauri::generate_context compilar.
- Anexos textuais reais incluídos no corpo de comando existente: TXT/MD/JSON/CSV UTF8 até 2048 bytes, rejeita binário, limite combinado 4000 caracteres. Sem PDF/imagem. Teste UI passou com seleção, remoção e rejeição de .exe.
- verify-tauri-runtime.cjs preparado para porta WebView2 diagnóstica 19226 somente durante teste; usar app instalado, verificar chat e coletar screenshot/RTT/FPS. Ainda não executado.
- collect-release.ps1 preparado para copiar NSIS com versão e SHA256. Ainda não executado.
- Skill codex-token-report carregada. zsh/Ruby/sqlite3 não disponíveis; não consultar logs brutos nem inventar estatística de tokens. RTK e Serena indisponíveis.

- Release Tauri compilada em 9m33s; teste runtime real passou: ready, chat, estado SPEAKING, 59 FPS, RTT5,1ms; screenshot installed-app.png é da release antes da instalação, renomear ou substituir após teste instalado.
- Processo14748 fechado com CloseMainWindow; Python24468 encerrou junto (não encontrado após saída). Sem matar processo arbitrário.
- NSIS primeira tentativa falhou os error32 após abrir executável durante compactação. Não repetir isso. Segunda tentativa bundle falhou PATH cargo ausente. Terceira com PATH local corrigido em execução sessão de ferramenta mais recente; log tauri-bundle.log. Não abrir exe até bundle terminar.
- STT real com áudio conhecido sintetizado por Piper retornou que horas são agora sem erro. Não foi microfone ao vivo.
- benchmark-release-idle.json inclui fase ainda sujeita a TTS/inicialização, não chamar repouso controlado: RSS somado706662400bytes, CPU107,79% de um núcleo, seis lógicos. Repetir após estabilidade no instalado.

## Falha TTS investigada e corrigida
- Primeiro instalador NSIS compilado/instalado, exit0. Chat instalado passou; RTT4,8ms,60FPS,4mensagens persistidas. Runtime PID18868/API18512.
- TTS ficou FALANDO indefinidamente. Reproduzido também no source; dump de threads apontou primeiro import NumPy na thread autowork-tts-api, extensão nativa bloqueada.
- api.main agora importa numpy/sounddevice/piper na thread principal se TTS habilitado. Smoke source --tts passou: IDLE, RMSmáximo0,149289, startup4,462s, comando1,221s. Voice busy agora HTTP409 em vez500; teste novo.
- Suíte depois dessa correção:343testes+74subtestes passaram em24,56s.
- Reconexão instalada passou ao encerrar API18512 de forma direcionada: novoPID14112 pronto em22,703s; voz iniciar/parar passou antes de TTS.
- Cópia instalada anterior fechada normalmente e desinstalada:exit0,exe removido. Não usar a release anterior como final; precisa substituir releases/AUTOWORK_0.4.0_Setup.exe e seu SHA.
- Sidecar atualizado em build: sessão45380, sidecar-build-final.log. Tauri atual em build --no-bundle: sessão21350, tauri-build-final.log; novo evento desktop://minimized pausa render pois benchmark anterior minimizado ainda consumiaCPU.
- NSIS compression agora zlib (opção oficial) para evitar vários minutos recomprimindo sidecar já comprimido. Após ambos builds terminarem: smoke sidecar --tts deve exigirIDLE e RMS>0; bundle oficial; collect-release; instalar isolado, testar runtime/voz/TTS-RMS/persistência/minimizacao e desinstalar.
- Não alterar config Codex; hash segue idêntico. Sem commit/push.
