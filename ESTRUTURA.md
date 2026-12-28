# Estrutura do codigo (onde fica cada coisa)

## Servidor (`servidor/`)
`app.py` so tem a configuracao (`create_app`) e a ordem das partes (`PARTES`). As rotas ficam em `pc/`:

| Arquivo | O que tem |
|---|---|
| `pc/comum.py` | imports, constantes (temas, emuladores...), SQL do banco, codigo injetado nas paginas do jogo, fuso e horario da procura diaria |
| `pc/banco.py` | conexao com o SQLite e configuracoes guardadas |
| `pc/pico8.py` | versoes do PICO-8 instaladas (pasta por versao), qual e a padrao (a mais nova), e o comando de cada uma (versao de ARM roda pelo tradutor qemu-arm) |
| `pc/contas.py` | entrar, sair, primeiro acesso, preferencias, usuario atual e permissoes (`need_user`, `need_admin`...) |
| `pc/admin.py` | Admin: usuarios, cadastro aberto, status do PICO-8 (com a versao), limpar cache |
| `pc/biblioteca.py` | ler cartuchos (titulo, autor, tags, tamanho em tokens), lista de jogos, enviar cartuchos, vigia da pasta |
| `pc/pequenos.py` | cartuchos pequenos demais para ser jogo: minimo em tokens, esconder, descartar/devolver/apagar (Admin) |
| `pc/loja.py` | Loja da Lexaloffle, cartuchos extras e procura de atualizacoes (todo dia as 3h) |
| `pc/jogos.py` | da conta: musicas, compatibilidade, colecoes, favoritos/status/notas, tempo de jogo |
| `pc/jogar.py` | exportar com o PICO-8, paginas do jogo (nativo e emuladores), save states |
| `pc/saves.py` | saves por usuario e jogo (copias de seguranca e conflito) |
| `pc/inicio.py` | pagina do app, arquivos da tela, healthz e o que liga ao subir (varredura, vigia, procura das 3h) |

Exportacao: `data/exports/<versao>/<jogo>` (normal) e `data/exports/<versao>-w/<jogo>` (WebAssembly, `-export "-w game.html"`, so a TV
pede com `?w=1`; `sem-wasm` = nao deu). `FRAME_WASM` em comum.py aponta o pedido do .wasm; player.js volta para a normal se falhar.

Cada parte tem `registrar(ctx)`. No comeco, `x = ctx.x` = o que ela usa das partes registradas antes; `ctx.x(...)` no meio do
codigo = algo de uma parte registrada depois; no fim, `ctx.x = x` = o que as outras partes usam. Arquivo novo em `pc/`: entra
sozinho no Docker (`COPY pc ./pc`) e no instalador (`servidor/pc/*`).

## Testes (`servidor/tests/`)
- `lab_som.py` (a mao): conta as falhas do som com a pagina travando, como numa TV box fraca (sem fila x com fila).
- `lab_fake08.py` (a mao): cartucho de verdade no FAKE-08, na tela da TV, com o processador freado N vezes: velocidade do jogo e quanto
  tempo ficou sem som. `nucleos/medir_nucleo.py`: custo de cada quadro do emulador.
- `test_app.py` (pytest, ~15 s): a API inteira. `mutar_app.py`: estraga um ponto por vez do servidor; os testes tem de pegar.
- Ponta a ponta (Chromium), em partes que rodam ao mesmo tempo, cada uma com o seu servidor:
  `python tests/e2e.py [pasta] [--so offline,loja] [-j 2]` (todas: ~4 min; antes ~10) ou `python tests/e2e_<parte>.py` (uma so).
  Partes: `principal` (primeiro acesso, biblioteca, jogo, saves entre aparelhos, usuarios, colecoes, temas), `controles`
  (celular em pe/deitado), `contas_tv` (curador, Modo TV, toque como mouse, iPhone), `loja`, `nucleos` (FAKE-08, Retro8),
  `offline`, `grande` (biblioteca com centenas de jogos: Mostrar mais, Filtros, Me surpreenda, favoritar, filtro de imagem com jogo lento; Admin > Cartuchos pequenos), `musica` (todas as musicas do cartucho, sorteio, repetir, pilula),
  `motor` (emuladores em linha separada, som inteiro com o jogo lento, pausa, plano B, save state pesado), `nativo` (emulador nativo da TV, com o app de mentira de `app_falso.js`). O que todas usam (subir
  servidor, login, criar admin/usuario pela API) fica em `e2e_base.py`. Os cartuchos de teste sao minusculos: os testes rodam
  com `PICO_MIN_TOKENS=0` (tests/conftest.py, e2e_base, retrato) e so os testes do minimo ligam o minimo.

## Tela: JavaScript (`servidor/static/app/`)
Carregados nesta ordem pelo `index.html` (a ordem importa):

| Arquivo | O que tem |
|---|---|
| `nucleo.js` | atalhos (`$`, `api`, `toast`, `esc`), estado da conta (`S`), temas e preferencias |
| `cenas.js` | fundo animado: estrelas (PicoCluster) e cenas Candy, Sun e Aurora |
| `casca.js` | rotas, entrada/primeiro acesso, barra de navegacao, selo da aba Busca, lista de jogos, dados comuns (emuladores, selos, cartao) |
| `biblioteca.js` | lobby, biblioteca (Jogos e Favoritos: busca, Filtros, Me surpreenda, 100 por vez com "Mostrar mais") e a aba Loja |
| `filtros.js` | menu Filtros em paginas, como o menu Home (folha de baixo / balao do botao / painel do lado) |
| `loja.js` | Loja da Lexaloffle e atualizacoes |
| `jogo.js` | pagina do jogo (folha arrastavel), botao Offline, abrir o jogo |
| `admin.js` | Admin, enviar cartuchos e Cartuchos pequenos |
| `ajustes.js` | Ajustes e controles fisicos (assistente de botoes, jogadores) |
| `cliques.js` | um so ouvinte de cliques para os botoes de todas as telas |
| `menu-home.js` | HTML do jogador, botoes na tela (O e X) e o menu Home |
| `modo-tv.js` | navegar so com o controle (zonas, fileiras, coluna, volta das abas) |
| `tv.js` | layout da TV: abas que saem de cena ao descer, foco inicial na aba, voltar da ficha para o mesmo jogo |
| `inicio.js` | fileiras com setas, `boot()` e liga tudo (por ultimo) |

Regras de cada arquivo (todos sao `(function (PC) { ... })(window.PC)`):
- No topo, `var x = PC.x, ...`: o que ele usa dos arquivos carregados **antes**.
- `PC.nome(...)` no meio do codigo: algo de um arquivo carregado **depois** (so existe na hora da chamada).
- No fim, `PC.nome = nome`: o que os outros arquivos usam dele.
- Fora desta pasta: `player.js` (jogo, botoes, saves), `offline.js` (modo offline), `filters.js` (filtros de imagem),
  `music.js` (musica dos cartuchos), `somfila.js` (dentro da pagina do jogo, so na TV: som em fila, com folga que se ajusta), `corehost.js` (emuladores FAKE-08/Retro8; duas partes no
  mesmo arquivo: MOTOR, que roda num Web Worker, e TELA, que fica na pagina: imagem, som, controle; conversam por mensagens), `sw.js` (service worker).

## Tela: estilo (`servidor/static/css/`)
Ordem no `index.html`: `base`, `biblioteca`, `jogo`, `ajustes`, `jogador`, `menu-home`, `loja`, `temas`, `tv`, `antigo`, `movimento`.
- **Navegador interno antigo** (tablet Huawei, talvez a Mi Box): `antigo.css` repete em rgba as cores feitas com `color-mix()`; medida em `svh` leva a mesma em
  `vh` antes; nada de `:has()` nem `linear()`. O teste `test_css_navegador_antigo` cobra. Para ver: Chromium 99 (chromium-browser-snapshots, 961656).
- `temas.css` vem quase no fim: cada tema (principalmente o 1996) sobrepoe as outras partes.
- `tv.css` vem depois de `temas.css`: o layout da TV (classe `html.tv`) sobrepoe o layout de todos os temas; o 1996 tem o
  seu bloco no fim do arquivo. Tudo em rem (a raiz cresce com a largura da tela). Quem liga: `PC.tvOn()` no nucleo.js
  (sozinho no app da TV ou em Ajustes > Tela > Layout da TV, salvo por aparelho em `P.dev.tvui`).
- **App leve na TV** (1.14.1; medir com `tests/lab_grande.py`, provar com `tests/e2e_tv_leve.py`):
  - `casca.js`: o Lobby da TV usa `lobbyDados()` (`/api/lobby?tv=1`: so o que mostra, mais `meus` e `marca`); `S.parcial` = a pagina so tem os
    jogos do Lobby. A biblioteca inteira (`loadGames()`, na TV `/api/games?leve=1`, montada por `montaLeve`) so vem ao abrir Jogos, e de novo
    so se a `marca` do servidor mudar (`S.velha`). Campo novo no jogo: mudar `game_json`, a lista `jogos` do `?leve=1` e `montaLeve` juntos.
  - `cenas.js`, `fundo`: fundo animado em 1x e 30 por segundo, parado com a ficha aberta; no Automatico para sozinho se a TV nao acompanhar.
  - `tv.css`, "vidro leve": nenhum `backdrop-filter` na TV. Nada pode ficar se mexendo sozinho na TV (cada quadro repinta a tela).
  - `music.js` tambem roda como Web Worker: fabrica a musica do menu fora da linha da tela (vale para todos os aparelhos).
- `movimento.css` e o ultimo: "Reduzir movimento" tem de valer sobre as animacoes de todas as partes.
- Ponto conhecido: existem duas regras `.spin` (Loja e carregando o jogo). Como a da Loja vem depois, ela vale nas duas
  (era assim no app.css antigo). Se for mudar, mude de proposito e confira.
- Arquivo novo de JS ou CSS: incluir no `index.html` **e** na lista `CASCA` do `sw.js` (senao nao abre sem internet).

## Provar que a tela nao mudou (para mexer por dentro)
```
python tests/retrato.py antes.json        # com o codigo de antes
python tests/retrato.py depois.json       # com o codigo novo
python tests/compara_retrato.py antes.json depois.json
python tests/ordem_css.py antigo.css css/base.css css/...   # se reordenar CSS: pares de regras que trocaram de ordem
```
O retrato guarda 129 telas (7 temas, celular em pe/deitado e PC, menu Home, turbo...) com o estilo calculado de cada elemento.

## App Android (`android/`)
Casca simples (WebView) que abre o servidor em tela cheia, no celular e na TV (Android 7+, aparece na tela inicial do
Android TV). Sem Gradle e sem bibliotecas: `CHAVE=... SENHA=... ./build.sh <versionCode> <versionName>` baixa as
ferramentas de dl.google.com e gera `build/PicoCluster.apk`. A chave de assinatura NAO fica no repositorio (copia no
Projeto: pico8/apk-chave-assinatura.txt). O APK pronto vai em `servidor/static/PicoCluster.apk` e o servidor entrega em
`/app.apk` (para o Downloader da TV). A pagina conversa com o app por `window.PicoApp` (endereco, trocar, insets, tv) e
o app chama `window.__pcBack()` (Voltar), `window.__pcInsets()` (furo da camera) e, desde o app 1.3, `window.__pcNKey(codigo, apertou, nome)`
a cada tecla do controle de jogo (player.js junta com a Gamepad API; mapas aceitam `{k: 'n108'}`). Ajustes > Controles fisicos > Testar
mostra ao vivo o que chega. Versao mais nova do APK: `APP_ULTIMA` em ajustes.js. Controle remoto: setas/OK em
`modo-tv.js` (so dentro do app).

## App da TV, sem navegador (`android-tv/`, PicoCluster TV 1.0)
App separado (`br.picocluster.tv`), com as telas do app do RomM: tudo desenhado pelo proprio app, sem pagina. Instala por `/tv.apk`
(`servidor/static/PicoClusterTV.apk`) e fica ao lado do app antigo. Usa o MESMO motor do app 2.x (`Motor.java`, `Teclas.java`, `Oficial.java`
vem de `android/src`; `libmotor.so`, `libfake08.so`, `liboficial.so`/`libp8*.so` tambem) e a mesma chave de assinatura.

| Onde (`android-tv/src/br/picocluster/app/`) | O que |
|---|---|
| `MainActivity.java` | biblioteca: monta lobby, grade, busca, ficha, painel Mais, ajustes; baixa o cartucho e abre o jogo; sincroniza |
| `Palco.java`, `Telas.java`, `Mola.java` | desenho das telas (unidade u = altura/540), animacao com molas |
| `Painel.java`, `PainelView.java` | painel do lado direito (menus) |
| `TelaJogo.java` | o jogo, no processo `:jogo` (fechar o jogo libera a memoria toda); menu, savestates, filtro, velocidade |
| `Progresso.java`, `Correio.java` | save e savestates por conta e jogo em `files/progresso/`; o que nao subiu fica na fila e sobe depois; conflito pergunta |
| `Api.java`, `Rede.java`, `Conta.java`, `Imagens.java`, `Entrar.java` | servidor (guarda a ultima resposta para abrir sem rede), entrada, capas |
| `Filtros.java` + `assets/filtros.json` | os filtros do site; refazer com `node ferramentas/filtros.js` se `filters.js` mudar |
| `Botoes.java` | ensinar botoes por controle |
| `servidor/pc/tv.py` | paginas prontas para a TV: `/api/tv/jogos` (60 por vez, letras), `/api/tv/colecoes`, `/tv.apk` |

Compilar: `CHAVE=... SENHA=... LIBS=/pasta SERVIDOR=http://100.80.17.50:8097 android-tv/build.sh <code> <nome>`. Testar na TV simulada: `android-tv/testes/toca.py`.

### Emulador nativo na TV (app 2.0)
Na TV box (Android 8+, programa de 32 bits) o jogo roda no FAKE-08 compilado para o aparelho, fora do navegador. A pagina continua
sendo a tela toda; jogando ela some, no menu Home volta com a foto do jogo parado. Por isso menu, temas, filtros, saves e save states
sao os mesmos arquivos de sempre.

| Onde | O que |
|---|---|
| `servidor/static/nativo.js` | entra no lugar do corehost.js (`/frame/core.html?nat=1`), mesma cara (`window.__pcCore`); leva e traz os saves |
| `servidor/static/player.js` (P.nativo) | quando usar o nativo, escolha por TV (`pc.nat`, `pc.nat.jogos`), recados do app (`window.__pcNat`) |
| `android/src/.../JogoNativo.java` | tela do jogo embaixo da pagina e a ponte `window.PicoNativo` (abre, anda, fecha, estado, volta, foto, arquivos...) |
| `android/src/.../Teclas.java` | controle, controle remoto e teclado -> botoes do PICO-8, com os mapas de Ajustes > Controles fisicos |
| `android/nativo/motor.c` | linha do jogo, imagem (os shaders do filters.js), som (AAudio, reserva que se ajusta) |
| `android/nativo/nucleo.c` | abre o libfake08.so (libretro), saves e save states |
| `nucleos/build_fake08_android.sh` | compila o FAKE-08 (mesmos remendos da pagina) e a `prova` (teste sem Android: qemu-arm) |
| `nucleos/sorteio.py` | cartuchos sorteados para achar queda no emulador (com AddressSanitizer) |
| `android/testes/prova_tv.py` | prova numa TV simulada: teclas, menu, saves e save states nos dois sentidos, filtros, Home, trocar de jogo |

### PICO-8 oficial nativo na TV (app 2.1, em teste)
A versao de ARM do PICO-8 (a do PocketCHIP, que o dono poe na VM) roda no app sem alteracao, num processo a parte. Para o motor ele e' so mais
um nucleo. O app NAO traz o PICO-8: a TV baixa de `/api/nativo/pico8/<versao>` (arquivo so para administrador) na 1a vez.

| Onde | O que |
|---|---|
| `android/oficial/nucleo_oficial.c` | o PICO-8 com cara de nucleo libretro: abre o processo, imagem, som e botoes pela memoria dividida (`ponte_memoria.h`) |
| `android/oficial/remenda_sdl.py`, `pc_ponte.c` | a nossa SDL 2, que o PICO-8 carrega pelo caminho oficial da SDL (`SDL_DYNAMIC_API`); para o jogo quando o app para |
| `android/oficial/partida.c` | atende as chamadas ao sistema que o Android nao deixa (senao ele mata o programa) |
| `android/oficial/build.sh` | compila glibc 2.28 (a nova usa chamadas proibidas), SDL e partida: `lib/armeabi-v7a/libp8*.so` |
| `android/src/.../Oficial.java` | baixa da VM, confere sha256, prepara a pasta e diz por que nao abriu |
| `android/oficial/prova_oficial.c` | prova no computador, com o PICO-8 de verdade no qemu-arm; `falso8.c` e `android/testes/prova_tv_oficial.py`: na TV simulada |

Save state: pagina e TV de 32 bits usam o MESMO formato. Programa de 64 bits usa outro; por isso o celular joga pela pagina e o APK leva
o emulador so para armeabi-v7a. APK: `nucleos/build_fake08_android.sh`, `android/nativo/compila.sh`, depois `android/build.sh` com LIBS=...
