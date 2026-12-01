# AUTOWORK — Neural Core Edition

## Referências consultadas

- [ChatGPT Desktop](https://chatgpt.com/download/): ponto de entrada direto para conversa, contexto, arquivos e voz; a página de download foi usada como visão geral, sem afirmar auditoria do aplicativo proprietário.
- [Raycast](https://www.raycast.com/): busca central, fluxo pelo teclado e favoritos; a aplicação mantém identidade e composição próprias.
- [PowerToys Command Palette](https://learn.microsoft.com/pt-br/windows/powertoys/command-palette/overview): um ponto de acesso para funcionalidades extensíveis, recentes e comandos.
- [Windows app design](https://learn.microsoft.com/en-us/windows/apps/design/): hierarquia, legibilidade e controles coerentes com desktop.
- [WCAG 2.2](https://www.w3.org/TR/WCAG22/): contraste, foco, navegação, identificação, redimensionamento e redução de movimento aplicáveis. Não se declara certificação AA integral; Narrador e testes humanos permanecem pendentes.
- [Tauri Channels](https://v2.tauri.app/develop/calling-frontend/): canal ordenado para snapshots de áudio e eventos, evitando difusão redundante de dados entre janelas. [Comandos Rust](https://v2.tauri.app/develop/calling-rust/) preservam validação e segredos no processo nativo.

## Cores e hierarquia

Preto #000000; superfícies #0A0A0A; campos #141414; bordas decorativas #404040; prata #A6A6A6; luz #D9D9D9; branco #FFFFFF. Sem azul ou neon colorido. Bordas de campos essenciais usam #767676 para contraste; foco branco de 2 px, com distância visível.

Contrastes calculados por luminância sRGB: {"#A6A6A6 / #141414": 7.57, "#D9D9D9 / #0A0A0A": 14.03, "#FFFFFF / #000000": 21.0, "#767676 / #141414": 4.06}. Textos funcionais secundários começam em 14 px; mensagens em 18 px; compositor em 16,8 px; navegação e botões em 16 px; páginas em 30 px; título de presença em 32 px. Pequenos códigos/coordenadas da arte são decorativos e não transmitem estado necessário.

## Tipografia local e estrutura

Space Grotesk para títulos, Inter para leitura, JetBrains Mono para dados e código. Arquivos TTF variáveis e licenças OFL em web/fonts. Escalas 100%, 125%, 150%, 175% e 200% ajustam a raiz; o layout prioriza leitura e recolhe a área artística nas escalas maiores. A barra lateral tem rótulos acessíveis mesmo recolhida.

CSS separado em tokens, layout, conversa, páginas e acessibilidade. JavaScript separado em transporte, DOM seguro, conversa, páginas, configurações, anexos, gráficos e shader. HTML semântico, mensagens com role log, estados textuais, foco e diálogos nativos. Botões têm alvo mínimo de 44 px na escala base.

## Arte e áudio

O núcleo WebGL usa câmara branca de energia, placas metálicas segmentadas, bordas iluminadas, camadas em rotações distintas, marcas radiais e órbitas. O Canvas de contingência mantém segmentos. Partículas são arte procedural, sem representar o funcionamento interno dos modelos.

Somente RMS do microfone/Piper determina a amplitude reativa; não há áudio aleatório nem afirmação de FFT. A ponte consulta snapshots a aproximadamente 25 Hz; o desenho interpola para até 60 FPS. Piper usa blocos PCM de 40 ms. Perfis econômico (até 30 FPS), equilibrado, imersivo e acessível. Movimento reduzido congela rotação e desliga partículas; minimizar suspende o desenho. A rede usa células espaciais e o perfil equilibrado reduz partículas após quedas persistentes de FPS.

## Interação

Ctrl+K abre a paleta configurável. O atalho global Control+Space só aparece registrado quando o sistema o aceita. A janela rápida usa o mesmo núcleo e conversa. Nenhuma superfície executa shell ou aciona plugins externos; favoritos e sugestões enviam solicitações ao executor oficial. Escape cancela a autorização de anexos sem enviar a mensagem.

## Limites

Imagens: miniaturas/armazenamento, sem análise visual. PDF sem texto: sem OCR. Planilhas: valores em cache, sem recálculo nem macros. Chat progressivo não é anunciado porque o Gemini existente retorna respostas completas. Não há alegação de suporte full-duplex, compatibilidade Linux/macOS validada ou economia de tempo sem referência manual.
