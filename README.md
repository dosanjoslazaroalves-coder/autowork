# AutoWork 0.5.7 para Windows

Assistente desktop com comandos por texto e voz, respostas faladas, conversa com IA opcional, histórico local e **Rotinas e agenda**. Abre aplicativos e sites, prepara ações com arquivos e executa rotinas após confirmação. Versão experimental para avaliação.

**[Baixar o AutoWork 0.5.7](https://github.com/dosanjoslazaroalves-coder/autowork/releases/tag/v0.5.7)** · [Problemas e sugestões](https://github.com/dosanjoslazaroalves-coder/autowork/issues)

## Baixar, instalar e abrir

1. Na página da release, baixe **AUTOWORK_v0.5.7_Setup.exe** em **Assets**.
2. Execute o instalador e siga as etapas. A instalação é para o usuário atual. O arquivo não tem assinatura digital; confira a origem e o hash publicado em `SHA256SUMS.txt`.
3. Abra **AUTOWORK** pelo menu Iniciar. Se for seu primeiro acesso, escolha **Criar conta**. Informe nome, gênero, e-mail e senha e confirme o código recebido. O campo opcional **Como gostaria de ser chamado?** define o nome usado nas saudações. Se ficar vazio, o AutoWork usa **adm**. Depois, entre com e-mail e senha. Se sua conta já existia e usava código para entrar, escolha **Definir ou recuperar senha** para definir a primeira senha e acessar o mesmo perfil. Use **Manter minha conta conectada neste PC** para retomar sua sessão ao reabrir o aplicativo.
4. Digite **Que horas são?** e envie. Para voz, permita o microfone nas configurações de privacidade do Windows e use o controle de escuta. O cancelamento é cooperativo.

O login exige internet. Agenda, histórico e preferências ficam em um perfil local por conta. A primeira conta pode importar dados de uma instalação anterior quando o aplicativo oferecer essa opção. [Login e dados locais](AUTOWORK/APP_AUTOWORK/docs/login-e-dados-locais.md)

## Requisitos

- Windows 10 ou 11 **x64**. Windows ARM e 32 bits não foram validados.
- Microsoft Edge WebView2 Runtime. Se ausente, o instalador tenta baixá-lo; essa etapa exige internet.
- Não precisa instalar Python, Rust, Node.js ou VS Code para usar a instalação. Os aplicativos comandados precisam existir no computador.
- Microfone para entrada de voz e saída de áudio para respostas faladas. A voz Piper é incluída e sintetizada localmente.
- Internet para login, transcrição Google e provedores de IA. Depois de entrar, os comandos locais por texto e a agenda funcionam durante a sessão sem uma chave de IA.
- Instalador de aproximadamente 244 MiB, conteúdo extraído de aproximadamente 451 MiB, além de temporários e dados. O WebView pode consumir bastante CPU/RAM; ainda não foi determinado um mínimo confiável de RAM. Experimente o perfil gráfico **Econômico** nas Configurações.

Não acompanha nenhuma chave. Conversa Gemini exige chave própria e habilitação; cada pessoa é responsável por sua conta e custos. Sem chave, ainda é possível testar **Que horas são?** e a agenda.

## Rotinas e agenda: exemplo seguro

1. Abra **Rotinas e agenda** no menu lateral.
2. No formulário, informe **Nome: Teste de agenda**. Em **Data e hora local**, escolha dez minutos no futuro. Em **Repetir**, selecione **Diariamente**.
3. Em **Ações: um comando por linha**, escreva **Que horas são?**. Clique em **Salvar plano para revisão**.
4. Confira o horário e as ações na lista e clique em **Confirmar este plano**. Salvar sozinho não ativa a execução.
5. Antes do horário, clique em **Cancelar** no item. Use **Atualizar lista** se necessário e confira o estado **cancelado**.

O campo **Pedido em português** também prepara planos, por exemplo: “Abra o Chrome e o VS Code daqui a um minuto”. Use programas instalados. Para começar, prefira a consulta de horário acima.

## Limitações conhecidas

- **Mantenha o aplicativo aberto.** Não há serviço em segundo plano. Não executa tarefas com o aplicativo fechado ou o computador suspenso/desligado. Horários vencidos pedem nova data e confirmação.
- Lembretes aparecem na lista; ainda não há notificação do Windows nem alerta sonoro dedicado. Agendamentos não oferecem precisão de tempo real.
- Português reconhecido por padrões definidos; ambiguidades podem pedir esclarecimento. Combinações de vários apelidos novos na mesma frase ainda são limitadas.
- Arquivos usam prévia e confirmação, sem sobrescrever destinos existentes. Desfazer movimentações exige confirmação e conferência dos arquivos. Não comece com arquivos importantes nem desligamento/reinicialização.
- Captura de até **300 segundos**, encerramento após **5 segundos de silêncio**. Transcrição por segmentos após a captura; não há transcrição incremental ao vivo. Falhas de rede e reconhecimento podem afetar resultados.
- A tela nova passou por verificações de integração, mas sua aparência e todos os estados da HUD 0.5.2 ainda não receberam aprovação visual manual. Ensaios de várias horas e em outras máquinas estão pendentes.
- Não há atualizador automático. Faça backup dos dados antes de trocar de versão. Instaladores antigos permanecem nas releases.

## Dados e configuração de IA

Na instalação padrão, os dados ficam normalmente em `%APPDATA%\com.autowork.desktop`: `agenda.sqlite3` contém a agenda e `desktop.sqlite3` os dados desktop. `AUTOWORK_STATE_DIR` define outro perfil; o lançador de desenvolvimento pode usar um perfil diferente.

Para habilitar Gemini, copie o modelo vazio [`.env.example`](https://github.com/dosanjoslazaroalves-coder/autowork/blob/v0.5.2-preview.1/AUTOWORK/.env.example) para `.env` no diretório de dados da instalação. Preencha sua própria `GEMINI_API_KEY` e ajuste `AUTOWORK_GEMINI_ELEGIVEL=true` após verificar sua conta. Reinicie o app. `AUTOWORK_CONFIG_FILE` aceita outro arquivo por caminho absoluto; o ambiente do processo tem prioridade. Groq e Ollama são opcionais e exigem configuração própria. Nenhum modelo Ollama acompanha o pacote.

Áudio para transcrição é enviado a serviço externo. Anexos e memórias têm controles de consentimento para envio ao chatbot. Não envie `.env`, bancos ou conversas ao GitHub.

## Enviar feedback

Abra uma [issue](https://github.com/dosanjoslazaroalves-coder/autowork/issues/new). Informe as versões do AutoWork e do Windows, os passos e o resultado esperado e observado. Oculte dados pessoais de capturas. Não inclua senhas, códigos de login, chaves, tokens, `.env` ou bancos.

## Código e build oficial

O aplicativo atual está em `AUTOWORK/`. Os arquivos Python na raiz do repositório são históricos, preservados ao integrar `main` e `master`; não são a entrada do desktop atual.

Desenvolvimento: Windows x64, Python 3.12, ambiente `.venv`, Rust/MSVC, Windows SDK e Tauri CLI 2. Na pasta `AUTOWORK`:

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt pyinstaller pytest
.venv\Scripts\python.exe -m pytest tests APP_AUTOWORK/python -q
powershell -NoProfile -ExecutionPolicy Bypass -File APP_AUTOWORK/tauri-app/scripts/run-tauri.ps1 -Mode build
powershell -NoProfile -ExecutionPolicy Bypass -File APP_AUTOWORK/scripts/collect-release.ps1
```

O processo oficial gera sidecar PyInstaller, Tauri/Rust e instalador NSIS. Obtenha separadamente o modelo Piper Faber em `AUTOWORK/models/piper`, conferindo a procedência e o hash em `AUTOWORK/APP_AUTOWORK/packaging/LICENSES/Faber-PROVENANCE.json`. O lançador de uma cópia de desenvolvimento não substitui o instalador.

### GitHub Actions

O workflow `AutoWork Windows` roda a suíte do desktop em Windows x64, incluindo as regressões da agenda e da conversão de horários. Também testa a edição de rotina no Edge com a API Python e empacota o instalador oficial. O teste da interface no runner usa o modo Canvas para validar a renderização sem WebGL. O artefato `autowork-windows-x64` contém o executável, `SHA256SUMS.txt` e `BUILD_INFO.json`, que registra o commit e as versões efetivas das dependências e ferramentas. A execução manual pelo Actions gera o mesmo artefato.

Ao publicar uma release usando uma tag que corresponde à versão nos manifests, como `v0.5.7` ou `v0.5.7-preview.1` para a versão 0.5.7, o workflow testa e compila o commit marcado e anexa os arquivos em **Assets**. O instalador é gerado sem assinatura digital. O workflow preserva arquivos de release cujo conteúdo já corresponde ao build e interrompe a publicação se encontrar um arquivo de mesmo nome com conteúdo diferente.

A pasta `tests/` na raiz cobre o código histórico. A conversão de fuso desse código tem uma falha conhecida e a suíte do desktop atual é executada a partir de `AUTOWORK/`.

[Licenças e atribuições](https://github.com/dosanjoslazaroalves-coder/autowork/blob/v0.5.2-preview.1/AUTOWORK/APP_AUTOWORK/packaging/LICENSING.md) acompanham o pacote. Piper é GPL-3.0-or-later. Esta publicação não altera automaticamente a licença dos fontes do proprietário nem representa uma revisão jurídica da distribuição.
