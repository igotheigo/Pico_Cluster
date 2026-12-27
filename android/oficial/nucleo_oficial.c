/* O PICO-8 oficial com cara de nucleo libretro: para o motor do app ele e' mais um emulador, como o FAKE-08. O programa comprado pelo
   usuario roda SEM alteracao num processo a parte (feito para Linux, com a biblioteca C dele); imagem, som e botoes passam por uma memoria
   dividida (ponte_memoria.h). Nada do PICO-8 vem no app: a TV baixa da VM do dono, na primeira vez.
   "sistema"/oficial.txt diz como abrir: uma linha por item, "arg X" (na ordem) e "env NOME=valor". Sem savestate: o PICO-8 nao tem. */
#include "libretro.h"
#include "ponte_memoria.h"
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
#ifdef __ANDROID__
#include <android/sharedmem.h>
static int memoria(size_t n) { return ASharedMemory_create("pico8", n); }
#else
#define _GNU_SOURCE
int memfd_create(const char *, unsigned);
static int memoria(size_t n) { int f = memfd_create("pico8", 0); if (f >= 0 && ftruncate(f, (off_t)n)) { close(f); f = -1; } return f; }
#endif
#define FORA __attribute__((visibility("default")))
static retro_environment_t amb; static retro_video_refresh_t video; static retro_audio_sample_batch_t som; static retro_input_poll_t poll_; static retro_input_state_t tecla;
static Ponte *P; static int fd = -1; static pid_t filho; static int fim = -1; static unsigned visto;
static char *linhas[64], *texto;

/* 0 = rodando; senao, como acabou (codigo de saida, ou 256 + sinal) */
FORA int pc_oficial_fim(void) {
    int st; if (filho > 0 && waitpid(filho, &st, WNOHANG) == filho) { filho = 0; fim = WIFSIGNALED(st) ? 256 + WTERMSIG(st) : 1000 + WEXITSTATUS(st); }
    return filho > 0 ? 0 : fim;
}
/* tempo de processador gasto pelo PICO-8 ate agora, em ms (para os numeros de Ajustes) */
FORA int pc_oficial_cpu(void) {
    char n[48], b[512]; FILE *f; unsigned long u = 0, s = 0; char *p; size_t k;
    if (filho <= 0) return 0;
    snprintf(n, sizeof n, "/proc/%d/stat", (int)filho); if (!(f = fopen(n, "r"))) return 0;
    k = fread(b, 1, sizeof b - 1, f); fclose(f); b[k] = 0; p = strrchr(b, ')'); if (!p || sscanf(p + 2, "%*c %*d %*d %*d %*d %*d %*u %*u %*u %*u %*u %lu %lu", &u, &s) != 2) return 0;
    return (int)((u + s) * 1000 / (unsigned long)sysconf(_SC_CLK_TCK));
}
FORA unsigned retro_api_version(void) { return RETRO_API_VERSION; }
FORA void retro_set_environment(retro_environment_t f) { amb = f; }
FORA void retro_set_video_refresh(retro_video_refresh_t f) { video = f; }
FORA void retro_set_audio_sample(retro_audio_sample_t f) { (void)f; }
FORA void retro_set_audio_sample_batch(retro_audio_sample_batch_t f) { som = f; }
FORA void retro_set_input_poll(retro_input_poll_t f) { poll_ = f; }
FORA void retro_set_input_state(retro_input_state_t f) { tecla = f; }
FORA void retro_set_controller_port_device(unsigned a, unsigned b) { (void)a; (void)b; }
FORA void retro_init(void) { }
FORA void retro_get_system_info(struct retro_system_info *i) { memset(i, 0, sizeof *i); i->library_name = "PICO-8"; i->library_version = "oficial"; i->valid_extensions = "p8|png"; i->need_fullpath = true; }
FORA void retro_get_system_av_info(struct retro_system_av_info *i) { memset(i, 0, sizeof *i); i->geometry.base_width = i->geometry.max_width = i->geometry.base_height = i->geometry.max_height = PONTE_L; i->geometry.aspect_ratio = 1; i->timing.fps = 60; i->timing.sample_rate = 22050; }
static const char *pasta(unsigned c) { const char *s = NULL; return amb(c, &s) && s ? s : "."; }
static void dorme(int ms) { struct timespec t = {ms / 1000, (ms % 1000) * 1000000L}; nanosleep(&t, NULL); }

FORA void retro_unload_game(void) {
    int i;
    if (P) atomic_store(&P->sair, 1);
    for (i = 0; i < 150 && filho > 0 && !pc_oficial_fim(); i++) dorme(10);         /* sai direito: o PICO-8 grava o save */
    if (filho > 0) { kill(filho, SIGKILL); waitpid(filho, &i, 0); filho = 0; }
    if (P) { munmap(P, sizeof *P); P = NULL; } if (fd >= 0) { close(fd); fd = -1; }
    free(texto); texto = NULL;
}
FORA void retro_deinit(void) { }
FORA bool retro_load_game(const struct retro_game_info *g) {
    char n[1024], raiz[1024], casa[1024], ponte[32], *args[64], *env[32], *l, *r; int na = 0, ne = 0, nl = 0, i, pf = RETRO_PIXEL_FORMAT_RGB565; FILE *f; long t;
    if (!g || !g->path || !amb(RETRO_ENVIRONMENT_SET_PIXEL_FORMAT, &pf)) return false;
    snprintf(n, sizeof n, "%s/oficial.txt", pasta(RETRO_ENVIRONMENT_GET_SYSTEM_DIRECTORY));
    if (!(f = fopen(n, "rb"))) return false;
    fseek(f, 0, SEEK_END); t = ftell(f); rewind(f); texto = calloc(1, (size_t)t + 1); t = (long)fread(texto, 1, (size_t)t, f); fclose(f);
    for (l = strtok_r(texto, "\n", &r); l && nl < 60; l = strtok_r(NULL, "\n", &r)) linhas[nl++] = l;
    for (i = 0; i < nl; i++) { if (!strncmp(linhas[i], "arg ", 4) && na < 30) args[na++] = linhas[i] + 4; else if (!strncmp(linhas[i], "env ", 4) && ne < 24) env[ne++] = linhas[i] + 4; }
    if (!na) return false;
    fd = memoria(sizeof(Ponte)); if (fd < 0) return false;
    P = mmap(NULL, sizeof *P, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0); if (P == MAP_FAILED) { P = NULL; close(fd); fd = -1; return false; }
    memset(P, 0, sizeof *P); P->marca = PONTE_MARCA; visto = 0; fim = -1;
    snprintf(raiz, sizeof raiz, "%s", g->path); if ((l = strrchr(raiz, '/'))) *l = 0;
    snprintf(casa, sizeof casa, "%s", pasta(RETRO_ENVIRONMENT_GET_SAVE_DIRECTORY));
    snprintf(ponte, sizeof ponte, "PC_PONTE=%d", 3);
    env[ne++] = ponte; env[ne] = NULL;
    { static char *fixo[] = {"-width", "128", "-height", "128", "-windowed", "1", "-software_blit", "1", "-pixel_perfect", "1", "-volume", "256", "-accept_future", "1", "-joystick", "0"};
      for (i = 0; i < (int)(sizeof fixo / sizeof *fixo); i++) args[na++] = fixo[i]; }
    args[na++] = "-home"; args[na++] = casa; args[na++] = "-root_path"; args[na++] = raiz; args[na++] = "-run"; args[na++] = (char *)g->path; args[na] = NULL;
    snprintf(n, sizeof n, "%s/oficial-saida.txt", pasta(RETRO_ENVIRONMENT_GET_SYSTEM_DIRECTORY));
    { sigset_t todos, antes; sigfillset(&todos); pthread_sigmask(SIG_SETMASK, &todos, &antes);
      filho = fork();
      if (filho == 0) {      /* daqui ate o execve, so chamadas simples ao sistema */
        int o = open(n, O_WRONLY | O_CREAT | O_TRUNC, 0600), z = open("/dev/null", O_RDONLY); struct sigaction sa; sigset_t nada;
        memset(&sa, 0, sizeof sa); sa.sa_handler = SIG_DFL; for (i = 1; i < 32; i++) sigaction(i, &sa, NULL);
        sigemptyset(&nada); sigprocmask(SIG_SETMASK, &nada, NULL);
        i = fcntl(fd, F_DUPFD, 10); dup2(z, 0); if (o >= 0) { dup2(o, 1); dup2(o, 2); } dup2(i, 3);
        for (i = 4; i < 1024; i++) close(i);
        execve(args[0], args, env); _exit(127);
      }
      pthread_sigmask(SIG_SETMASK, &antes, NULL); }
    if (filho < 0) { filho = 0; return false; }
    return true;
}
FORA bool retro_load_game_special(unsigned a, const struct retro_game_info *b, size_t c) { (void)a; (void)b; (void)c; return false; }
FORA void retro_run(void) {
    static const unsigned char id[7] = {RETRO_DEVICE_ID_JOYPAD_LEFT, RETRO_DEVICE_ID_JOYPAD_RIGHT, RETRO_DEVICE_ID_JOYPAD_UP, RETRO_DEVICE_ID_JOYPAD_DOWN, RETRO_DEVICE_ID_JOYPAD_B, RETRO_DEVICE_ID_JOYPAD_A, RETRO_DEVICE_ID_JOYPAD_START};
    unsigned p, i, b, q; static uint16_t img[PONTE_L * PONTE_L];
    if (!P) return;
    poll_(); for (p = 0; p < 4; p++) { b = 0; for (i = 0; i < 7; i++) if (tecla(p, RETRO_DEVICE_JOYPAD, 0, id[i])) b |= 1u << i; atomic_fetch_or(&P->novos[p], b & ~atomic_exchange(&P->botoes[p], b)); }
    atomic_fetch_add(&P->pulso, 1);
    q = atomic_load(&P->quadro);
    if (q != visto) { visto = q; memcpy(img, P->img[q % PONTE_IMGS], sizeof img); video(img, PONTE_L, PONTE_L, PONTE_L * 2); }
}
FORA void pc_som_separado(int on) { (void)on; }
FORA void pc_som(int n) {
    unsigned t, tem; int i; int16_t b[1024];
    if (!P) return;
    t = atomic_load(&P->tira); tem = atomic_load(&P->poe) - t; if (n > 512) n = 512; if ((int)tem < n) n = (int)tem;
    for (i = 0; i < n; i++) b[i * 2] = b[i * 2 + 1] = P->som[(t + (unsigned)i) % PONTE_SOM];
    atomic_store(&P->tira, t + (unsigned)n); if (n) som(b, (size_t)n);
}
FORA void pc_flush_cartdata(void) { }
FORA void retro_reset(void) { }
FORA size_t retro_serialize_size(void) { return 0; }
FORA bool retro_serialize(void *a, size_t n) { (void)a; (void)n; return false; }
FORA bool retro_unserialize(const void *a, size_t n) { (void)a; (void)n; return false; }
FORA void retro_cheat_reset(void) { }
FORA void retro_cheat_set(unsigned a, bool b, const char *c) { (void)a; (void)b; (void)c; }
FORA unsigned retro_get_region(void) { return 0; }
FORA void *retro_get_memory_data(unsigned id) { (void)id; return NULL; }
FORA size_t retro_get_memory_size(unsigned id) { (void)id; return 0; }
