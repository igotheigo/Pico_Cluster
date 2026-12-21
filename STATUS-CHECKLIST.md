# Status do checklist (atualizado em 19/12/2026, depois da instalacao na VM)

Legenda: FEITO / PARCIAL / FALTA / N-A (nao se aplica ao PICO-8 nativo). Ver `PICOCLUSTER_CHECKLIST.md`.

## Principal
| Item | Status | Observacao |
|---|---|---|
| Estilo Apple (vidro, transparencia) | FEITO | molas sem quique, sheet arrastavel com projecao de velocidade |
| Usuarios: admin, criar, inativar, trocar senha | FEITO | 1o acesso cria admin; cadastro aberto opcional |
| Saves separados por usuario | FEITO | + 5 backups por jogo; savestate e N-A no nativo |
| Tela do jogo (info, nucleo, baixar, favoritar) | FEITO | nucleo: so nativo (outros aparecem "em breve") |
| Abas Busca e Favoritos | FEITO | 20/12 (pedido do Igor): a busca fica no topo da aba Jogos (era repetida); a antiga aba Busca virou Loja (so quem tem a permissao); Favoritos continua |
| Temas Branco, Preto, PicoCluster (estrelas) | FEITO | |
| Rodar o PICO-8 nativo | FEITO | com -accept_future 1 |
| Biblioteca bonita, capa nitida, tamanhos P/M/G | FEITO | 20/12: P/M/G fica no menu Filtros (Tamanho dos cartoes); 100 jogos por vez com Mostrar mais |
| Lobby: jogando, concluidos, escolha do dia, estatisticas | FEITO | estatisticas: hoje, 7 dias, total, mais jogados (sem grafico) |
| Esconder botoes com controle fisico + botao para esconder | FEITO | Automatico/Ligado/Desligado |
| Dois estilos de botoes de vidro | FEITO | |
| Botoes Pausa e Home | FEITO | menu Home novo (20/12): sem rolar em pe e deitado, jogo pausa e fica a vista; Continuar, Reiniciar, Som, Tela cheia, Sair, save states, atalhos Filtro/Controles/Tela acesa (+Jogadores, Mouse, Teclado quando servem); 2o nivel com Voltar |
| Trocar D-pad por analogico | FEITO | Ajustes e menu Home, por aparelho, 2 estilos de vidro, 8 direcoes |
| Tamanho dos botoes pelo usuario | FEITO (geral) | tamanho e opacidade gerais; ajustar cada botao separado: DISPENSADO pelo Igor 20/12 (nao precisa no uso dele) |
| Vibracao 10-15 ms | FEITO | 12 ms (iPhone/Safari nao suporta vibracao) |
| Modo TV / navegacao so com controle | FEITO | direcional/analogico move, A escolhe, B volta, LB/RB abas; atalho do menu no jogo: Select+Start, Home ou segurar Select |
| Layouts Retrato e Paisagem | FEITO | |
| O que sincroniza x o que e local | FEITO | |
| Tags automaticas e colecoes | FEITO | tags Mouse, 2 jogadores, Save e Varios cartuchos lidas do codigo; colecoes por usuario; menu Filtros simples (como o Home: principal curto, grupos com Voltar) |
| Volume/mudo e reiniciar no Home | FEITO | volume = liga/desliga som |

## Secundarios
| Item | Status | Observacao |
|---|---|---|
| Outros emuladores (Retro8, Fake-08, Open8) e troca facil | FEITO | FAKE-08 e Retro8 na ficha do jogo (por jogo, por conta); Open8 adiado: ainda sem som e sem save do jogo (20/12) |
| Leitor de musicas dos cartuchos no lobby | FEITO | sintetizador proprio (8 ondas, efeitos, loop); mini-player de vidro; comeca no 1o toque; pausa no jogo; 20/12: todas as musicas de cada cartucho, sorteio evita as recentes, Repetir 1x-5x/sem parar (Ajustes > Musica), pilula centralizada (celular: no topo), nome longo passa, tocar abre o jogo |
| Botoes turbo | FEITO | Aᵗ verde, Bᵗ amarelo; desligado / A, B + turbo / so turbo (com aviso); ~10 Hz |
| Filtros CRT / suavizacao | FEITO | WebGL: CRT (curvatura, scanlines, mascara RGB, vinheta) e Suave (Scale2x/EPX 2x = 4x) |
| Save compativel entre nucleos | FEITO | save do jogo (cartdata) no formato do PICO-8. Nativo <-> FAKE-08: Igor confirmou com jogo real (20/12). FAKE-08 <-> Retro8: teste automatico (e2e nucleos); Igor nao conseguiu testar no Retro8 (poucos jogos rodam nele) |
| Integracao com o BBS da Lexaloffle | FEITO | aba Loja (antes dentro da Busca) (Melhores/Novos/busca, Adicionar/Atualizar), permissao por usuario (diario 19:25) |
| Nome real do jogo lido do cartucho | FEITO | titulo e autor das 2 primeiras linhas do codigo (.p8 e .p8.png, 3 formatos); sem titulo -> nome do arquivo; admin pode renomear (titulo e autor). Ler o nome desenhado no rotulo / consultar o BBS: DISPENSADO pelo Igor 20/12 |
| Backup/exportacao de saves | FEITO | ZIP por usuario (sem WebDAV) |
| Remapear controle / 2 jogadores locais | FEITO | assistente em Ajustes (mapa por modelo de controle, neste aparelho); 1o controle = J1, 2o = J2, trocar no menu Home |
| Toque como mouse / teclado virtual | FEITO | toque=clique, arrastar=segura, segurar=direito; teclado do aparelho manda teclas ao jogo; confirmar escala 0-127 com jogo real |
| Reduzir transparencia/movimento, pausar efeitos no jogo | FEITO | |
| Status "Quero jogar" e notas por jogo | FEITO | |
| Modo offline (PWA) | FEITO (Igor testou 20/12: abre sem internet e troca emulador) | app instalavel; jogos "Disponivel offline"; save e tempo sobem quando a conexao volta; conflito pergunta |

## Outras solicitacoes
| Item | Status | Observacao |
|---|---|---|
| Upload pela web, pasta monitorada, sem duplicatas | FEITO | envio pelo navegador so admin (.p8, .p8.png, .zip), nunca sobrescreve, ignora repetidos; vigia da pasta a cada 30 s |
| Status do binario e limpar cache | FEITO | nao mostra a versao do PICO-8 |
| Blindagem de toque e tela | FEITO | sem rolagem/zoom no jogo; tela acesa durante o jogo (Wake Lock em https, video mudo em http), ajuste por aparelho |
| Tela de conflito de saves | FEITO | |

## Extras pedidos pelo Igor
| Item | Status | Observacao |
|---|---|---|
| Renomear jogo (admin) | FEITO | nome manual nao e sobrescrito |
| Avaliacao de compatibilidade por emulador | FEITO | 🤔 Nao testado, 😵 Nao funciona, 😕 Funciona com falhas (+ observacao), 😄 Perfeito; selo, filtro |
| Papel Curador | FEITO | avalia compatibilidade; sem poderes de admin |
| Cartucho substituido continua o mesmo jogo | FEITO | mesmo caminho, arquivo movido ou versao nova com mesmo titulo; saves/favoritos/colecoes ficam |
| Filtro "Melhores" e Loja com Melhores/Novos | FEITO | Loja com Melhores/Novos/Atualizacoes + filtro Melhores (top 50) na biblioteca |
| Filtros novos | FEITO | LCD, Game Boy (8 tons), Brilho, So linhas, Suave HD (xBR), TV antiga (NTSC) |

## Pendencias anotadas
| Problema | Observacao |
|---|---|
| Jogos de varios cartuchos (ex.: Into Ruins) | FEITO, falta Igor testar: o pedido do 2o cartucho vai ao PicoCluster (pasta, cache ou Lexaloffle com Loja) |
| Toque como mouse e teclado virtual | RESOLVIDO 20/12: Igor testou num jogo de mouse, funcionou |
| Vibracao nao funciona no celular do Igor | RESOLVIDO 20/12: precisava de https (Tailscale) e toque mais longo (30 ms) |
| Jogos feitos no PICO-8 mais novo | alguns abrem com erro de sintaxe na 0.2.5g; resolve atualizando para 0.2.7 |

| Temas extras Candy e Sun (pedido do Igor 21:05) | FEITO | cenas animadas no #scene; Branco corrigido para o modo escuro forcado do celular |
| Outros emuladores com save state | PARCIAL | FAKE-08 FEITO (escolha por jogo, 4 espacos + automatico, continuar de onde parou); Retro8 entrou SEM save state (o nucleo nao tem); Open8 adiado |
| Temas Aurora e 1996 (pedido do Igor 20/12) | FEITO | Aurora: luz animada na horizontal; 1996: cinza com relevo, sem vidro; Igor aprovou 20/12 |
| Pausa do PICO-8 oficial no menu Home | FEITO | Igor confirmou 20/12: pausa mesmo |
