# Diário de trabalho — PicoCluster

**Para quem retomar (inclusive Claude sem memória):** leia nesta ordem `PROJETO-pico8.md`
(decisões), este diário (onde parou), `PICOCLUSTER_CHECKLIST.md` (o que construir) e
`APPLE.md` (estilo visual). Responda ao Igor em português. Nunca suba arquivos do PICO-8
para o GitHub. Ao mexer na VM, siga a skill `bloco-colavel-vm`: um bloco colável, testado,
com backup e desfazer.

**Regra:** a cada passo, atualize este arquivo ANTES e DEPOIS de agir (o que vai fazer,
o que fez, como, problemas, próximo passo) e faça commit.

## Estado atual

- Fase: bloco de teste de exportação entregue ao Igor; aguardando o resultado dele.
- Próximo passo: ler a saída do teste. Se exportou, inspecionar o HTML (como guarda o cartdata) e começar o serviço. Se não, ajustar flags/libs.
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
