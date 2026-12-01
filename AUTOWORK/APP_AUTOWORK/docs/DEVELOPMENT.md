# Desenvolvimento Tauri

Consulte `APP_AUTOWORK/tauri-app/README.md` para requisitos e execução. A fonte
da UI é `tauri-app/web/`; o backend Rust está em `tauri-app/src-tauri/`. Não
misture módulos Rust ou arquivos de interface com os módulos Python do núcleo.

## Alterar o protocolo

1. Atualize o contrato e a versão em `docs/COMMUNICATION.md`.
2. Mantenha os eventos limitados e versionados no adaptador Python.
3. Encaminhe dados ao frontend por eventos Tauri, sem abrir uma segunda ponte.
4. Nunca repita automaticamente comandos cujo resultado não foi confirmado.
5. Execute `python -m pytest APP_AUTOWORK/python/test_api.py` no ambiente do
   núcleo e valide a interface com `cargo tauri dev`.

## Dependências

Frontend: APIs nativas do WebView/Tauri; nenhum framework JavaScript.
Rust: Tauri 2, cliente HTTP `reqwest`, Tokio, Serde, UUID e plugin de instância
única. Python: dependências listadas em `APP_AUTOWORK/python/requirements.txt`,
FastAPI/Uvicorn e módulos do núcleo. O lockfile Cargo deve ser gerado com o
toolchain antes de distribuir o aplicativo.
