# Diário de trabalho — PicoCluster

> **REGRA OBRIGATORIA:** tudo que for visual deve seguir `PICOCLUSTER_CHECKLIST.md` e `APPLE.md`. Ver `CLAUDE.md`.

**Para quem retomar (inclusive Claude sem memória):** leia nesta ordem `PROJETO-pico8.md`
(decisões), este diário (onde parou), `PICOCLUSTER_CHECKLIST.md` (o que construir) e
`APPLE.md` (estilo visual). Responda ao Igor em português. Nunca suba arquivos do PICO-8
para o GitHub. Ao mexer na VM, siga a skill `bloco-colavel-vm`: um bloco colável, testado,
com backup e desfazer.

**Regra:** a cada passo, atualize este arquivo ANTES e DEPOIS de agir (o que vai fazer,
o que fez, como, problemas, próximo passo) e faça commit.

## Estado atual

- Fase: exportação validada e armazenamento do save descoberto. Pronto para desenhar e construir o serviço.
- Próximo passo: construir o servico (app, login/admin, biblioteca, player com sync de saves). Antes, confirmar no navegador o nome do banco IndexedDB (esperado `/user_data`, store `FILE_DATA`).
- Pendências com Igor: caminho exato do zip do PICO-8 na VM (se não souber, o bloco procura).

## Registro

### 2026-12-19
- Igor criou o repositório `igotheigo/Pico_Cluster` (público, vazio).
- Registradas as decisões até aqui em `PROJETO-pico8.md`.
- Subidos `PICOCLUSTER_CHECKLIST.md` e `APPLE.md` (enviados pelo Igor) e `.gitignore`
  que bloqueia arquivos do PICO-8.
- Criado este diário.
- **Problema:** o push para o GitHub foi recusado nesta sessão, pois o Claude não tem acesso
  de escrita ao repositório (GitHub App do Claude não instalado/ligado para esta conta).
  Os arquivos foram commitados localmente. Ver abaixo o que fazer.
- Dados da VM: zip enviado via FileBrowser (caminho a confirmar); cartuchos em
  `root/media/roms/roms/pico`.
- Criado `testes/bloco-teste-exportacao.txt`: bloco colavel que acha o zip e um cartucho, descompacta em container,
  roda o pico8 sem tela (SDL dummy) com 3 variantes de `-export` e copia o resultado para `/root/pico8-teste`.
  So le arquivos; unico efeito: criar essa pasta (desfazer: `rm -rf /root/pico8-teste`).
- Verificado: sintaxe, so ASCII, sem `!`, sem TAB/CR, 2,8 KB; simulacao com docker falso (sucesso e falha). NAO feito:
  bateria de colagem em pty e mutacao (bloco e so de leitura/diagnostico). Nao testado com o PICO-8 real.
- Igor repetiu os caminhos: cartuchos em `root/media/roms/roms/pico`; zip enviado (caminho exato nao informado, o bloco procura).
- RESULTADO DO TESTE (Igor, 19/12): funcionou na 1a tentativa (`-x cart -export game.html`, cwd=/w, imagem debian:bookworm-slim).
  Cartucho driftmania-5.p8.png -> game.html (49 KB) + game.js (1,6 MB), em `/root/pico8-teste` na VM.
  Zip esta em `/root/media/pico-8_0.2.5g_amd64.zip`. O zip tem tambem `pico8_dyn` (binario dinamico) alem do `pico8`.
  Nenhuma lib faltando foi reportada. Exportacao no Docker e viavel.
- Criado `testes/bloco-inspecao-html.txt` (somente leitura): lista trechos de storage (IDBFS, indexedDB, localStorage,
  /appdata, cartdata, syncfs) no game.html/game.js. Simulado com arquivos falsos; nao rodado no real ainda.
- RESULTADO DA INSPECAO (Igor, 19/12): o game.js usa Emscripten IDBFS montado em `/user_data` (FS.mkdir + FS.mount(IDBFS,{},"/user_data"),
  FS.syncfs(true) ao abrir, FS.syncfs(false) ao gravar). Nao usa localStorage. Ou seja: o save (cartdata) fica no IndexedDB do navegador.
  O game.html expoe `pico8_buttons[8]` (8 jogadores, bitfield), `pico8_gamepads`, `pico8_mouse`, `pico8_state` (is_paused, sound_volume),
  `pico8_gpio`, `pico8_audio_context`; toques e gamepad vao por `pico8_buttons_event` e polling de gamepad no html.
- DECISAO DE DESENHO (sync de saves): a pagina-casca do PicoCluster le/escreve o IndexedDB `/user_data` (formato IDBFS: store `FILE_DATA`,
  chave=caminho, valor={timestamp,mode,contents}) ANTES de iniciar o jogo (baixa do servidor) e depois periodicamente/ao sair (envia ao servidor).
  Saves por usuario+cartucho no servidor. Conflito: comparar timestamp (ver checklist, tela de conflito). A VERIFICAR: nome do banco e estrutura reais
  num navegador; como separar os arquivos de cada cartucho dentro de `/user_data` (cartdata id).
- Como o HTML e a casca sao nossos, os botoes digitais e a deteccao de controle ficam sob nosso controle (checklist: Auto/Ligado/Desligado).
- Igor pediu regra clara: tudo visual segue CHECKLIST e APPLE.md. Criado `CLAUDE.md` (carregado automaticamente) e aviso no topo dos documentos. Os dois arquivos foram lidos integralmente.
