## MID to Keymap

App para converter notas MIDI (.mid) em teclas para jogos como NTE, Heartopia, Genshin e similares.

## Como usar

- Baixe o repositório e abra a raiz no terminal.
- Execute: `python mtk.py` (pode ser necessário executar como administrador).
- Na interface, clique em "Selecionar .mid" e escolha um arquivo `.mid` válido.
- Se o app não conseguir enviar entradas ao jogo, use o botão `Reabrir como admin`.
- Carregue ou edite o mapa de nota → tecla e, para salvar um preset, preencha `Nome` e clique em `Salvar preset`.
- O app carrega e salva automaticamente as configurações em `config.json`.
- Durante o playback, o app muda para a janela do jogo após o delay inicial.

Atalhos globais:

- `F8`: iniciar
- `F9`: pausar/retomar
- `F10`: parar
- `F11`: reiniciar
- `F12`: parada de emergência

## Como funciona

- O app abre um arquivo `.mid` e interpreta as notas.
- Usa um mapa editável de nota → tecla/combo para determinar quais teclas enviar.
- Simula os taps usando `SendInput` no Windows.
- Suporta presets (ex.: `NTE`, `Heartopia`) e permite salvar mapas personalizados.
- Configurações disponíveis: velocidade, transpose, delay, tap, lead de modificador, scancode e realocação de oitava.
- A opção `Realocar oitavas fora do mapa` tenta tocar notas acima ou abaixo usando a mesma nota em uma oitava mapeada mais próxima.
- Se o jogo estiver rodando como administrador, o envio de inputs pode falhar — use `Reabrir como admin`.

## Dá ban?

Isso não injeta nenhuma DLL nem acessa valores na memória do jogo, mas cada jogo tem sua própria política e tolerância; use por sua conta e risco.
Se não estiver confortável, evite usar em contas principais.




