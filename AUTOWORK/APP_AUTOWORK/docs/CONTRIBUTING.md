# Contribuir com o AUTOWORK Desktop

- Preserve o núcleo operacional e os provedores atuais.
- Mantenha cada responsabilidade no módulo correspondente.
- Não adicione estado fictício para memória, plugins, módulos ou métricas.
- Valide identificadores, versões e limites no lado Rust/Python, além da UI.
- Para novas operações que possam automatizar o sistema, use o fluxo oficial do
  `Orquestrador`; não acrescente comandos genéricos.
- Adicione eventos com `version`, `event_id`, `type`, `timestamp`, `request_id`
  e payload pequeno. Áudio bruto e arquivos não trafegam no canal de eventos.
- Não faça commit ou push como parte de uma implementação local.
