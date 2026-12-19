# PicoCluster — Documento do projeto (decisões)

> **REGRA OBRIGATORIA:** tudo que for visual deve seguir `PICOCLUSTER_CHECKLIST.md` e `APPLE.md`. Ver `CLAUDE.md`.

> Leia este arquivo primeiro. O andamento do trabalho está em `DIARIO-DE-TRABALHO.md`;
> a lista completa de funcionalidades está em `PICOCLUSTER_CHECKLIST.md`;
> o guia visual está em `APPLE.md`.

## Por que existe

O emulador de PICO-8 do RomM é ruim: os controles na tela não saem quando se usa controle
externo, muitos jogos são incompatíveis e o som/música é ruim. O PicoCluster é um serviço
próprio, em Docker, na VM de serviços do Igor, que usa o **PICO-8 nativo oficial** para
jogar de qualquer dispositivo.

## Contexto

- Dono: Igor (fala português; responder sempre em português).
- VM Docker com vários serviços (Homer, Jellyfin, Navidrome, Kavita, Mealie, Miniflux, RomM,
  Vikunja...), acessada **somente via Tailscale**.
- Igor comprou o PICO-8 **0.2.5g** e tem os zips originais (amd64, chip, i386, osx, raspi e
  instalador Windows).
- O zip `pico-8_0.2.5g_amd64.zip` foi enviado à VM pelo FileBrowser (caminho exato ainda a
  confirmar; o bloco de teste pode procurar, sugestão `/root/media`).
- Cartuchos usados hoje pelo RomM: `root/media/roms/roms/pico` (`.p8` / `.p8.png`).

## Decisões tomadas

1. **Emulação no navegador, não no servidor.** O PICO-8 exporta o jogo para HTML
   (`export jogo.html`) e o motor oficial roda no navegador do usuário. O servidor cuida de
   biblioteca, login, conversão de cartuchos e armazenamento dos saves.
2. **Foco inicial só no emulador nativo.** Retro8, Fake-08 e Open8 como motores selecionáveis
   ficam para depois (seção "Secundários" do checklist).
3. **Saves no servidor, por usuário e por jogo**, para continuar a partida em vários
   dispositivos.
4. **Savestate:** o PICO-8 original não tem. O que se sincroniza é o save do cartucho
   (cartdata). Savestate de verdade só existe em núcleos alternativos (ex.: Retro8 via
   EmulatorJS); fica para a fase dos outros emuladores.
5. **Login com usuários diferentes, cadastro dentro do próprio serviço** (não no bloco de
   terminal). Desenho: o primeiro acesso cria a conta de administrador; o admin cria os
   demais usuários, inativa, troca senha, ou liga o cadastro aberto. O bloco de instalação
   não cria nem guarda senhas.
6. **Controles na tela:** opção Automático / Ligado / Desligado, lembrada por dispositivo.
   Automático esconde os botões quando detecta controle físico.
7. **Estilo visual:** Apple, com vidro e transparência (ver `APPLE.md`), temas Branco, Preto e
   PicoCluster.
8. **Possível extra:** guardar alguns backups antigos de save por jogo.
9. **Tudo só por Tailscale**, como os demais serviços; depois entra no Homer.

## Regra de ouro: arquivos do PICO-8 NUNCA vão para o GitHub

O repositório é **público**. O PICO-8 é pago. Os zips, o binário `pico8`, `pico8.dat`, os
cartuchos e qualquer export gerado **ficam só na VM**. No repositório vai somente código
nosso e documentação. O `.gitignore` bloqueia esses arquivos.

## Pontos não verificados (testar antes de prometer)

- Se a exportação HTML funciona **headless dentro do Docker**. Testar com um cartucho real do
  Igor. Capas dos `.p8.png` vêm na própria imagem.
- Como o HTML exportado guarda o cartdata no navegador (localStorage / IndexedDB), para
  montar a sincronização com o servidor.
- Se existe Fake-08 para navegador (não se sabe).

## Plano

1. **Bloco de teste** (um único bloco colável, testado em terminal simulado, com backup e
   comando de desfazer): descompactar o zip em container, converter um cartucho de
   `root/media/roms/roms/pico` para HTML e dizer se funcionou, sem instalar nada permanente.
2. Serviço completo: biblioteca com capas nítidas (`image-rendering: pixelated`), login e
   administração, saves por usuário/jogo no servidor, opção de controles, só Tailscale.
3. Entrada no Homer.
4. Itens do checklist, em ordem de prioridade.

## Convenções de trabalho com a VM

Ao mexer na VM entregar **um bloco de terminal para colar**, testado em terminal simulado, com
backup e comando de desfazer. Modelo de estrutura de repositório: `igotheigo/Controle-de-Midias`
(`app.py`, `Dockerfile`, `index.html`, `instalar.sh`, `tests/`, `make_block.py`, notas
`PROGRESSO-*.md`).
