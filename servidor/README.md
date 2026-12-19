# PicoCluster - servidor

Serviço para jogar cartuchos PICO-8 com o **PICO-8 nativo oficial** exportado para HTML.
O jogo roda no navegador; o servidor cuida de login, biblioteca, exportação (com cache) e saves por usuário e por jogo.

> Tudo que é visual segue `../PICOCLUSTER_CHECKLIST.md` e `../APPLE.md` (ver `../CLAUDE.md`).
> Os arquivos do PICO-8 **nunca** entram no repositório.

## Pastas (variáveis de ambiente)
| Variável | Padrão | Conteúdo |
|---|---|---|
| `PICO_DATA` | `/data` | banco SQLite, chave da sessão, cache dos jogos exportados |
| `PICO_BIN` | `/pico8` | pasta com `pico8` e `pico8.dat` (do zip amd64) |
| `PICO_CARTS` | `/carts` | cartuchos `.p8` e `.p8.png` (lidos, nunca alterados) |

## Rodar
```
docker compose up -d --build
```
Abra `http://100.80.17.50:8097`. O primeiro acesso cria a conta de administrador; os outros usuários são criados em **Admin**
(ou com o cadastro aberto ligado).

## Testes
```
pip install flask pytest playwright pillow
python -m pytest -q tests/test_app.py     # API (27 testes)
python tests/mutar_app.py                  # mutação: cada defeito plantado tem de ser pego
python tests/e2e.py /tmp/capturas          # ponta a ponta no Chromium, com um "pico8" falso
```

## Como os saves funcionam
O HTML exportado guarda o cartdata no IndexedDB (IDBFS do Emscripten, pasta `/user_data`).
Antes de abrir um jogo, o player apaga esses bancos e grava neles o save do servidor; durante o jogo envia a cada 15 s,
ao esconder a aba e ao sair. Todos os jogos abrem no mesmo endereço (`/frame/game.html?g=ID`) porque o nome do banco
pode depender do caminho da página.
