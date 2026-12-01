# Voz local Piper

A fachada `audio.tts` usa Piper 1.8.0 e o modelo `pt_BR-faber-medium`. A síntese é local, por CPU, e entrega PCM mono de 16 bits a 22.050 Hz. O Piper gera um bloco por sentença; cada bloco é enviado em partes de aproximadamente 60 ms ao dispositivo, sem criar WAV ou MP3. A sessão do modelo é carregada sob demanda e reutilizada. As chamadas à fachada são serializadas.

Ajustes em `audio/config_tts.py`: `LENGTH_SCALE=1.10`, `VOLUME=1.0`, e valores de ruído `None` para usar a configuração do modelo. Os argumentos legados `voice` e `speed` permanecem aceitos, mas não alteram o modelo nem a velocidade; assim as configurações anteriores do Kokoro não substituem Faber. A voz e os pesos permanecem sujeitos a avaliação auditiva.

Instalação: `.venv\Scripts\python.exe -m pip install -r requirements.txt`. Coloque `pt_BR-faber-medium.onnx` e `pt_BR-faber-medium.onnx.json` em `models/piper/`, obtidos do [repositório oficial de vozes](https://huggingface.co/rhasspy/piper-voices/tree/main/pt/pt_BR/faber/medium). O ONNX fica fora do Git; é necessário fornecê-lo antes de empacotar ou executar em outro computador. Para o modelo baixado nesta instalação, o SHA-256 é `75e913eb463db0b6ac7ddf68d3e4c9ac19ace36dc3b710a81039b448352b8ffc`, conferido com a página oficial.

`audio.tts.obter_ultima_metrica()` retorna tempos da última fala, duração PCM, RTF de síntese, RAM amostrada e CPU do processo; o valor de CPU relativo a um núcleo pode exceder 100%. Não é um pico contínuo de RAM e não garante tempo acústico exato. Não foi feito aquecimento adicional.

O [Piper é GPL-3.0](https://github.com/OHF-Voice/piper1-gpl/blob/main/COPYING); o repositório de vozes informa MIT e o [cartão específico](https://huggingface.co/rhasspy/piper-voices/blob/main/pt/pt_BR/faber/medium/MODEL_CARD) indica dataset CC0. Verifique as condições aplicáveis antes de distribuição. O módulo experimental Kokoro e suas dependências permanecem separados e não são carregados pela fachada principal.

A captura de voz e a fala são sequenciais no ciclo principal; cenários concorrentes envolvendo a API e feedback de espera ainda precisam de validação com microfone real. Empacotamento PyInstaller e qualidade perceptiva também precisam de verificação. Erros de modelo ou dispositivo são registrados e retornam `False`.
