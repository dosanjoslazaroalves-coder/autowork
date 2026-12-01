# AUTOWORK 0.5.0 — entrega e validação

## Instalador

- Arquivo: `APP_AUTOWORK/releases/v0.5.0/AUTOWORK_v0.5.0_Setup.exe` (186 MiB).
- SHA-256: `3300C389FF75396888DFCE3BCFFDD2C7350E0A348D4EA5E60EAB5B4B08BB2325`.
- Distribuição: [versão v0.5.0 no GitHub](https://github.com/dosanjoslazaroalves-coder/autowork/releases/tag/v0.5.0).
- Instalação por usuário; pacote Tauri/NSIS inclui sidecar e dependências. WebView2 pode ser baixado pelo instalador se estiver ausente. O binário não possui assinatura digital.

## Validação

- O instalador foi gerado com o Tauri/NSIS. SHA-256 conferido antes da publicação.
- A tentativa de iniciar o instalador 0.5.0 nesta sessão foi interrompida pelo Windows antes da tela de instalação, com “Realocação Inválida da DLL do Sistema”. Repetir de outro diretório deu o mesmo resultado; o instalador 0.4.0 usado como controle também falhou com a mesma mensagem, enquanto o Notepad x86 do sistema abriu. Portanto, a cópia instalada 0.5.0 **não foi validada** neste ambiente.
- 376 testes e 74 subtestes passaram na suíte executada antes da compilação final. Tauri nativo e API real passaram em teste de desenvolvimento: IPC, conversa persistente, TTS Piper/RMS, microfone ligar/desligar, janela rápida, núcleo compartilhado, reconexão e ausência de reexecução automática.
- UI, navegação por teclado, anexos, memória, favoritos, desconexão, renderização e escalas 100–200% foram validados com API e núcleo locais. Ver `ui-validation.json` e `native-validation.json`.
- Captura de microfone físico de um segundo passou. Google STT reconheceu áudio Piper sintetizado; esse resultado não mede fala humana. Ver `audio-validation.json`.

## Limites conhecidos

Fala humana representativa, Narrador do Windows, WER/intenção em corpus humano, GPU, provedores Gemini/Groq reais e instalação limpa não foram validados. O reconhecimento Google precisa de internet. Os benchmarks disponíveis são amostras únicas da versão 0.4 e não sustentam uma alegação percentual de ganho da versão 0.5.

## Instalar

Instruções para usuários finais estão no [README principal](../../../README.md#baixar-e-instalar). Verifique o arquivo com `APP_AUTOWORK/releases/v0.5.0/SHA256SUMS.txt`.
