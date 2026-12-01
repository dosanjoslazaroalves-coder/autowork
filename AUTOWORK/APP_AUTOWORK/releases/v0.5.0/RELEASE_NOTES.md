# AUTOWORK 0.5.0 — Neural Core Edition

## Instalação

Baixe `AUTOWORK_v0.5.0_Setup.exe` nesta versão e siga as [instruções de instalação](https://github.com/dosanjoslazaroalves-coder/autowork#baixar-e-instalar). O pacote Tauri/NSIS inclui núcleo Python, API local, SpeechRecognition/PyAudio, Piper Faber e dependências. WebView2 é provisionado quando necessário. Python, VS Code e terminal não são necessários. O instalador não possui assinatura digital.

## Implementação

- Comunicação autenticada e handshake/protocolo 1, Channels nativos, heartbeat e reconexão. Uma operação por vez; solicitações duplicadas e incertas não são reaplicadas.
- Conversas de voz/texto em SQLite, sessões compartilhadas, busca, renomeação, exportação e importação do histórico Tauri anterior sem apagar sua origem.
- Microfone selecionável, teste/calibração, sensibilidade, ativação configurável, modo uma frase por ativação; captura suspensa durante a fala. Piper local com RMS real e blocos PCM de 40 ms.
- Núcleo WebGL mecânico segmentado; rede artística, fontes locais licenciadas, quatro perfis gráficos, redução de movimento, contraste/foco, escalas 100–200% e paleta de comandos.
- Favoritos/atalhos/central de produtividade e plugins integrados ao executor oficial. Memórias com origem e consentimento de contexto externo. Estatísticas somente de operações reais; economia depende de duração manual informada.
- Anexos locais de texto/código, PDF textual e XLSX com limites; imagens têm armazenamento e miniatura, sem análise visual. Consentimento antes de enviar conteúdo ao Gemini. Macros, executáveis e conteúdo como comando operacional são recusados.
- Sidecar em diretório, sem extração onefile em cada inicialização. Fontes Electron legadas preservadas fora do fluxo ativo.

## Validação realizada

376 testes e 74 subtestes passaram. UI com API real e testes nativos Tauri passaram, incluindo duas janelas no mesmo núcleo, Piper/RMS, controles de microfone, recuperação e persistência sem reexecução. Captura física de áudio passou. STT Google reconheceu uma referência sintetizada e o executor abriu a Calculadora com confirmação.

## Limites

A fala de uma pessoa ao microfone e o Narrador Windows não foram validados. WER de uma única referência sintética não representa precisão humana. GroqCloud/Gemini reais não foram habilitados ou chamados nos testes. Reconhecimento Google exige internet. Não há OCR, análise visual de imagens, full-duplex, certificação WCAG integral, GPU quantificada ou compatibilidade Linux/macOS testada. Os benchmarks são amostras individuais com limitações descritas no relatório; não há promessa de melhoria percentual.

O instalador foi compilado, mas o teste de inicialização da instalação nesta sessão foi bloqueado pelo Windows com “Realocação Inválida da DLL do Sistema”; o instalador de controle 0.4 apresentou o mesmo erro. Não afirmamos que a cópia instalada foi validada. Detalhes em `APP_AUTOWORK/docs/mission07/FINAL_REPORT.md`.

## Licenças e privacidade

Nenhuma credencial acompanha o pacote. Piper é GPL-3.0-or-later; inventário, avisos e código-fonte do projeto estão publicados neste repositório. O modelo Faber teve SHA-256 verificado contra o upstream e usa corpus CC0 e base Hi-Fi TTS (Cori Samuel, leitor 92), CC BY 4.0, com cartões e atribuição. A publicação não altera as licenças dos componentes.

Para o resultado exato da instalação de teste, consulte APP_AUTOWORK/docs/mission07/FINAL_REPORT.md. Geração do EXE, isoladamente, não comprova funcionamento.
