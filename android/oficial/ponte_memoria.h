/* Memoria dividida entre o app (nucleo_oficial.c) e o PICO-8 oficial (a nossa SDL, remenda_sdl.py). So numeros simples: os dois lados
   sao programas diferentes, com bibliotecas C diferentes. */
#ifndef PONTE_MEMORIA_H
#define PONTE_MEMORIA_H
#include <stdatomic.h>
#include <stdint.h>
#define PONTE_MARCA 0x50384F31u     /* "P8O1" */
#define PONTE_L 128
#define PONTE_IMGS 4                /* escreve numa enquanto a outra e lida */
#define PONTE_SOM 8192              /* amostras (mono, 22050 Hz) */
#define PONTE_PRONTO 512            /* o som do PICO-8 e feito quando sobra menos que isto */
typedef struct {
    uint32_t marca; atomic_uint pulso;                  /* o app bate o pulso a cada quadro; parou de bater = jogo parado (menu Home) */
    atomic_uint sair;                                   /* 1 = feche direito (o PICO-8 grava o save ao sair) */
    atomic_uint quadro;                                 /* quantas imagens ja vieram; a ultima esta em img[quadro % PONTE_IMGS] */
    atomic_uint botoes[4];                              /* bits do PICO-8: 1 esq, 2 dir, 4 cima, 8 baixo, 16 O, 32 X, 64 Start */
    atomic_uint poe, tira; atomic_int taxa;
    atomic_uint novos[4];                               /* botoes que desceram e o PICO-8 ainda nao viu: toque rapido nao se perde */
    uint32_t sobra;
    uint16_t img[PONTE_IMGS][PONTE_L * PONTE_L];        /* RGB 565 */
    int16_t som[PONTE_SOM];
} Ponte;
#endif
