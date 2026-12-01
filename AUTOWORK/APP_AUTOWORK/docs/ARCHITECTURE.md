# Arquitetura do AUTOWORK Desktop

## Situação

A interface anterior continua em Electron/TypeScript e permanece intacta durante
a migração. A nova aplicação está em `APP_AUTOWORK/tauri-app/` e usa Tauri 2,
Rust e módulos JavaScript sem framework. O núcleo Python segue na raiz do
repositório.

## Limites de responsabilidade

- `tauri-app/web/`: renderização, navegação, histórico visual local e animações.
- `tauri-app/src-tauri/src/bridge.rs`: sessão IPC, chamadas HTTP locais,
  supervisão do processo Python e retransmissão de eventos para a janela.
- `APP_AUTOWORK/python/`: adaptador FastAPI e deduplicação das solicitações.
- `core/servico_api.py`: eventos de estado/transcrição/resposta e chamada ao
  `Orquestrador` existente.
- `core/`, `audio/`, `providers/`, `conversa/`: lógica operacional existente.

```mermaid
sequenceDiagram
    participant UI as HTML / ES Modules
    participant T as Tauri IPC / Rust
    participant API as FastAPI loopback
    participant Core as Orquestrador Python
    UI->>T: invoke(send_command, texto, request_id)
    T->>API: POST /api/command + Bearer + Idempotency-Key
    API->>Core: processar_comando(texto, request_id)
    Core-->>API: resultado e eventos versionados
    API-->>T: JSON de resultado
    T-->>UI: Promise de invoke
    T->>API: GET /api/events?after=cursor
    API-->>T: eventos + snapshot
    T-->>UI: evento Tauri core://events
```

Rust não interpreta comandos nem executa shell arbitrário. A janela não chama a
API local diretamente e não recebe credenciais de provedores.
