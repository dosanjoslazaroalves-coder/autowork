# AUTOWORK 0.5.7 — Neural Core Edition

Aplicação desktop em Tauri 2, Rust, HTML/CSS/JavaScript ES Modules, WebGL e Canvas. O núcleo Python preserva SpeechRecognition, Piper Faber, interpretação operacional GroqCloud e conversa Gemini conforme configuração existente.

## Executar e empacotar

Na raiz do núcleo, use o ambiente `.venv` e `requirements.txt`. A aplicação desktop fica integralmente em APP_AUTOWORK.

- Desenvolvimento: `powershell -NoProfile -ExecutionPolicy Bypass -File APP_AUTOWORK/tauri-app/scripts/run-tauri.ps1 -Mode dev`.
- Instalador: o mesmo script com `-Mode build` gera o sidecar em diretório e executa o CLI oficial Tauri/NSIS.
- Testes: `.venv/Scripts/python.exe -m pytest tests APP_AUTOWORK/python -q` e scripts de validação em `APP_AUTOWORK/scripts/`.
- Os artefatos locais ficam em `APP_AUTOWORK/releases/v0.5.7/` e são ignorados pelo Git. O instalador publicado fica na [release v0.5.7](https://github.com/dosanjoslazaroalves-coder/autowork/releases/tag/v0.5.7).

Não é necessário VS Code, Python global ou terminal para usar a cópia instalada. WebView2 é provisionado pelo instalador quando ausente. Provedores externos não são habilitados automaticamente.

## Dados e segurança

Rust gera um token de sessão, inicia um único núcleo e mantém o segredo fora do JavaScript. O servidor recusa autenticação ausente e acessos de páginas web. Contratos e ações IPC são limitados a uma lista explícita. As automações continuam no executor oficial.

Conversas, memórias, configurações, anexos e idempotência ficam no diretório de dados do aplicativo, fora dos fontes. `AUTOWORK_STATE_DIR` permite um perfil separado para diagnóstico. O histórico Tauri anterior é importado sem apagar sua origem. Resultados incertos nunca são repetidos automaticamente.

Anexos: texto/código UTF-8, PDF textual, XLSX com valores; imagens são armazenadas/miniaturizadas, sem prometer análise visual. Extração limitada, macros e executáveis recusados. Envio ao Gemini requer consentimento por solicitação. Memórias só entram no contexto externo quando autorizadas individualmente.

## Documentação e evidências

- `docs/MISSION_V050.md`: todos os requisitos e continuidade.
- [Login e dados locais](docs/login-e-dados-locais.md) explica a criação de contas e os perfis locais.
- [Testes da pré-versão 0.5.2](../docs/TESTES_0.5.2.md) registra os resultados da versão anterior.
- `docs/DESIGN_SYSTEM_V050.md`: referências e regras visuais.
- `packaging/LICENSING.md`: licenças e atribuição da voz verificada por SHA-256.

Os fontes históricos de Electron foram preservados, mas não são usados pelo manifesto ativo, pela aplicação Tauri nem pelo empacotamento.
