# AUTOWORK Tauri 2 — 0.5.5

Frontend em `web/`, Rust em `src-tauri/`, núcleo compartilhado em `../python` e no projeto Python original. Nenhum framework de UI ou runtime Electron é necessário.

Execute `scripts/run-tauri.ps1 -Mode dev` para desenvolvimento ou `-Mode build` para empacotar. O build usa `../scripts/build-sidecar.ps1`, Piper Faber e dependências do ambiente `.venv` do núcleo.

Rust supervisiona o sidecar, valida handshake/protocolo, retransmite snapshots em Channels nativos e compartilha o núcleo com a janela rápida. Ctrl+K abre a paleta; Control+Space é registrado apenas quando disponível. O atalho global é configurável.

Consulte [Login e dados locais](../docs/login-e-dados-locais.md) para configurar a autenticação e a [release v0.5.5](https://github.com/dosanjoslazaroalves-coder/autowork/releases/tag/v0.5.5) para baixar o instalador.
