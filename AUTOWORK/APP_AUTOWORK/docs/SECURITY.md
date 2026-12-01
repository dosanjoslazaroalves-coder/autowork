# Segurança do desktop

- A API vincula apenas `127.0.0.1`; o middleware recusa clientes não loopback.
- Cada processo desktop cria token UUID e autentica todas as rotas FastAPI.
- A UI só possui comandos Tauri específicos: status, comando e controle de voz.
- Não há ponte de execução de shell ou carregamento de plugins de terceiros.
- CSP é local e restritiva; não há conexão direta da UI com rede externa.
- Mensagens são atribuídas via `textContent`, sem renderizador HTML/Markdown.
- Histórico visual fica no perfil local do WebView; credenciais não são
  persistidas na interface.
- A chave de idempotência e o resultado ficam no SQLite sob o diretório AppData
  fornecido pelo Tauri. Registros interrompidos são marcados incertos na
  inicialização e não são reaplicados.
- Arquivos ainda não são enviados nem executados. O núcleo não publica um
  contrato de anexos.

O instalador e o binário Rust não foram compilados nesta sessão. Revisão de CSP,
permissões do WebView e do processo filho em execução ainda precisa ser feita
após compilar a aplicação.
