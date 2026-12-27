/* Prova do nucleo oficial fora do Android (o PICO-8 de ARM roda no qemu-arm): cc -I../nativo prova_oficial.c ../nativo/nucleo.c -ldl -lm
   prova NUCLEO.so PASTA_SISTEMA PASTA_SAVES CART ROTEIRO   roteiro: r60 = roda 60 quadros; b16 = aperta os bits; p500 = para 500 ms;
   fNOME.ppm = foto; s = mostra o som medio desde o ultimo s; c = processador gasto; x = fecha e abre de novo */
#include "nucleo.h"
#include <dlfcn.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
static double e2; static long ns, tot; static short pico;
static void som(const int16_t *a, size_t n) { size_t i; for (i = 0; i < n; i++) { e2 += (double)a[i * 2] * a[i * 2]; if (abs(a[i * 2]) > pico) pico = (short)abs(a[i * 2]); } ns += (long)n; tot += (long)n; }
static unsigned traduz(unsigned b) { return (b & 1 ? 1u << 6 : 0) | (b & 2 ? 1u << 7 : 0) | (b & 4 ? 1u << 4 : 0) | (b & 8 ? 1u << 5 : 0) | (b & 16 ? 1u << 0 : 0) | (b & 32 ? 1u << 8 : 0) | (b & 64 ? 1u << 3 : 0); }
static double agora(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (double)t.tv_sec + 1e-9 * (double)t.tv_nsec; }
int main(int n, char **v) {
    int i, r, q = 0; double prox; void *h; int (*fim)(void), (*cpu)(void);
    if (n < 6) return 2;
    r = nuc_abrir(v[1], v[2], v[3], v[4], NULL, 0, som); printf("abrir %d %s\n", r, nuc_nome()); if (r) return 1;
    h = dlopen(v[1], RTLD_NOW); *(void **)&fim = dlsym(h, "pc_oficial_fim"); *(void **)&cpu = dlsym(h, "pc_oficial_cpu");
    for (i = 5, prox = agora(); i < n; i++) {
        int k = atoi(v[i] + 1);
        if (v[i][0] == 'b') nuc_botoes(0, traduz((unsigned)k));
        else if (v[i][0] == 'p') { usleep((useconds_t)k * 1000); prox = agora(); }
        else if (v[i][0] == 'r') { unsigned a = nuc_quadro()->serie; double t0 = agora(); while (k-- > 0) { int g; nuc_rodar(1); q++; for (g = 0; g < 8 && tot < q * 367.5 + 1800; g++) nuc_som(367); prox += 1 / 60.; while (agora() < prox) usleep(500); } printf("rodou: %u imagens em %.2f s, fim %d\n", nuc_quadro()->serie - a, agora() - t0, fim()); }
        else if (v[i][0] == 's') { printf("som: %ld amostras, rms %.0f, pico %d\n", ns, ns ? sqrt(e2 / (double)ns) : 0, pico); ns = 0; e2 = 0; pico = 0; }
        else if (v[i][0] == 'c') printf("processador: %d ms\n", cpu());
        else if (v[i][0] == 'f') { const NucQuadro *z = nuc_quadro(); FILE *f = fopen(v[i] + 1, "wb"); unsigned x, y; fprintf(f, "P6 128 128 255\n"); for (y = 0; y < 128; y++) for (x = 0; x < 128; x++) { unsigned c = z->dados ? ((const uint16_t *)((const char *)z->dados + y * z->passo))[x] : 0; fputc((int)(c >> 11) * 255 / 31, f); fputc((int)(c >> 5 & 63) * 255 / 63, f); fputc((int)(c & 31) * 255 / 31, f); } fclose(f); }
        else if (v[i][0] == 'x') { double t = agora(); nuc_fechar(); printf("fechou em %.0f ms, fim %d\n", 1000 * (agora() - t), fim()); r = nuc_abrir(v[1], v[2], v[3], v[4], NULL, 0, som); printf("abriu de novo %d\n", r); prox = agora(); }
    }
    { double t = agora(); nuc_fechar(); printf("fechou em %.0f ms, fim %d\n", 1000 * (agora() - t), fim()); }
    return 0;
}
