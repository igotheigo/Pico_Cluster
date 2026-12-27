/* Prova do FAKE-08 compilado para Android, fora do Android (qemu-user). Uso:
   prova roda CART QUADROS            -> soma de todas as imagens e do som, e ms por quadro
   prova salva CART QUADROS ARQ       -> roda, grava o estado em ARQ, roda mais 120 e mostra a soma
   prova abre CART ARQ                -> abre, roda 5, carrega o estado, roda 120 e mostra a soma (tem de ser igual a de "salva") */
#include "libretro.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <string>
#include <vector>
extern "C" void pc_som_separado(int); extern "C" void pc_som(int); extern "C" void pc_flush_cartdata();
static unsigned h = 0, hs = 0; static int fr = 0; static bool conta = false; static const char *D = getenv("PASTA") ? getenv("PASTA") : "/tmp/prova-saves";
static bool env(unsigned c, void *d) {
    c &= 0xffff;
    if (c == 3) { *(bool *)d = true; return true; } if (c == 9 || c == 31) { *(const char **)d = D; return true; }
    if (c == 10) return *(int *)d == 2; if (c == 17) { *(bool *)d = false; return true; } return false;
}
static void video(const void *d, unsigned w, unsigned a, size_t p) { if (!d || !conta) return; for (unsigned y = 0; y < a; y++) { const uint16_t *l = (const uint16_t *)((const char *)d + y * p); for (unsigned x = 0; x < w; x++) h = h * 31 + l[x]; } }
static size_t som(const int16_t *d, size_t n) { if (conta) for (size_t i = 0; i < n * 2; i++) hs = hs * 31 + (uint16_t)d[i]; return n; }
static void som1(int16_t, int16_t) {} static void poll() {}
static int16_t tecla(unsigned p, unsigned dv, unsigned, unsigned id) { if (p || (dv & 255) != 1) return 0; int s = fr / 20; return (id == 0 || id == 8) ? s % 3 == 0 : id == 7 ? s % 16 < 7 : 0; }
static std::vector<char> le(const char *n) { std::vector<char> b; FILE *f = fopen(n, "rb"); if (!f) { perror(n); exit(1); } int c; while ((c = fgetc(f)) != EOF) b.push_back((char)c); fclose(f); return b; }
static bool semSom = getenv("SEM_SOM"), semJogo = getenv("SEM_JOGO");     // para medir cada parte
static void roda(int n) { for (int i = 0; i < n; i++, fr++) { if (!semJogo) retro_run(); if (!semSom) pc_som(367); } }
int main(int n, char **v) {
    if (n < 4) return 2; std::string m = v[1]; auto b = le(v[2]); size_t t = b.size(); b.push_back(0);
    retro_set_environment(env); retro_set_video_refresh(video); retro_set_audio_sample(som1); retro_set_audio_sample_batch(som); retro_set_input_poll(poll); retro_set_input_state(tecla);
    retro_init(); retro_game_info g{}; g.path = v[2]; g.data = b.data(); g.size = t; if (!retro_load_game(&g)) { puts("recusou"); return 1; } pc_som_separado(1);
    if (m == "roda") { conta = true; clock_t a = clock(); roda(atoi(v[3])); pc_flush_cartdata(); printf("imagem %u som %u  %.3f ms/quadro\n", h, hs, 1000.0 * (clock() - a) / CLOCKS_PER_SEC / atoi(v[3]));
        for (int k = 0; k < 2; k++) { retro_unload_game(); retro_deinit(); if (k) break; retro_init(); retro_load_game(&g); fr = 0; roda(60); }     // fechar e abrir de novo, como o app faz
        return 0; }
    if (m == "salva") { roda(atoi(v[3])); std::vector<char> e(retro_serialize_size()); if (!retro_serialize(e.data(), e.size())) { puts("nao salvou"); return 1; } FILE *f = fopen(v[4], "wb"); fwrite(e.data(), 1, e.size(), f); fclose(f); }
    else { roda(5); auto e = le(v[3]); if (!retro_unserialize(e.data(), e.size())) { puts("nao carregou"); return 1; } }
    fr = 0; conta = true; roda(120); printf("depois: imagem %u\n", h); return 0;
}
