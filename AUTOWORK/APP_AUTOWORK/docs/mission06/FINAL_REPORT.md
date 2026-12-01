# AUTOWORK — entrega da missão 06

Instalador final: `APP_AUTOWORK/releases/AUTOWORK_0.4.0_Setup.exe`.

SHA-256: `FF0CE864DC8155A35D33BEB40DFAECAACFC5E25C665C0A773C389DEAE13399CF`.

## Implementação

Tauri 2 preservado, com HTML/CSS/JavaScript puro. Interface reorganizada com núcleo e conversa lado a lado, telemetria/transcrição em Diagnóstico, composição compacta e expansão limitada. Esfera WebGL luminosa, contingência Canvas, rede com mais partículas e células espaciais para conexões, perfis e sete controles gráficos. Minimização pausa o desenho por evento nativo. Markdown limitado usa apenas nós de texto, sem executar HTML, com cópia de código.

O histórico recebe voz e texto; correlação por requisição e evento evita duplicar confirmações textuais. Anexos UTF-8 TXT/MD/JSON/CSV até 2 KB seguem como contexto textual no comando, respeitando o limite combinado de 4000 caracteres. Imagens/PDF não são processados.

A API autenticada continua delegando ao núcleo existente e preservando idempotência. O bloqueio do TTS foi reproduzido também fora do pacote: primeiro carregamento NumPy em thread assíncrona. A inicialização nativa na thread principal corrigiu o fluxo. Ocupação ao iniciar microfone retorna conflito409 com detalhe, sem esconder a causa.

## Verificações

- 343 testes e 74 subtestes passaram; quatro avisos de depreciação.
- Interface final no Edge: navegação, sete controles, compositor, desconexão, Markdown seguro e anexos passaram; nenhum erro JavaScript observado.
- API HTTP real e sidecar autônomo em pasta temporária: comando de horário, autenticação e idempotência passaram.
- Sidecar final com TTS: IDLE após a fala, RMSmáximo0,1922; síntese0,496s, áudio3,425s, pico RSSamostrado283770880bytes. Inicialização fria observada53,676s, comando1,248s. Esses valores são uma execução, sem comparação controlada anterior.
- Aplicativo instalado final: chat → Rust → API → núcleo → interface passou;60FPS, RTT9,1ms, TTS completou emIDLE com RMSmáximo0,2437; iniciar/parar microfone passou.
- Captura real do microfone padrão passou (1s PCM); STT real reconheceu frase conhecida sintetizada pelo Piper. Não houve teste de uma pessoa falando ao microfone.
- Reconexão automática após interrupção controlada do núcleo passou (22,703s na primeira instalação de teste).
- Instalação final exit0; ícone e atalhos do menu Iniciar/desktop presentes. Reinício preservou seis mensagens e reconectou o núcleo. Fechamento normal encerrou o Python. Desinstalação final exit0.
- Aplicativo instalado foi executado com cwd temporário; núcleo extraído do pacote com frozen=True, sem apontar AUTOWORK_CORE_PATH ao checkout. O modelo Piper e JSON estão no arquivo; .env/auth.json/credentials.json não foram encontrados na coleção do sidecar.

## Desempenho observado da versão final

Amostras de10s, árvore Tauri/WebView2/Python, seis processadores lógicos. CPU100% significa um núcleo lógico inteiro; RSSsomado contabiliza páginas compartilhadas mais de uma vez. Não é medida de memória física exclusiva. GPU não medida.

| Janela | RSSsomado final | Pico RSSsomado | CPU média em unidades de um núcleo |
|---|---:|---:|---:|
| Visível | 714.8 MiB | 717.0 MiB | 109.6% |
| Minimizada | 716.0 MiB | 716.4 MiB | 40.2% |

Não há baseline anterior controlado de RAM/CPU/GPU/FPS; portanto não há porcentagem comprovada de melhoria. A inicialização fria do sidecar onefile continua alta e deve ser tratada em trabalho posterior. As amostras não representam toda a diversidade de hardware ou cargas.

## Capturas e limites

`installed-app.png` mostra a cópia instalada final; `after.png` mostra a prévia Edge. A captura anterior às mudanças não foi feita e não foi reconstruída artificialmente. Não houve VM Windows limpa; instalação/desinstalação foram testadas por usuário neste Windows11. WebView2 já estava presente; o download do runtime em uma máquina sem ele não foi exercitado.

GroqCloud/Gemini permanecem no código, mas chamadas externas com credenciais reais não foram testadas. Memória editável, plugins, PDF/imagem e streaming seguem fora do contrato disponibilizado. O instalador não tem assinatura digital (NotSigned); Windows pode exibir editor desconhecido. Nenhum commit ou push foi realizado.

## Tokens e configurações

Codex Token Discipline aplicada e Codex Token Report carregada. Não há ferramenta operacional de relatório neste Windows (zsh/Ruby/sqlite3 ausentes); consumo e economia de tokens não foram medidos. RTK e Serena não estavam disponíveis. Foram reutilizados mapa, contratos, resultados e registro PROGRESS.md; nenhuma porcentagem de economia foi inventada. Configuração Codex manteve SHA-256 B04A7A795E3378EB8F6FE7F182E1C3B7023BF8F1501375848FF7F7B0B4B19901. Não foram alterados modelo ou nível de raciocínio por configuração.

## Instalação

Confira SHA256SUMS.txt, execute AUTOWORK_0.4.0_Setup.exe e siga o assistente. O pacote inclui Python e o modelo Piper. Configure variáveis de ambiente de GroqCloud/Gemini na conta Windows para os recursos desses provedores. Permita microfone nas configurações de privacidade do Windows. A cópia de teste foi desinstalada; o instalador permanece em releases/.
