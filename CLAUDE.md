# PicoCluster - REGRAS OBRIGATORIAS (leia antes de qualquer coisa)

## 1. Tudo que for visual segue o CHECKLIST e o APPLE.md
**Toda tela, componente, botao, animacao, tema ou texto visivel ao usuario DEVE seguir:**
- `PICOCLUSTER_CHECKLIST.md` (o que construir e como deve se comportar)
- `APPLE.md` (estilo Apple: vidro e transparencia, molas/animacoes interrompiveis, tipografia,
  reduzir movimento/transparencia, feedback instantaneo)

Antes de escrever ou mudar QUALQUER coisa visual, releia os dois arquivos. Ao terminar, confira o
resultado contra eles (item por item do checklist que se aplica). Se algo visual nao seguir,
isso e um defeito a corrigir, nao uma opcao.

Pontos do checklist que valem para toda tela: estilo Apple com vidro; temas Branco, Preto e
PicoCluster; capas sem borrao (`image-rendering: pixelated`); controles digitais em dois estilos
(Vidro Transparente / Vidro Translucido); layouts separados para Retrato e Paisagem; opcao de
reduzir transparencia/movimento; configuracoes de botoes salvas por dispositivo, e favoritos,
tempo de jogo, status, tema e saves na conta do usuario.

## 2. Arquivos do PICO-8 NUNCA vao para o GitHub
O repositorio e publico e o PICO-8 e pago. Nada de binario, `pico8.dat`, zips, cartuchos ou exports.

## 3. Continuidade
Mantenha `DIARIO-DE-TRABALHO.md` atualizado a cada passo (o que vai fazer, o que fez, como,
problemas, proximo passo) e faca commit. Quem retomar le: este arquivo, `ESTRUTURA.md` (onde fica cada coisa), `PROJETO-pico8.md`,
`DIARIO-DE-TRABALHO.md`, `PICOCLUSTER_CHECKLIST.md`, `APPLE.md`.

## 4. Trabalho com o Igor
Responder em portugues. Ao mexer na VM: UM bloco de terminal para colar, testado, com backup e
comando de desfazer (skill `bloco-colavel-vm`). Servicos so pelo Tailscale.
