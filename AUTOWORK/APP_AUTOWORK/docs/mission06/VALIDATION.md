# Validação da missão 06

## Evidências concluídas

- API antes das alterações: 16 testes passaram em 6,62 segundos.
- Suíte completa: 342 testes e 74 subtestes passaram em 45,92 segundos; quatro avisos de depreciação.
- Edge/Playwright: navegação, diagnóstico, estado desconectado, composição limitada, sete controles gráficos, renderização segura de Markdown, seleção/remoção de arquivo textual e rejeição de binário passaram. Nenhum erro JavaScript observado.
- API por HTTP real: inicialização 22,722 segundos, comando de horário 1,611 segundos, autenticação e idempotência verificadas. TTS desativado apenas neste ensaio.
- Executável Python a partir de pasta temporária, sem AUTOWORK_CORE_PATH: inicialização 57,679 segundos, comando 2,873 segundos, autenticação e idempotência verificadas. Esse ensaio usa o intérprete só para conduzir o teste; o servidor executado é o sidecar autônomo.
- Piper no ambiente existente: síntese e reprodução reais concluídas; 39 amostras RMS, máximo 0,3314. Áudio 2,252 segundos, síntese 4,616 segundos, pico RSS amostrado 194846720 bytes. As medições ocorreram durante compilação concorrente e não constituem comparação controlada de desempenho.
- SpeechRecognition/PyAudio detectaram dez dispositivos de entrada. Isso não valida a transcrição de uma fala ao vivo.
- Rust: cargo check passou em 4 minutos e 31 segundos.
- STT real: áudio da frase conhecida gerada pelo Piper foi enviado ao serviço existente de reconhecimento. Transcrição retornada: “que horas são agora”, sem erro. Esse ensaio não usa microfone ao vivo.

## Escopo do processamento de arquivos

O compositor aceita TXT, MD, JSON e CSV UTF-8 com até 2048 bytes. O texto e o nome do arquivo são incluídos no comando, com identificação explícita e limite combinado de 4000 caracteres. A ação só ocorre após o usuário enviar. Não há execução de arquivo, upload binário, OCR ou processamento de PDF/imagens.

## Disponibilidade das ferramentas

Codex Token Discipline aplicada. Serena ausente no registro completo de ferramentas; RTK ausente. A skill de relatório de tokens foi carregada, mas seu script requer ferramentas indisponíveis no ambiente Windows. Não foram inventadas contagens ou porcentagens de economia, nem expostos logs brutos de sessões.

## Lacunas que precisam permanecer explícitas

Não foi capturada uma imagem anterior às alterações. Não existem medições controladas anteriores de RAM, CPU, GPU ou FPS. Resultados posteriores não permitem atribuir porcentagem de ganho. A captura after.png é uma prévia real no Edge e indica desconexão por ausência da ponte Tauri nessa prévia.

Build NSIS, aplicativo instalado, reconexão do processo, persistência após reinício e desinstalação precisam de suas próprias evidências; a compilação, isoladamente, não os valida.

## Executável Tauri release

O caminho interface → IPC Tauri/Rust → API autenticada → núcleo → resposta → interface passou. O estado SPEAKING foi publicado pelo núcleo durante a resposta Piper; a captura mostra “Agora são 23:21 em Brasília, Brasil.” (valor observado na execução, não uma afirmação de horário atual). RTT exibido 5,1 ms; FPS exibido 59. A janela foi fechada normalmente e o processo Python publicado encerrou junto.

A primeira conclusão do NSIS falhou com erro de arquivo em uso após abrir o executável para teste durante o empacotamento. O aplicativo foi fechado e somente o empacotamento foi retomado. O CLI registrou aviso de variável __TAURI_BUNDLE_TYPE já ausente após a primeira aplicação do patch; não há plugin de atualização automática configurado. O teste do instalador continua sendo necessário.

## Validação instalada e correção posterior

O primeiro NSIS foi instalado por usuário em APP_AUTOWORK/.tmp/installed-runtime com código 0. A cópia instalada, iniciada a partir de pasta temporária, respondeu pelo chat; núcleo disponível, RTT4,8ms,60FPS, histórico com quatro mensagens. A interrupção controlada do processo Python foi recuperada automaticamente em22,703s; o PID mudou e os comandos reais de iniciar/parar voz passaram.

A captura padrão de microfone também foi testada separadamente:1s,44100Hz,88064bytes PCM,RMS bruto7,2869,sem arquivo nem upload. A coleta do sidecar confirmou o modelo ONNX e JSON e ausência de arquivos .env/auth.json/credentials.json.

A validação encontrou TTS preso em FALANDO, tanto no pacote quanto na API source. O dump de threads identificou importação de NumPy na thread assíncrona. A inicialização de numpy/sounddevice/piper foi movida para a thread principal antes do servidor. O teste HTTP source posterior exigiu TTS completo e RMS>0: passou com IDLE, RMSmáximo0,149289, startup4,462s, comando1,221s. O teste completo posterior passou:343testes+74subtestes em24,56s. A recusa de ativar microfone durante ocupação agora preserva a explicação com HTTP409.

A primeira instalação de teste foi fechada e desinstalada normalmente, código0, executável removido. As métricas benchmark-installed-idle.json e benchmark-installed-minimized.json são dessa versão anterior à pausa gráfica explícita e precisam ser diferenciadas dos resultados finais. Os builds corrigidos precisam de nova validação instalada antes de substituir a entrega.
