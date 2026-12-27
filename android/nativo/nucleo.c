#include "nucleo.h"
#include "libretro.h"
#include <dlfcn.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifdef __ANDROID__
#include <android/log.h>
#endif

static struct {
    void *lib;
    void (*init)(void), (*deinit)(void), (*run)(void), (*reset)(void), (*unload)(void);
    void (*info)(struct retro_system_info *), (*av)(struct retro_system_av_info *);
    void (*set_env)(retro_environment_t), (*set_video)(retro_video_refresh_t), (*set_audio)(retro_audio_sample_t), (*set_batch)(retro_audio_sample_batch_t);
    void (*set_poll)(retro_input_poll_t), (*set_state)(retro_input_state_t), (*set_port)(unsigned, unsigned);
    bool (*load)(const struct retro_game_info *), (*ser)(void *, size_t), (*unser)(const void *, size_t);
    size_t (*ser_size)(void), (*mem_size)(unsigned);
    void *(*mem)(unsigned);
    int (*fim)(void), (*cpu)(void);                         /* so no PICO-8 oficial (android/oficial): o programa ja fechou? quanto processador gastou */
    void (*som_sep)(int), (*som)(int), (*grava)(void);      /* remendos nossos no FAKE-08: som quando pedido e gravar o save agora */
} N;

static char g_sis[512], g_sav[512], g_nome[64], g_versao[64];
static struct retro_system_av_info g_av;
static NucQuadro g_q;
static NucSom g_som;
static void *g_rom;
static int g_carregado, g_formato, g_imagem = 1;
static unsigned g_giro;
static volatile unsigned g_btn[4];
static volatile int16_t g_ala[4][4];
static retro_audio_buffer_status_callback_t g_cb_som;
static int16_t g_junta[512 * 2]; static int g_nj;

#define MAXOP 256
static struct { char *k, *v; int fixa; } g_op[MAXOP];
static int g_nop;

static void diz(enum retro_log_level n, const char *f, ...) {
    va_list a; va_start(a, f);
#ifdef __ANDROID__
    if (n >= RETRO_LOG_WARN) __android_log_vprint(n == RETRO_LOG_ERROR ? ANDROID_LOG_ERROR : ANDROID_LOG_WARN, "PicoNucleo", f, a);
#else
    if (n >= RETRO_LOG_WARN || getenv("FALA")) vfprintf(stderr, f, a);
#endif
    va_end(a);
}

static void opcao(const char *k, size_t nk, const char *v, size_t nv, int fixa) {
    int i;
    for (i = 0; i < g_nop; i++) if (strlen(g_op[i].k) == nk && memcmp(g_op[i].k, k, nk) == 0) break;
    if (i < g_nop) { if (g_op[i].fixa && !fixa) return; free(g_op[i].v); }
    else { if (g_nop >= MAXOP) return; g_op[i].k = strndup(k, nk); g_nop++; }
    g_op[i].v = strndup(v, nv); g_op[i].fixa = fixa;
}

static bool ambiente(unsigned c, void *d) {
    switch (c) {
    case RETRO_ENVIRONMENT_GET_SYSTEM_DIRECTORY: *(const char **)d = g_sis; return true;
    case RETRO_ENVIRONMENT_GET_SAVE_DIRECTORY: *(const char **)d = g_sav; return true;
    case RETRO_ENVIRONMENT_GET_CAN_DUPE: *(bool *)d = true; return true;
    case RETRO_ENVIRONMENT_SET_PIXEL_FORMAT: {
        enum retro_pixel_format f = *(enum retro_pixel_format *)d;
        if (f > RETRO_PIXEL_FORMAT_RGB565) return false;
        g_formato = f; return true; }
    case RETRO_ENVIRONMENT_GET_LOG_INTERFACE: ((struct retro_log_callback *)d)->log = diz; return true;
    case RETRO_ENVIRONMENT_SET_VARIABLES: {           /* "chave", "Descricao; padrao|outra|outra" */
        const struct retro_variable *v = d;
        for (; v && v->key; v++) {
            const char *p = v->value ? strstr(v->value, "; ") : NULL, *f;
            if (!p) continue;
            p += 2; f = strchr(p, '|');
            opcao(v->key, strlen(v->key), p, f ? (size_t)(f - p) : strlen(p), 0);
        }
        return true; }
    case RETRO_ENVIRONMENT_GET_VARIABLE: {
        struct retro_variable *v = d; int i;
        v->value = NULL;
        for (i = 0; i < g_nop; i++) if (strcmp(g_op[i].k, v->key) == 0) { v->value = g_op[i].v; return true; }
        return false; }
    case RETRO_ENVIRONMENT_GET_VARIABLE_UPDATE: *(bool *)d = false; return true;
    case RETRO_ENVIRONMENT_SET_GEOMETRY: if (!d) return false; g_av.geometry = *(struct retro_game_geometry *)d; return true;
    case RETRO_ENVIRONMENT_SET_SYSTEM_AV_INFO: g_av = *(struct retro_system_av_info *)d; return true;
    case RETRO_ENVIRONMENT_SET_ROTATION: g_giro = *(unsigned *)d & 3; return true;
    case RETRO_ENVIRONMENT_GET_INPUT_BITMASKS: return true;
    case RETRO_ENVIRONMENT_GET_LANGUAGE: *(unsigned *)d = RETRO_LANGUAGE_ENGLISH; return true;
    case RETRO_ENVIRONMENT_GET_AUDIO_VIDEO_ENABLE: if (d) *(int *)d = 2 | (g_imagem ? 1 : 0); return true;
    case RETRO_ENVIRONMENT_SET_AUDIO_BUFFER_STATUS_CALLBACK: g_cb_som = d ? ((struct retro_audio_buffer_status_callback *)d)->callback : NULL; return true;
    case RETRO_ENVIRONMENT_SET_MINIMUM_AUDIO_LATENCY: return true;
    case RETRO_ENVIRONMENT_SET_MEMORY_MAPS: case RETRO_ENVIRONMENT_SET_INPUT_DESCRIPTORS: case RETRO_ENVIRONMENT_SET_CONTROLLER_INFO:
    case RETRO_ENVIRONMENT_SET_PERFORMANCE_LEVEL: case RETRO_ENVIRONMENT_SET_SUPPORT_NO_GAME: case RETRO_ENVIRONMENT_SET_SERIALIZATION_QUIRKS:
    case RETRO_ENVIRONMENT_SET_SUBSYSTEM_INFO: case RETRO_ENVIRONMENT_SET_SUPPORT_ACHIEVEMENTS: case RETRO_ENVIRONMENT_SET_CONTENT_INFO_OVERRIDE: return true;
    default: return false;          /* inclusive GET_CORE_OPTIONS_VERSION: assim todo nucleo usa SET_VARIABLES */
    }
}

static void imagem(const void *d, unsigned w, unsigned h, size_t passo) {
    if (!d || !w || !h) return;     /* quadro repetido */
    g_q.dados = d; g_q.w = w; g_q.h = h; g_q.passo = passo; g_q.formato = g_formato; g_q.serie++;
}
static void despeja(void) { if (g_nj) { if (g_som) g_som(g_junta, (size_t)g_nj); g_nj = 0; } }
static void som1(int16_t e, int16_t d) { g_junta[g_nj * 2] = e; g_junta[g_nj * 2 + 1] = d; if (++g_nj == 512) despeja(); }
static size_t somn(const int16_t *d, size_t n) { despeja(); if (g_som) g_som(d, n); return n; }
static void olha(void) {}
static int16_t tecla(unsigned p, unsigned dev, unsigned idx, unsigned id) {
    if (p > 3) return 0;
    dev &= RETRO_DEVICE_MASK;
    if (dev == RETRO_DEVICE_JOYPAD) return id == RETRO_DEVICE_ID_JOYPAD_MASK ? (int16_t)g_btn[p] : id < 16 ? (int16_t)((g_btn[p] >> id) & 1) : 0;
    if (dev == RETRO_DEVICE_ANALOG) {
        if (idx == RETRO_DEVICE_INDEX_ANALOG_BUTTON) return id < 16 && (g_btn[p] >> id) & 1 ? 0x7fff : 0;
        if (idx < 2 && id < 2) return g_ala[p][idx * 2 + id];
    }
    return 0;
}

static int le(const char *c, void **d, size_t *n) {
    FILE *f = fopen(c, "rb"); long t; if (!f) return 0;
    fseek(f, 0, SEEK_END); t = ftell(f); fseek(f, 0, SEEK_SET);
    *d = t > 0 ? malloc((size_t)t) : NULL;
    if (!*d || fread(*d, 1, (size_t)t, f) != (size_t)t) { free(*d); *d = NULL; fclose(f); return 0; }
    *n = (size_t)t; fclose(f); return 1;
}

int nuc_abrir(const char *so, const char *sis, const char *sav, const char *jogo, const char *const *op, int nop, NucSom som) {
    struct retro_system_info si; struct retro_game_info gi; int i;
    nuc_fechar();
    snprintf(g_sis, sizeof g_sis, "%s", sis); snprintf(g_sav, sizeof g_sav, "%s", sav);
    for (i = 0; i + 1 < nop; i += 2) opcao(op[i], strlen(op[i]), op[i + 1], strlen(op[i + 1]), 1);
    N.lib = dlopen(so, RTLD_NOW | RTLD_LOCAL);
    if (!N.lib) { diz(RETRO_LOG_ERROR, "dlopen: %s\n", dlerror()); return NUC_SEM_BIBLIOTECA; }
#define PEGA(c, n) if (!(*(void **)&N.c = dlsym(N.lib, n))) { dlclose(N.lib); memset(&N, 0, sizeof N); return NUC_FUNCAO; }
    PEGA(init, "retro_init") PEGA(deinit, "retro_deinit") PEGA(run, "retro_run") PEGA(reset, "retro_reset") PEGA(unload, "retro_unload_game")
    PEGA(info, "retro_get_system_info") PEGA(av, "retro_get_system_av_info") PEGA(set_env, "retro_set_environment") PEGA(set_video, "retro_set_video_refresh")
    PEGA(set_audio, "retro_set_audio_sample") PEGA(set_batch, "retro_set_audio_sample_batch") PEGA(set_poll, "retro_set_input_poll") PEGA(set_state, "retro_set_input_state")
    PEGA(set_port, "retro_set_controller_port_device") PEGA(load, "retro_load_game") PEGA(ser, "retro_serialize") PEGA(unser, "retro_unserialize")
    PEGA(ser_size, "retro_serialize_size") PEGA(mem_size, "retro_get_memory_size") PEGA(mem, "retro_get_memory_data")
    g_som = som; g_formato = RETRO_PIXEL_FORMAT_0RGB1555;
    N.set_env(ambiente);
    memset(&si, 0, sizeof si); N.info(&si);
    snprintf(g_nome, sizeof g_nome, "%s", si.library_name ? si.library_name : ""); snprintf(g_versao, sizeof g_versao, "%s", si.library_version ? si.library_version : "");
    N.init();
    N.set_video(imagem); N.set_audio(som1); N.set_batch(somn); N.set_poll(olha); N.set_state(tecla);
    memset(&gi, 0, sizeof gi); gi.path = jogo;
    if (!si.need_fullpath) {
        size_t n = 0;
        if (!le(jogo, &g_rom, &n)) { nuc_fechar(); return NUC_SEM_ARQUIVO; }
        gi.data = g_rom; gi.size = n;
    } else { FILE *f = fopen(jogo, "rb"); if (!f) { nuc_fechar(); return NUC_SEM_ARQUIVO; } fclose(f); }
    if (!N.load(&gi)) { nuc_fechar(); return NUC_RECUSOU; }
    g_carregado = 1;
    *(void **)&N.fim = dlsym(N.lib, "pc_oficial_fim"); *(void **)&N.cpu = dlsym(N.lib, "pc_oficial_cpu");
    *(void **)&N.som_sep = dlsym(N.lib, "pc_som_separado"); *(void **)&N.som = dlsym(N.lib, "pc_som"); *(void **)&N.grava = dlsym(N.lib, "pc_flush_cartdata");
    if (N.som_sep && N.som) N.som_sep(1); else N.som = NULL;
    N.av(&g_av);
    for (i = 0; i < 2; i++) N.set_port((unsigned)i, RETRO_DEVICE_JOYPAD);
    return NUC_OK;
}

void nuc_fechar(void) {
    int i;
    if (N.lib) { if (g_carregado) N.unload(); N.deinit(); dlclose(N.lib); }
    memset(&N, 0, sizeof N); memset(&g_q, 0, sizeof g_q); memset(&g_av, 0, sizeof g_av);
    memset((void *)g_btn, 0, sizeof g_btn); memset((void *)g_ala, 0, sizeof g_ala);
    g_carregado = g_nj = 0; g_giro = 0; g_cb_som = NULL; g_som = NULL; g_imagem = 1;
    free(g_rom); g_rom = NULL;
    for (i = 0; i < g_nop; i++) { free(g_op[i].k); free(g_op[i].v); }
    g_nop = 0;
}

int nuc_aberto(void) { return g_carregado; }
void nuc_rodar(int com) { if (g_carregado) { g_imagem = com; N.run(); despeja(); } }
int nuc_som(int n) { if (!g_carregado || !N.som) return 0; N.som(n); despeja(); return 1; }
void nuc_grava(void) { if (g_carregado && N.grava) N.grava(); }
int nuc_fim(void) { return g_carregado && N.fim ? N.fim() : 0; }
int nuc_cpu(void) { return g_carregado && N.cpu ? N.cpu() : 0; }
void nuc_reiniciar(void) { if (g_carregado) N.reset(); }
const NucQuadro *nuc_quadro(void) { return &g_q; }
double nuc_fps(void) { return g_av.timing.fps > 1 ? g_av.timing.fps : 60; }
double nuc_taxa(void) { return g_av.timing.sample_rate > 1000 ? g_av.timing.sample_rate : 44100; }
float nuc_proporcao(void) { return g_av.geometry.aspect_ratio > 0 ? g_av.geometry.aspect_ratio : g_av.geometry.base_height ? (float)g_av.geometry.base_width / (float)g_av.geometry.base_height : 4.f / 3; }
unsigned nuc_giro(void) { return g_giro; }
const char *nuc_nome(void) { return g_nome; }
const char *nuc_versao(void) { return g_versao; }
void nuc_botoes(int p, unsigned m) { if (p >= 0 && p < 4) g_btn[p] = m; }
void nuc_alavancas(int p, int a, int b, int c, int d) { if (p >= 0 && p < 4) { g_ala[p][0] = (int16_t)a; g_ala[p][1] = (int16_t)b; g_ala[p][2] = (int16_t)c; g_ala[p][3] = (int16_t)d; } }
void nuc_analogico(int p, int sim) { if (g_carregado) N.set_port((unsigned)p, sim ? 0x205u : RETRO_DEVICE_JOYPAD); }

/* savestate: os bytes do nucleo, sem nada em volta. E' o mesmo que a pagina guarda no servidor (por isso um abre o do outro). */
void *nuc_salvar(size_t *tam) {
    size_t n; void *b;
    if (!g_carregado || !(n = N.ser_size()) || !(b = calloc(1, n))) return NULL;
    if (!N.ser(b, n)) { free(b); return NULL; }
    *tam = n; return b;
}
int nuc_carregar(const void *d, size_t n) { return g_carregado && d && n == N.ser_size() ? N.unser(d, n) : 0; }   /* tamanho diferente = de outra versao: nem tenta */
void *nuc_memoria(int tipo, size_t *tam) {
    unsigned id = tipo ? RETRO_MEMORY_RTC : RETRO_MEMORY_SAVE_RAM;
    if (!g_carregado) { *tam = 0; return NULL; }
    *tam = N.mem_size(id);
    return *tam ? N.mem(id) : NULL;
}
void nuc_folga_do_som(int ativo, unsigned cheio, int quase) { if (g_cb_som) g_cb_som(ativo, cheio, quase); }

