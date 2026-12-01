# AUTOWORK 0.4.0 — Missão 06

Instalador Windows x64 por usuário: `AUTOWORK_0.4.0_Setup.exe`.
Confira sua integridade com `Get-FileHash -Algorithm SHA256` e compare com
`SHA256SUMS.txt`. Execute o instalador e siga as telas para escolher pasta e
atalho. WebView2 é provisionado pelo bootstrapper oficial quando ausente;
essa etapa pode exigir internet. O Python do sistema não é necessário.

## Alterações

- Interface Tauri 2 em JavaScript puro, identidade preta/branca/prateada.
- Núcleo WebGL mais luminoso, contingência Canvas e animação discreta desconectada.
- Rede ampliada, distribuição equilibrada e busca de vizinhos por células espaciais.
- Conversa ampliada, compositor compacto, Markdown limitado sem HTML executável e cópia de código.
- Histórico unificado de texto/eventos de voz, correlação de requisições e eventos para evitar duplicação.
- Anexos textuais UTF-8 TXT/MD/JSON/CSV até 2 KB, dentro do limite conjunto de 4000 caracteres. PDF e imagens não são processados.
- Telemetria e transcrição recente na página Diagnóstico.
- Três perfis gráficos e ajustes de brilho, partículas, conexões, velocidade, FPS, resolução da esfera e halos.
- Núcleo Python empacotado com Piper `pt_BR-faber-medium`, API autenticada, supervisão pelo Rust e idempotência.

## Configuração e dados

Credenciais GroqCloud/Gemini não são incluídas. Configure as variáveis de ambiente
dos provedores na conta Windows antes de abrir o aplicativo; o comando de
horário e recursos locais não exigem essas credenciais. O reconhecimento Google
existente exige conectividade. Microfone e saída de áudio dependem das permissões
e dispositivos Windows. Histórico e dados do núcleo usam o perfil local do
aplicativo, preservado fora da pasta do executável.

O pacote não possui assinatura digital comercial. O Windows pode exibir
um aviso de editor desconhecido. Não há atualização automática configurada.

## Evidências e limites

Consulte `../docs/mission06/VALIDATION.md` e os relatórios JSON nessa pasta.
Suíte: 343 testes e 74 subtestes passaram; smoke HTTP e sidecar autônomo,
renderização, segurança de Markdown, TTS real e STT com frase conhecida passaram.
Não existe captura anterior nem benchmark anterior controlado para comparação.
GPU e tokens da sessão não foram medidos. Não há percentual comprovado de economia.


## Validação da instalação final

Instalação, chat pela ponte Rust, TTS com RMSreal e retornoIDLE, controle do microfone, persistência após reinício, encerramento do núcleo e desinstalação passaram no Windows11 atual. A cópia de teste foi removida. Não foi usada uma VM limpa. Consulte `../docs/mission06/FINAL_REPORT.md` para métricas e limites. A inicialização fria observada do sidecar foi53,676s; não há baseline anterior controlado. Transcrição de fala ao vivo e provisionamento do WebView2 em máquina sem runtime não foram validados.

A inicialização de bibliotecas nativas de áudio foi movida para a thread principal para corrigir TTS bloqueado. O NSIS usa ZLIB, opção oficial: https://v2.tauri.app/reference/config/#nsiscompression .
