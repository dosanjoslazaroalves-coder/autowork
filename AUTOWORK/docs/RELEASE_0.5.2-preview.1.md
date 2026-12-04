# AutoWork 0.5.2 — pré-versão para testes

Assistente Windows com texto e voz, respostas faladas Piper, histórico local e a nova tela **Rotinas e agenda**: tarefas, repetição diária/semanal, prévia, confirmação, cancelamento e apelidos. Captura de até 300 segundos, encerrando após 5 segundos de silêncio.

## Instalar e testar

1. Em **Assets**, baixe `AUTOWORK_v0.5.2_Setup.exe`; confira o hash em `SHA256SUMS.txt`.
2. Execute o instalador e abra **AUTOWORK** pelo menu Iniciar. Instalador experimental, sem assinatura digital.
3. Aguarde **Núcleo disponível** e envie **Que horas são?**.
4. Abra **Rotinas e agenda**, crie “Teste de agenda”, horário dez minutos no futuro, repetição “Diariamente” e ação “Que horas são?”. Salve, revise e confirme. Use **Cancelar** antes do horário para testar o cancelamento.

Requisitos: Windows 10/11 x64, WebView2 (baixado pelo instalador se ausente). Python e Node.js não são necessários. Microfone apenas para voz. Aproximadamente 244 MiB para baixar e 451 MiB extraídos, além de temporários e dados. Voz Piper incluída; aplicativos comandados precisam estar instalados.

## Limitações

- Mantenha o aplicativo aberto; não há serviço em segundo plano. Tarefas vencidas pedem novo horário e confirmação. Lembretes na lista, sem notificação do Windows.
- Transcrição exige internet; conversa Gemini exige chave própria e habilitação. Nenhuma chave ou dado pessoal acompanha o pacote. Texto local e agenda funcionam sem chave.
- Português tem limites; comece com consultas e rotinas inofensivas. Não comece com arquivos importantes, desligamento ou reinicialização. Sem transcrição incremental.
- WebView pode consumir bastante CPU/RAM. Experimente o perfil Econômico. Ensaios de longa duração pendentes.
- **Não testado em outro computador. Instalação NSIS completa e inspeção visual manual da tela 0.5.2 pendentes.**

## Verificação realizada

535 testes e 74 subtestes passaram, quatro avisos de depreciação, nenhuma falha. Arquivos fictícios e energia simulada nos testes automatizados. Bytecode de 80 módulos comparado aos fontes finais. NSIS extraído: 2.241 arquivos do sidecar conferidos por SHA-256 e executável Tauri correspondente, exceto pelo marcador esperado NSIS. `pip check` aprovado. Testes anteriores reais do núcleo empacotado criaram/concluíram tarefa e cancelaram plano de energia sem executar a ação nem deixar órfãos.

Fontes na tag desta release. Dependências e atribuições em `AUTOWORK/APP_AUTOWORK/packaging`. Piper é GPL-3.0-or-later; [fontes upstream](https://github.com/OHF-Voice/piper1-gpl/tree/v1.8.0). Não houve alteração automática da licença do proprietário. Versões anteriores preservadas.

O núcleo extraído do próprio instalador também passou **14 verificações reais** e estabilidade de **180 s**: início em 1,48 s, consulta local média 17,60 ms, RSS cerca de 125 MiB, encerramento normal sem órfãos. Perfil isolado, sem IA online, microfone ou TTS nesse ensaio. Não é medição da interface gráfica nem teste em outro PC.

[Guia de uso](https://github.com/dosanjoslazaroalves-coder/autowork#readme) · [Resultados detalhados](https://github.com/dosanjoslazaroalves-coder/autowork/blob/v0.5.2-preview.1/AUTOWORK/docs/TESTES_0.5.2.md) · [Enviar feedback](https://github.com/dosanjoslazaroalves-coder/autowork/issues/new). Informe Windows, versão e passos. Não envie chaves, senhas, `.env`, bancos ou histórico pessoal.
