# Contrato de comunicação local

O contrato HTTP usa versão `1`. Rust é o único cliente da API no app Tauri; a
ponte de eventos da janela é o mecanismo IPC nativo do Tauri. A API aceita
apenas loopback e exige `Authorization: Bearer <token>` quando iniciada pelo
desktop. O token é um UUID temporário criado por Rust e não é exposto ao
JavaScript.

## Comando

`POST /api/command`

```json
{"texto":"que horas são"}
```

Cabeçalho obrigatório pelo Tauri: `Idempotency-Key: <UUID>`. O texto tem limite
de 4.000 caracteres. O núcleo reutiliza o `Orquestrador` oficial.

O registro SQLite em AppData guarda hash do comando, estado e resultado. Uma
solicitação concluída repetida retorna o resultado original. Se o processo for
interrompido com uma solicitação em andamento, ela vira `unknown`; repeti-la
retorna HTTP 409 e não executa de novo. Hash diferente sob a mesma chave também
retorna 409. O registro é limitado a 4.096 IDs e falha fechado ao atingir o
limite.

## Eventos e snapshot

`GET /api/events?after=<event_id>` devolve:

```json
{
  "version": 1,
  "cursor": 8,
  "dropped": 0,
  "events": [{
    "version": 1,
    "event_id": 8,
    "type": "assistant.state_changed",
    "timestamp": "2026-11-28T12:00:00+00:00",
    "request_id": "UUID ou null",
    "payload": {"state": "PROCESSANDO"}
  }],
  "snapshot": {"api": "online", "state": "IDLE", "audio_level": 0.0}
}
```

Tipos atualmente publicados: `assistant.state_changed`,
`assistant.transcription` e `assistant.response`. Amplitude RMS é transmitida no
snapshot corrente (`audio_level`), sem um evento por quadro. A ponte Rust faz
poll em ~25 Hz e emite `core://events` à interface. Reconexão usa backoff
exponencial limitado a 8 s; comandos nunca são reenviados automaticamente.

Em uma tentativa ambígua, o histórico mantém o ID original. A ação “Consultar
tentativa original” reutiliza esse ID e depende do registro durável; resultado
incerto não pode ser reaplicado.
