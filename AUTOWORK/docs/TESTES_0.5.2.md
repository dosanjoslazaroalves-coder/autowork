# Validação — AutoWork 0.5.2 preview.1

4 de dezembro de 2026. Instalador `AUTOWORK_v0.5.2_Setup.exe`, 255.532.311 bytes. SHA-256: `3EED8502823B8DEE71E6231F4BB77492DA62F5EBECE79367F7119C1C0522D106`.

## Correspondência entre código e pacote

Manifests JavaScript, Cargo e Tauri: 0.5.2. Build oficial PyInstaller/Tauri/NSIS concluído após as últimas mudanças de runtime. A preparação para publicar altera documentação e exclusões do Git, sem modificar esse runtime.

Comparação estrutural de bytecode: **80 módulos Python**, incluindo entrada API e agenda, correspondem aos fontes finais. A comparação ignora caminhos de depuração e normaliza conjuntos constantes, preservando instruções e constantes de execução.

Extração independente do NSIS com 7-Zip: **2.249 arquivos**, 472.669.807 bytes. **2.241 arquivos** do sidecar conferidos por SHA-256 com o diretório usado no build. Nenhum `.env`, banco local ou log encontrado. Valores das credenciais locais foram procurados no conteúdo sem divulgar seus valores; nenhuma correspondência.

O executável Tauri instalado difere do portátil em três bytes do marcador de pacote (`UNK` → `NSS`), inseridos pelo empacotador. Nenhuma diferença restante. SHA-256 instalado: `B7F89457FFAAEB93C02D2524782D8FBDFB114D5B683FC5520273AF757E2C92FE`.

Authenticode: **sem assinatura**. `pip check`: nenhuma dependência quebrada.

## Testes automatizados e simulados

`python -m pytest tests APP_AUTOWORK/python -q`: **535 testes e 74 subtestes passaram**, quatro avisos de depreciação, em **20,06 s**. Nenhuma falha. Inclui interpretação, perguntas versus execução, comandos compostos e ambíguos, captura 300 s/5 s de silêncio, cancelamentos, falhas de provedor, contratos, persistência e rotas da agenda.

Esses testes usam áudio sintético, falhas injetadas, energia simulada e arquivos temporários. Não comprovam reconhecimento perfeito de fala humana ou desligamento/reinicialização reais. Nenhuma ação destrutiva foi utilizada para aprovar a publicação.

Testes anteriores reais do núcleo empacotado 0.5.2 criaram e concluíram uma tarefa, prepararam e cancelaram um desligamento **sem executar a ação**, consultaram pelo núcleo e encerraram normalmente em cerca de 1,34 s sem órfãos.

Teste adicional do executável **extraído do instalador desta release**, com perfil temporário e sem credenciais: **14 verificações aprovadas, zero falhas**. Classificador real com execução bloqueada por política, autenticação local, idempotência, padrões de captura, erro de Gemini desabilitado e recuperação com consulta local. Não simula uma queda física de internet.

Estabilidade desse núcleo: **180,06 s**, 90 amostras, dois processos, 14–19 threads, CPU média **1,307% de um núcleo**. RSS médio no primeiro/último quarto: **125,11 / 125,13 MiB**. Consulta de horário: média **17,60 ms**, máximo/p95 **35,79 ms** (12 consultas). Inicialização: **1.483 ms**. Encerramento: código 0, **1.925 ms**, sem forçar e sem órfãos. TTS e microfone desabilitados nesse ensaio; os números não representam a árvore gráfica nem comprovam ausência de vazamento de longa duração.

## Evidências anteriores e desempenho

Na auditoria do núcleo, microfone real calibrado em 1.727 ms, captura cancelada após 1.548 ms e stream liberado. Google STT reconheceu áudio sintético curto em 971 ms e composição sintética de 300 s em 42.664 ms/13 segmentos. Gemini respondeu em 2.329 ms. São serviços reais com áudio sintético, não uma sessão humana de cinco minutos nem garantia para outros computadores.

Microbenchmark RMS com 30.000 blocos: 572,77 → 13,23 ms. Classificação de intenções: 9/11 → 11/11 em conjunto fechado; não estima precisão de fala arbitrária.

Na validação anterior **0.5.1**, núcleo empacotado: 180 s/90 amostras, CPU média 0,738% de um núcleo, RSS 90,8–146,7 MB. Árvore desktop: aproximadamente 183–189% de um núcleo em máquina com seis núcleos lógicos e cerca de 779–1.208 MB de RSS, dominados pelo WebView/gráficos. Não é comparação controlada antes/depois da interface 0.5.2 e não prova ausência de vazamento.

Transcrição incremental não implementada: falta experimento que demonstre ganho sem piorar cancelamento, fila ou custos. Limites de 300 s e 5 s preservados.

## Pendências

- Instalação completa NSIS, atalhos, atualização e desinstalação não validados nesta rodada. Extração e teste de conteúdo não equivalem a instalar.
- Nenhum segundo computador, conta nova ou Windows limpo utilizado.
- Aparência da tela 0.5.2 e todos os estados da HUD não aprovados visualmente; o controle de desktop havia sido interrompido pelo operador.
- Ensaios de várias horas, perda física de internet, diferentes microfones e GPUs pendentes.
- Groq sem credencial operacional e Ollama sem modelo instalado não aprovados como alternativas funcionais.

## Preservação

As branches `main` (histórico antigo) e `master` (desktop) não tinham ancestral comum. A integração preserva ambos e os fontes antigos na raiz, com o desktop em `AUTOWORK/`. Sem reescrita ou push forçado.

Relatórios brutos, capturas, caches, bancos, credenciais e backups de binários ficam fora do snapshot novo e são preservados no disco. Evidências antigas foram retiradas do índice, sem alterar o histórico remoto já existente. Instaladores anteriores preservados.
