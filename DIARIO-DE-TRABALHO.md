# Diário de trabalho — PicoCluster

**Para quem retomar (inclusive Claude sem memória):** leia nesta ordem `PROJETO-pico8.md`
(decisões), este diário (onde parou), `PICOCLUSTER_CHECKLIST.md` (o que construir) e
`APPLE.md` (estilo visual). Responda ao Igor em português. Nunca suba arquivos do PICO-8
para o GitHub. Ao mexer na VM, siga a skill `bloco-colavel-vm`: um bloco colável, testado,
com backup e desfazer.

**Regra:** a cada passo, atualize este arquivo ANTES e DEPOIS de agir (o que vai fazer,
o que fez, como, problemas, próximo passo) e faça commit.

## Estado atual

- Fase: documentação inicial concluída; código ainda não iniciado.
- Próximo passo: bloco de teste de conversão de cartucho (ver `PROJETO-pico8.md`, Plano 1).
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
