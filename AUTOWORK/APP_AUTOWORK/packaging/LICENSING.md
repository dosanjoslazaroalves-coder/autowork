# Componentes e distribuição

Este pacote é produzido para avaliação. Ao publicar uma release, o mantenedor inicia o workflow que valida e anexa o instalador.

- Fontes Space Grotesk, Inter e JetBrains Mono: SIL OFL 1.1. Cópias integrais das licenças acompanham os arquivos em web/fonts.
- Piper TTS 1.8.0: GPL-3.0-or-later; avisos do pacote instalado são coletados em LICENSES. O código do AUTOWORK não foi relicenciado automaticamente. A avaliação das obrigações de uma distribuição pública do conjunto permanece pendente.
- A voz obrigatória pt_BR-faber-medium é preservada. O hash SHA-256 local corresponde ao arquivo upstream atual (Faber-PROVENANCE.json). Seu MODEL_CARD atual informa corpus CC0 e base hifi_tts_92 (Cori Samuel, Hi-Fi TTS), CC BY 4.0. Essa versão consta na lista oficial de cadeias que permitem uso comercial; a atribuição Hi-Fi TTS acompanha o pacote. O cartão lessac foi preservado apenas como referência histórica, sem atribuir essa base ao modelo local verificado.
- ONNX Runtime, NumPy, SpeechRecognition, PyAudio, sounddevice, FastAPI, Uvicorn, bibliotecas de documentos e demais versões: inventário e textos disponíveis em LICENSES/DEPENDENCIES.json e subpastas.
- Tauri e plugins: versões fixadas por Cargo.lock. Fontes do aplicativo e manifesto de dependências acompanham SOURCE.zip na distribuição local.

Referências oficiais consultadas em 2026-12-01:

https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/LICENSING.md
https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/COMMERCIAL_USE.md
https://huggingface.co/rhasspy/piper-voices/blob/main/pt/pt_BR/faber/medium/MODEL_CARD
https://huggingface.co/rhasspy/piper-voices/blob/main/en/en_US/lessac/medium/MODEL_CARD

Limite da verificação: inventário e preservação de avisos foram automatizados; a redistribuição pública/comercial da cadeia de voz e do conjunto GPL não foi aprovada. Não há credenciais no pacote.

Atribuição da base de voz: Hi-Fi Multi-Speaker English TTS Dataset (Hi-Fi TTS), leitor 92, Cori Samuel. Dataset: https://www.openslr.org/109/ ; licença CC BY 4.0: https://creativecommons.org/licenses/by/4.0/ . A voz Faber é uma adaptação treinada a partir dessa base; a síntese usa Piper. Nenhum endosso é indicado.
