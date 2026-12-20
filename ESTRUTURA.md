# Estrutura do codigo (onde fica cada coisa)

## Tela: JavaScript (`servidor/static/app/`)
Carregados nesta ordem pelo `index.html` (a ordem importa):

| Arquivo | O que tem |
|---|---|
| `nucleo.js` | atalhos (`$`, `api`, `toast`, `esc`), estado da conta (`S`), temas e preferencias |
| `cenas.js` | fundo animado: estrelas (PicoCluster) e cenas Candy, Sun e Aurora |
| `casca.js` | rotas, entrada/primeiro acesso, barra de navegacao, selo da aba Busca, lista de jogos, dados comuns (emuladores, selos, cartao) |
| `biblioteca.js` | lobby e biblioteca (Jogos, Busca, Favoritos) |
| `loja.js` | Loja da Lexaloffle e atualizacoes |
| `jogo.js` | pagina do jogo (folha arrastavel), botao Offline, abrir o jogo |
| `admin.js` | Admin e enviar cartuchos |
| `ajustes.js` | Ajustes e controles fisicos (assistente de botoes, jogadores) |
| `cliques.js` | um so ouvinte de cliques para os botoes de todas as telas |
| `menu-home.js` | HTML do jogador, botoes na tela (O e X) e o menu Home |
| `modo-tv.js` | navegar so com o controle |
| `inicio.js` | fileiras com setas, `boot()` e liga tudo (por ultimo) |

Regras de cada arquivo (todos sao `(function (PC) { ... })(window.PC)`):
- No topo, `var x = PC.x, ...`: o que ele usa dos arquivos carregados **antes**.
- `PC.nome(...)` no meio do codigo: algo de um arquivo carregado **depois** (so existe na hora da chamada).
- No fim, `PC.nome = nome`: o que os outros arquivos usam dele.
- Fora desta pasta: `player.js` (jogo, botoes, saves), `offline.js` (modo offline), `filters.js` (filtros de imagem),
  `music.js` (musica dos cartuchos), `corehost.js` (emuladores FAKE-08/Retro8), `sw.js` (service worker).

## Tela: estilo (`servidor/static/css/`)
Ordem no `index.html`: `base`, `biblioteca`, `jogo`, `ajustes`, `jogador`, `menu-home`, `loja`, `temas`, `movimento`.
- `temas.css` vem quase no fim: cada tema (principalmente o 1996) sobrepoe as outras partes.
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
