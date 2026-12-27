/* Lado do PICO-8: vai dentro da SDL (src/pc_ponte.c, posto por remenda_sdl.py). O PICO-8 carrega esta SDL pelo caminho oficial da propria
   SDL (variavel SDL_DYNAMIC_API): o programa dele nao e' alterado. */
#include "SDL_internal.h"
#include "pc_ponte.h"
#include <stdlib.h>
#include <sys/mman.h>
#include <time.h>
#include <unistd.h>
static Ponte *P; static pid_t pai; static Uint64 desconto; static uint32_t visto; static Uint64 visto_em;
static Uint64 agora(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (Uint64)t.tv_sec * 1000000000u + (Uint64)t.tv_nsec; }
Ponte *pc_ponte(void) {
    static int tentou; const char *fd;
    if (!tentou) {
        tentou = 1; pai = getppid(); fd = getenv("PC_PONTE");
        if (fd) { void *m = mmap(NULL, sizeof(Ponte), PROT_READ | PROT_WRITE, MAP_SHARED, atoi(fd), 0); if (m != MAP_FAILED && ((Ponte *)m)->marca == PONTE_MARCA) P = m; }
        visto_em = agora();
    }
    return P;
}
Uint64 pc_desconto(void) { return desconto; }        /* tempo (ns) em que o jogo ficou parado: para o PICO-8 ele nao passou */
/* o app parou de bater o pulso (menu Home, outro app na frente): fica aqui ate ele voltar. O app morreu: sai junto */
void pc_congela(void) {
    uint32_t p; Uint64 t, desde; int voltas = 0;
    if (!pc_ponte()) return;
    p = atomic_load(&P->pulso); t = agora();
    if (p != visto) { visto = p; visto_em = t; return; }
    if (t - visto_em < 150000000u || atomic_load(&P->sair)) return;
    for (desde = visto_em;;) {
        struct timespec d = {0, ++voltas < 40 ? 8000000 : 40000000};      /* parado ha tempo: olha 25 vezes por segundo, quase de graca */
        nanosleep(&d, NULL);
        if (getppid() != pai) _exit(0);
        if (atomic_load(&P->sair) || atomic_load(&P->pulso) != visto) break;
    }
    desconto += agora() - desde; visto = atomic_load(&P->pulso); visto_em = agora();
}
void pc_imagem(const Uint32 *px, int passo, int w, int h) {
    unsigned q; uint16_t *o; int x, y;
    if (!pc_ponte()) return;
    q = atomic_load(&P->quadro) + 1; o = P->img[q % PONTE_IMGS];
    for (y = 0; y < PONTE_L; y++) { const Uint32 *l = (const Uint32 *)((const Uint8 *)px + y * passo); for (x = 0; x < PONTE_L; x++) { Uint32 c = x < w && y < h ? l[x] : 0; *o++ = (uint16_t)((c >> 8 & 0xf800) | (c >> 5 & 0x07e0) | (c >> 3 & 0x001f)); } }
    atomic_store(&P->quadro, q);
}
/* espera haver lugar; devolve 0 se o PICO-8 esta saindo */
int pc_som_espera(void) {
    int voltas = 0;
    while (P && atomic_load(&P->poe) - atomic_load(&P->tira) >= PONTE_PRONTO) { struct timespec d = {0, ++voltas < 100 ? 3000000 : 40000000}; if (atomic_load(&P->sair)) return 0; if (getppid() != pai) _exit(0); nanosleep(&d, NULL); }
    return 1;
}
void pc_som(const Sint16 *a, int n) {
    unsigned p; int i;
    if (!P) return;
    p = atomic_load(&P->poe);
    for (i = 0; i < n; i++) P->som[(p + (unsigned)i) % PONTE_SOM] = a[i];
    atomic_store(&P->poe, p + (unsigned)n);
}
