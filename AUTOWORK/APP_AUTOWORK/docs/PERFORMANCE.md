# Desempenho e telemetria

O perfil equilibrado inicia em até 60 FPS; econômico limita o loop gráfico a
30 FPS. A esfera usa WebGL e tem uma superfície Canvas 2D de contingência. A
rede neural usa um canvas único, partículas limitadas e pausa desenho quando a
janela não está visível. O loop HTTP local usa poll de 40 ms para sincronizar
estado e amplitude sem eventos por quadro de renderização.

O painel mede FPS do loop gráfico e RTT real da chamada `/api/events`. Eventos
descartados, PID e estado vêm do snapshot do serviço. CPU, RAM, GPU, latência de
provedores, memória minimizada, tempo de inicialização e comparação com Electron
não foram medidos. As metas da missão permanecem metas, sem alegação de que
foram atingidas.

Para benchmark reproduzível após instalar o toolchain, medir pelo menos 60 s
em repouso e 60 s durante comandos, registrando processos WebView2 e Python,
P50/P95 do RTT, FPS por perfil e memória do conjunto de processos.
