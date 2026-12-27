/* PicoCluster para Android - MOTOR nativo: roda o emulador (nucleo.c + libfake08.so) direto no Android, sem navegador.
   - Imagem: OpenGL ES 2 numa superficie so do jogo. Os filtros sao os MESMOS do site: a pagina manda os shaders (filters.js).
   - Som: AAudio. O som e pedido ao emulador ate encher a roda, sem depender da velocidade do jogo: jogo pesado fica lento, a musica nao.
   - Ritmo: um quadro do jogo por quadro da tela (60 Hz); atrasou, roda um a mais; atrasou demais, o jogo so fica mais lento.
   Base: o motor do RomM TV (mesmo autor, projeto SERVIDOR). Chamado por Motor.java. */
#include "nucleo.h"
#include <EGL/egl.h>
#include <GLES2/gl2.h>
#include <aaudio/AAudio.h>
#include <android/log.h>
#include <android/native_window_jni.h>
#include <jni.h>
#include <math.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/resource.h>
#include <time.h>
#include <unistd.h>
#define LOG(...) __android_log_print(ANDROID_LOG_INFO, "PicoMotor", __VA_ARGS__)

static double agora(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (double)t.tv_sec + (double)t.tv_nsec * 1e-9; }

/* ---------- som: o motor enche uma roda, o Android le ---------- */
#define RODA 32768              /* quadros (estereo) */
#define SAIDA 48000
#define ALVO_MIN 3840           /* 80 ms prontos */
#define ALVO_MAX 12000          /* 250 ms */
static int16_t s_roda[RODA * 2];
static atomic_uint s_poe, s_tira;
static AAudioStream *s_st;
static double s_taxa = 22050, s_fase;
static int16_t s_ult[2];
static atomic_int s_mudo, s_calado, s_secou, s_caiu, s_alvo = ALVO_MIN;     /* mudo = parado; calado = o botao Som do menu Home */

static unsigned cheio(void) { return atomic_load(&s_poe) - atomic_load(&s_tira); }

static aaudio_data_callback_result_t pede(AAudioStream *st, void *u, void *dados, int32_t n) {
    int16_t *o = dados; unsigned t = atomic_load_explicit(&s_tira, memory_order_relaxed), tem = atomic_load_explicit(&s_poe, memory_order_acquire) - t; int32_t i, k = (int32_t)tem < n ? (int32_t)tem : n;
    static int16_t ue, ud; static int seco = 1; int calado = atomic_load(&s_calado);
    (void)st; (void)u;
    if (atomic_load(&s_mudo)) { memset(dados, 0, (size_t)n * 4); seco = 1; return AAUDIO_CALLBACK_RESULT_CONTINUE; }          /* parado: o que esta na roda espera */
    if (seco && (int)tem < atomic_load(&s_alvo) / 2) { memset(dados, 0, (size_t)n * 4); return AAUDIO_CALLBACK_RESULT_CONTINUE; }   /* espera juntar um pouco antes de voltar */
    seco = 0;
    for (i = 0; i < k; i++) { unsigned p = (t + (unsigned)i) & (RODA - 1); ue = s_roda[p * 2]; ud = s_roda[p * 2 + 1]; o[i * 2] = ue; o[i * 2 + 1] = ud; }
    for (; i < n; i++) { ue = (int16_t)(ue * 15 / 16); ud = (int16_t)(ud * 15 / 16); o[i * 2] = ue; o[i * 2 + 1] = ud; }         /* secou: some macio, sem estalo */
    if (k < n) { int a = atomic_load(&s_alvo) + 1200; atomic_fetch_add(&s_secou, 1); if (a <= ALVO_MAX) atomic_store(&s_alvo, a); seco = 1; }
    if (calado) memset(dados, 0, (size_t)n * 4);
    atomic_store_explicit(&s_tira, t + (unsigned)k, memory_order_release);
    return AAUDIO_CALLBACK_RESULT_CONTINUE;
}
static void caiu(AAudioStream *st, void *u, aaudio_result_t e) { (void)st; (void)u; (void)e; atomic_store(&s_caiu, 1); }   /* ex.: trocou a saida de som */

static void som_fecha(void) { if (s_st) { AAudioStream_requestStop(s_st); AAudioStream_close(s_st); s_st = NULL; } }
static void som_abre(void) {
    AAudioStreamBuilder *b; int32_t rajada;
    som_fecha(); atomic_store(&s_caiu, 0);
    if (AAudio_createStreamBuilder(&b) != AAUDIO_OK) return;
    AAudioStreamBuilder_setSampleRate(b, SAIDA); AAudioStreamBuilder_setChannelCount(b, 2); AAudioStreamBuilder_setFormat(b, AAUDIO_FORMAT_PCM_I16);
    AAudioStreamBuilder_setPerformanceMode(b, AAUDIO_PERFORMANCE_MODE_LOW_LATENCY); AAudioStreamBuilder_setSharingMode(b, AAUDIO_SHARING_MODE_SHARED);
    AAudioStreamBuilder_setDataCallback(b, pede, NULL); AAudioStreamBuilder_setErrorCallback(b, caiu, NULL);
    if (AAudioStreamBuilder_openStream(b, &s_st) != AAUDIO_OK) s_st = NULL;
    AAudioStreamBuilder_delete(b);
    if (!s_st) { LOG("som: nao abriu"); return; }
    rajada = AAudioStream_getFramesPerBurst(s_st);
    AAudioStream_setBufferSizeInFrames(s_st, rajada * 4 > 1920 ? rajada * 4 : 1920);
    LOG("som: rajada %d, reserva %d", rajada, AAudioStream_getBufferSizeInFrames(s_st));
    AAudioStream_requestStart(s_st);
}
/* chamada pelo nucleo: 22050 Hz -> 48000 Hz, em linha reta entre amostras vizinhas, sem emenda entre os pedacos */
static void som_poe(const int16_t *a, size_t n) {
    unsigned p = atomic_load_explicit(&s_poe, memory_order_relaxed), livre = RODA - (p - atomic_load_explicit(&s_tira, memory_order_acquire));
    double passo = s_taxa / SAIDA; size_t i = 0;
    if (!n) return;
    while (livre > 1) {
        const int16_t *x, *y;
        if (s_fase >= 1) { size_t k = (size_t)s_fase; i += k; s_fase -= (double)k; }
        if (i >= n) break;
        x = i ? a + (i - 1) * 2 : s_ult; y = a + i * 2;
        { float f = (float)s_fase; unsigned q = p & (RODA - 1); s_roda[q * 2] = (int16_t)((float)x[0] + f * (float)(y[0] - x[0])); s_roda[q * 2 + 1] = (int16_t)((float)x[1] + f * (float)(y[1] - x[1])); }
        p++; livre--; s_fase += passo;
    }
    if (i >= n) s_fase += (double)(i - n); else s_fase = 0;      /* o que passou do fim deste pedaco continua no proximo */
    s_ult[0] = a[(n - 1) * 2]; s_ult[1] = a[(n - 1) * 2 + 1];
    atomic_store_explicit(&s_poe, p, memory_order_release);
}
static void som_enche(void) {        /* pede ao emulador o que falta para o alvo, em pedacos de ~17 ms */
    int g;
    for (g = 0; g < 24 && (int)cheio() < atomic_load(&s_alvo); g++) if (!nuc_som(367)) break;
}

/* ---------- imagem: passos de filtro. Cada passo e um shader do site; o ultimo desenha na tela, num quadrado no meio ---------- */
#define MAXP 6
#define MAXU 8
typedef struct { char nome[24]; int n; float *v; } Uni;      /* n: 1 = float, 2 = vec2, 3k = vec3[k] */
typedef struct { char *fs; int w, h, linear, prev, ent[2]; char sam[2][16]; Uni u[MAXU]; int nu; } Passo;      /* w 0 = tela; ent: -1 = imagem do jogo, k = saida do passo k, -2 = a propria saida do quadro anterior */
typedef struct { Passo p[MAXP]; int n, anim; } Filtro;
typedef struct { GLuint prog, tex[2], fbo[2]; int vez; GLint tempo; } Pronto;
static Filtro *f_novo, *f_atual; static Pronto f_gl[MAXP]; static int f_montado; static atomic_int f_erro; static char f_msg[300];

static EGLDisplay e_d = EGL_NO_DISPLAY; static EGLSurface e_s = EGL_NO_SURFACE; static EGLContext e_c = EGL_NO_CONTEXT;
static GLuint p_simples, t_jogo; static int tela_w, tela_h, tex_w, tex_h; static unsigned vista; static double t_inicio;

static void filtro_solta(Filtro *f) { int i, k; if (!f) return; for (i = 0; i < f->n; i++) { free(f->p[i].fs); for (k = 0; k < f->p[i].nu; k++) free(f->p[i].u[k].v); } free(f); }

static GLuint shader(GLenum t, const char *s) {
    GLuint x = glCreateShader(t); GLint ok = 0;
    glShaderSource(x, 1, &s, NULL); glCompileShader(x); glGetShaderiv(x, GL_COMPILE_STATUS, &ok);
    if (!ok) { glGetShaderInfoLog(x, sizeof f_msg, NULL, f_msg); LOG("shader: %s", f_msg); glDeleteShader(x); return 0; }
    return x;
}
static GLuint programa(const char *frag) {
    GLuint p, v = shader(GL_VERTEX_SHADER, "attribute vec2 p; varying vec2 uv; void main(){ uv = p * 0.5 + 0.5; gl_Position = vec4(p, 0.0, 1.0); }"), f = shader(GL_FRAGMENT_SHADER, frag); GLint ok = 0;
    if (!v || !f) return 0;
    p = glCreateProgram(); glAttachShader(p, v); glAttachShader(p, f); glBindAttribLocation(p, 0, "p"); glLinkProgram(p); glGetProgramiv(p, GL_LINK_STATUS, &ok);
    glDeleteShader(v); glDeleteShader(f);
    if (!ok) { glGetProgramInfoLog(p, sizeof f_msg, NULL, f_msg); LOG("programa: %s", f_msg); glDeleteProgram(p); return 0; }
    return p;
}
static GLuint textura(GLint filtro) { GLuint t; glGenTextures(1, &t); glBindTexture(GL_TEXTURE_2D, t); glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, filtro); glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, filtro); glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE); glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE); return t; }

static void filtro_desmonta(void) {
    int i, k; for (i = 0; i < MAXP; i++) { if (f_gl[i].prog) glDeleteProgram(f_gl[i].prog); for (k = 0; k < 2; k++) { if (f_gl[i].tex[k]) glDeleteTextures(1, &f_gl[i].tex[k]); if (f_gl[i].fbo[k]) glDeleteFramebuffers(1, &f_gl[i].fbo[k]); } }
    memset(f_gl, 0, sizeof f_gl); f_montado = 0;
}
static void filtro_monta(void) {
    int i, k; Filtro *f = f_atual;
    filtro_desmonta(); f_montado = 1; if (!f) return;
    for (i = 0; i < f->n; i++) {
        Passo *p = &f->p[i]; Pronto *g = &f_gl[i];
        if (!(g->prog = programa(p->fs))) goto ruim;
        glUseProgram(g->prog); g->tempo = glGetUniformLocation(g->prog, "time");
        for (k = 0; k < 2; k++) if (p->sam[k][0]) glUniform1i(glGetUniformLocation(g->prog, p->sam[k]), k);
        for (k = 0; k < p->nu; k++) { GLint l = glGetUniformLocation(g->prog, p->u[k].nome); if (p->u[k].n == 1) glUniform1f(l, p->u[k].v[0]); else if (p->u[k].n == 2) glUniform2f(l, p->u[k].v[0], p->u[k].v[1]); else glUniform3fv(l, p->u[k].n / 3, p->u[k].v); }
        if (p->w) for (k = 0; k < 1 + (p->prev != 0); k++) {
            uint8_t *zero = calloc(1, (size_t)p->w * (size_t)p->h * 4);
            g->tex[k] = textura(p->linear ? GL_LINEAR : GL_NEAREST); glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, p->w, p->h, 0, GL_RGBA, GL_UNSIGNED_BYTE, zero); free(zero);
            glGenFramebuffers(1, &g->fbo[k]); glBindFramebuffer(GL_FRAMEBUFFER, g->fbo[k]); glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, g->tex[k], 0);
            if (glCheckFramebufferStatus(GL_FRAMEBUFFER) != GL_FRAMEBUFFER_COMPLETE) { strcpy(f_msg, "framebuffer"); goto ruim; }
        }
    }
    glBindFramebuffer(GL_FRAMEBUFFER, 0); LOG("filtro: %d passo(s)", f->n); return;
ruim:   /* este aparelho nao aceita o filtro: imagem sem filtro, e a pagina e avisada */
    glBindFramebuffer(GL_FRAMEBUFFER, 0); filtro_desmonta(); f_montado = 1; filtro_solta(f_atual); f_atual = NULL; atomic_store(&f_erro, 1);
}

static void tela_fecha(void) {
    if (e_d == EGL_NO_DISPLAY) return;
    eglMakeCurrent(e_d, EGL_NO_SURFACE, EGL_NO_SURFACE, EGL_NO_CONTEXT);
    if (e_c != EGL_NO_CONTEXT) eglDestroyContext(e_d, e_c);
    if (e_s != EGL_NO_SURFACE) eglDestroySurface(e_d, e_s);
    eglTerminate(e_d); e_d = EGL_NO_DISPLAY; e_s = EGL_NO_SURFACE; e_c = EGL_NO_CONTEXT;
    p_simples = t_jogo = 0; tex_w = tex_h = 0; vista = 0; memset(f_gl, 0, sizeof f_gl); f_montado = 0;
}
static int tela_abre(ANativeWindow *j) {
    const EGLint a[] = {EGL_RENDERABLE_TYPE, EGL_OPENGL_ES2_BIT, EGL_SURFACE_TYPE, EGL_WINDOW_BIT, EGL_RED_SIZE, 8, EGL_GREEN_SIZE, 8, EGL_BLUE_SIZE, 8, EGL_NONE}, c[] = {EGL_CONTEXT_CLIENT_VERSION, 2, EGL_NONE}; EGLConfig cf; EGLint n = 0;
    tela_fecha();
    e_d = eglGetDisplay(EGL_DEFAULT_DISPLAY);
    if (!eglInitialize(e_d, NULL, NULL) || !eglChooseConfig(e_d, a, &cf, 1, &n) || n < 1) { LOG("egl: sem configuracao"); tela_fecha(); return 0; }
    e_s = eglCreateWindowSurface(e_d, cf, j, NULL); e_c = eglCreateContext(e_d, cf, EGL_NO_CONTEXT, c);
    if (e_s == EGL_NO_SURFACE || e_c == EGL_NO_CONTEXT || !eglMakeCurrent(e_d, e_s, e_s, e_c)) { LOG("egl: nao abriu %x", eglGetError()); tela_fecha(); return 0; }
    eglSwapInterval(e_d, 1);
    eglQuerySurface(e_d, e_s, EGL_WIDTH, &tela_w); eglQuerySurface(e_d, e_s, EGL_HEIGHT, &tela_h);
    p_simples = programa("precision mediump float; varying vec2 uv; uniform sampler2D t; void main(){ gl_FragColor = vec4(texture2D(t, uv).rgb, 1.0); }");
    glPixelStorei(GL_UNPACK_ALIGNMENT, 1); glDisable(GL_DEPTH_TEST); glDisable(GL_DITHER); glDisable(GL_BLEND);
    LOG("tela %dx%d %s", tela_w, tela_h, (const char *)glGetString(GL_RENDERER));
    return 1;
}
static void envia(const NucQuadro *q) {     /* manda de baixo para cima, como a pagina faz: os shaders contam o y para cima */
    static uint16_t vira[256 * 256]; unsigned y;
    if (q->formato != NUC_565 || q->w > 256 || q->h > 256) return;
    for (y = 0; y < q->h; y++) memcpy(vira + (size_t)(q->h - 1 - y) * q->w, (const uint8_t *)q->dados + y * q->passo, q->w * 2);
    if (!t_jogo) t_jogo = textura(GL_NEAREST);
    glActiveTexture(GL_TEXTURE0); glBindTexture(GL_TEXTURE_2D, t_jogo);
    if (tex_w != (int)q->w || tex_h != (int)q->h) { glTexImage2D(GL_TEXTURE_2D, 0, GL_RGB, (GLsizei)q->w, (GLsizei)q->h, 0, GL_RGB, GL_UNSIGNED_SHORT_5_6_5, vira); tex_w = (int)q->w; tex_h = (int)q->h; }
    else glTexSubImage2D(GL_TEXTURE_2D, 0, 0, 0, (GLsizei)q->w, (GLsizei)q->h, GL_RGB, GL_UNSIGNED_SHORT_5_6_5, vira);
}
static void quadrado(void) { static const float v[8] = {-1, -1, 1, -1, -1, 1, 1, 1}; glEnableVertexAttribArray(0); glVertexAttribPointer(0, 2, GL_FLOAT, GL_FALSE, 0, v); glDrawArrays(GL_TRIANGLE_STRIP, 0, 4); }
static void na_tela(void) {
    int s = tela_w < tela_h ? tela_w : tela_h;
    glBindFramebuffer(GL_FRAMEBUFFER, 0); glViewport(0, 0, tela_w, tela_h); glClearColor(0, 0, 0, 1); glClear(GL_COLOR_BUFFER_BIT);
    glViewport((tela_w - s) / 2, (tela_h - s) / 2, s, s);
}
static void pinta(void) {
    const NucQuadro *q = nuc_quadro(); int i, k;
    if (f_novo) { filtro_solta(f_atual); f_atual = f_novo->n ? f_novo : (filtro_solta(f_novo), (Filtro *)NULL); f_novo = NULL; f_montado = 0; }
    if (!f_montado) filtro_monta();
    if (q->dados && q->serie != vista) { envia(q); vista = q->serie; }
    if (!t_jogo) { na_tela(); return; }
    if (!f_atual) { na_tela(); glUseProgram(p_simples); glActiveTexture(GL_TEXTURE0); glBindTexture(GL_TEXTURE_2D, t_jogo); quadrado(); return; }
    for (i = 0; i < f_atual->n; i++) {
        Passo *p = &f_atual->p[i]; Pronto *g = &f_gl[i];
        glUseProgram(g->prog);
        for (k = 0; k < 2; k++) if (p->sam[k][0]) { int e = p->ent[k]; GLuint t = e == -1 ? t_jogo : e == -2 ? g->tex[1 - g->vez] : f_gl[e].tex[f_atual->p[e].prev ? 1 - f_gl[e].vez : 0]; glActiveTexture(GL_TEXTURE0 + (GLenum)k); glBindTexture(GL_TEXTURE_2D, t); }
        if (g->tempo >= 0) glUniform1f(g->tempo, f_atual->anim ? (float)fmod(agora() - t_inicio, 1000) : 0);
        if (p->w) { glBindFramebuffer(GL_FRAMEBUFFER, g->fbo[p->prev ? g->vez : 0]); glViewport(0, 0, p->w, p->h); } else na_tela();
        quadrado();
        if (p->prev) g->vez = 1 - g->vez;      /* quem le este passo agora le o que acabou de ser desenhado (1 - vez) */
    }
    glActiveTexture(GL_TEXTURE0);
}

/* ---------- a linha que roda o jogo ---------- */
static pthread_t l_id, l_ids; static int l_viva, l_som; static atomic_int l_sair, l_pausa = 1;
static pthread_mutex_t trava = PTHREAD_MUTEX_INITIALIZER; static pthread_cond_t aviso = PTHREAD_COND_INITIALIZER;   /* protege o nucleo, a janela e o filtro */
static ANativeWindow *janela; static int janela_nova; static double hz = 60;
static atomic_uint b_fixo[4], b_turbo[4], b_novo[4]; static unsigned b_toque[4]; static int b_resta[4];     /* toque mais curto que um quadro nao se perde: vale por 2 quadros */
static atomic_int c_quadros; static double c_tempo, c_ocupado, c_pior;        /* contas de Ajustes: jogo rodado, tempo de relogio e tempo ocupado */

/* bits do PICO-8 (1 esq, 2 dir, 4 cima, 8 baixo, 16 O, 32 X, 64 Start) -> botoes que o FAKE-08 le */
static unsigned traduz(unsigned b) { return (b & 1 ? 1u << 6 : 0) | (b & 2 ? 1u << 7 : 0) | (b & 4 ? 1u << 4 : 0) | (b & 8 ? 1u << 5 : 0) | (b & 16 ? 1u << 0 : 0) | (b & 32 ? 1u << 8 : 0) | (b & 64 ? 1u << 3 : 0); }

/* O som abre numa linha so dele: abrir pode demorar, e o jogo e a tela nao esperam. Pausado por mais de 3 s, devolve a saida de som para a TV */
static void *linha_som(void *u) {
    int quieto = 0, volta = 0; (void)u;
    while (!atomic_load(&l_sair)) {
        quieto = atomic_load(&l_pausa) ? quieto + 1 : 0;
        if (quieto > 60) som_fecha();
        else if (atomic_exchange(&s_caiu, 0) || (!s_st && !quieto && volta-- <= 0)) { som_abre(); volta = 40; }
        if (s_st) volta = 0;
        usleep(50000);
    }
    som_fecha(); return NULL;
}
static void *linha(void *u) {
    double antes = 0, deve = 0; int aberto = 0; unsigned quadro = 0;
    (void)u; setpriority(PRIO_PROCESS, 0, -8);
    pthread_mutex_lock(&trava);
    while (!atomic_load(&l_sair)) {
        double t0, t1; int n, i, p;
        if (janela_nova) { janela_nova = 0; if (aberto) { tela_fecha(); aberto = 0; } if (janela) aberto = tela_abre(janela); pthread_cond_broadcast(&aviso); antes = 0; }
        if (!aberto || !nuc_aberto()) { pthread_cond_wait(&aviso, &trava); antes = 0; continue; }
        if (atomic_load(&l_pausa)) {
            atomic_store(&s_mudo, 1); for (p = 0; p < 4; p++) b_resta[p] = 0;
            pinta(); eglSwapBuffers(e_d, e_s);              /* deixa o ultimo quadro na tela e dorme */
            if (atomic_load(&l_pausa) && !janela_nova && !atomic_load(&l_sair)) pthread_cond_wait(&aviso, &trava);
            antes = 0; continue;
        }
        t0 = agora();
        if (antes == 0) { n = 1; deve = 0; }
        else {      /* a tela nao devolve cada quadro na hora exata; por isso vale a conta somada (em quadros de 60 Hz) */
            deve += (t0 - antes) * 60 - 1; n = 1; c_tempo += t0 - antes;
            if (fabs(hz - 60) < 1.2) deve *= .998;          /* tela de 59,94 Hz: acompanha a tela em vez de pular um quadro por vez */
            if (deve > 3) deve = 3;                         /* atrasou demais: o jogo fica mais lento, sem dar saltos */
            if (deve >= 1.5) { n = 2; deve -= 1; }
            else if (deve <= -1) { n = 0; deve += 1; }      /* tela mais rapida que 60 Hz */
        }
        antes = t0;
        for (i = 0; i < n && !atomic_load(&l_sair); i++, quadro++) {
            for (p = 0; p < 4; p++) {
                unsigned novo = atomic_exchange(&b_novo[p], 0), b = atomic_load(&b_fixo[p]) | (quadro / 3 % 2 ? 0 : atomic_load(&b_turbo[p]));     /* turbo: 10 vezes por segundo */
                if (novo) { b_toque[p] = novo; b_resta[p] = 2; }
                if (b_resta[p] > 0) { b_resta[p]--; b |= b_toque[p]; }
                nuc_botoes(p, traduz(b));
            }
            nuc_rodar(i == n - 1); som_enche();
        }
        som_enche(); atomic_store(&s_mudo, 0); atomic_fetch_add(&c_quadros, n);
        t1 = agora(); c_ocupado += t1 - t0; if (t1 - t0 > c_pior && atomic_load(&c_quadros) > 120) c_pior = t1 - t0;
        pinta();
        pthread_mutex_unlock(&trava);
        eglSwapBuffers(e_d, e_s);                           /* espera a tela; enquanto isso o Java pode pedir save e savestate */
        pthread_mutex_lock(&trava);
    }
    if (aberto) tela_fecha();
    pthread_mutex_unlock(&trava);
    return NULL;
}
static void acorda(void) { pthread_cond_broadcast(&aviso); }

/* ---------- Java ---------- */
#define J(r, n) JNIEXPORT r JNICALL Java_br_picocluster_app_Motor_##n
J(jint, abrir)(JNIEnv *e, jclass c, jstring so, jstring sis, jstring sav, jstring jogo) {      /* abre parado: quem chama decide quando comeca */
    const char *s[4]; jstring j[4]; int i, r; (void)c;
    j[0] = so; j[1] = sis; j[2] = sav; j[3] = jogo;
    for (i = 0; i < 4; i++) s[i] = (*e)->GetStringUTFChars(e, j[i], NULL);
    pthread_mutex_lock(&trava);
    atomic_store(&l_pausa, 1); atomic_store(&s_mudo, 1);
    r = nuc_abrir(s[0], s[1], s[2], s[3], NULL, 0, som_poe);
    atomic_store(&s_tira, atomic_load(&s_poe)); s_fase = 0; s_ult[0] = s_ult[1] = 0; s_taxa = nuc_taxa(); atomic_store(&s_alvo, ALVO_MIN);
    atomic_store(&s_secou, 0); atomic_store(&c_quadros, 0); c_tempo = c_ocupado = c_pior = 0; vista = 0; t_inicio = agora();
    for (i = 0; i < 4; i++) { atomic_store(&b_fixo[i], 0); atomic_store(&b_turbo[i], 0); atomic_store(&b_novo[i], 0); }
    acorda(); pthread_mutex_unlock(&trava);
    for (i = 0; i < 4; i++) (*e)->ReleaseStringUTFChars(e, j[i], s[i]);
    return r;
}
J(void, comecar)(JNIEnv *e, jclass c, jfloat h) { (void)e; (void)c; if (l_viva) return; hz = h > 20 ? h : 60; atomic_store(&l_sair, 0); if (pthread_create(&l_id, NULL, linha, NULL) == 0) { l_viva = 1; l_som = pthread_create(&l_ids, NULL, linha_som, NULL) == 0; } }
J(void, fechar)(JNIEnv *e, jclass c) {
    (void)e; (void)c;
    if (l_viva) { atomic_store(&l_sair, 1); pthread_mutex_lock(&trava); acorda(); pthread_mutex_unlock(&trava); pthread_join(l_id, NULL); if (l_som) pthread_join(l_ids, NULL); l_som = l_viva = 0; }
    pthread_mutex_lock(&trava); nuc_fechar(); pthread_mutex_unlock(&trava);
}
J(void, janela)(JNIEnv *e, jclass c, jobject s) {        /* null = a tela sumiu; so volta quando a linha ja largou a antiga */
    ANativeWindow *velha; struct timespec t; (void)c;
    pthread_mutex_lock(&trava);
    velha = janela; janela = s ? ANativeWindow_fromSurface(e, s) : NULL; janela_nova = 1; acorda();
    clock_gettime(CLOCK_REALTIME, &t); t.tv_sec += 2;
    while (l_viva && janela_nova) if (pthread_cond_timedwait(&aviso, &trava, &t)) break;
    if (velha) ANativeWindow_release(velha);
    pthread_mutex_unlock(&trava);
}
J(void, pausar)(JNIEnv *e, jclass c, jboolean p) { (void)e; (void)c; int i; atomic_store(&l_pausa, p); for (i = 0; i < 4; i++) atomic_store(&b_novo[i], 0); if (p) atomic_store(&s_mudo, 1); pthread_mutex_lock(&trava); acorda(); pthread_mutex_unlock(&trava); }
J(void, calar)(JNIEnv *e, jclass c, jboolean m) { (void)e; (void)c; atomic_store(&s_calado, m); }
J(void, botoes)(JNIEnv *e, jclass c, jint porta, jint fixo, jint turbo) { (void)e; (void)c; if (porta < 0 || porta > 3) return; atomic_fetch_or(&b_novo[porta], (unsigned)fixo & ~atomic_exchange(&b_fixo[porta], (unsigned)fixo)); atomic_store(&b_turbo[porta], (unsigned)turbo); }
J(void, gravar)(JNIEnv *e, jclass c) { (void)e; (void)c; pthread_mutex_lock(&trava); nuc_grava(); pthread_mutex_unlock(&trava); }
J(jbyteArray, salvar)(JNIEnv *e, jclass c) {
    size_t n = 0; void *p; jbyteArray a = NULL; (void)c;
    pthread_mutex_lock(&trava); p = nuc_salvar(&n); pthread_mutex_unlock(&trava);
    if (p && (a = (*e)->NewByteArray(e, (jsize)n))) (*e)->SetByteArrayRegion(e, a, 0, (jsize)n, p);
    free(p); return a;
}
J(jboolean, carregar)(JNIEnv *e, jclass c, jbyteArray a) {
    jsize n = (*e)->GetArrayLength(e, a); jbyte *p = (*e)->GetByteArrayElements(e, a, NULL); int ok; (void)c;
    pthread_mutex_lock(&trava);
    if (atomic_load(&c_quadros) == 0) { nuc_rodar(0); nuc_rodar(0); }       /* o cartucho so existe de verdade depois do 1o quadro */
    ok = nuc_carregar(p, (size_t)n); if (ok) { nuc_rodar(1); atomic_store(&s_tira, atomic_load(&s_poe)); }
    acorda(); pthread_mutex_unlock(&trava);
    (*e)->ReleaseByteArrayElements(e, a, p, JNI_ABORT); return ok != 0;
}
J(jbyteArray, foto)(JNIEnv *e, jclass c) {      /* a imagem do jogo agora: 128 x 128, RGB565, de cima para baixo */
    const NucQuadro *q; jbyteArray a = NULL; unsigned y; (void)c;
    pthread_mutex_lock(&trava); q = nuc_quadro();
    if (q->dados && q->formato == NUC_565 && q->w == 128 && q->h == 128 && (a = (*e)->NewByteArray(e, 32768))) for (y = 0; y < 128; y++) (*e)->SetByteArrayRegion(e, a, (jsize)(y * 256), 256, (const jbyte *)q->dados + y * q->passo);
    pthread_mutex_unlock(&trava); return a;
}
/* filtro: montar(passos) = [fs, "w h linear prev anim", "sampler entrada sampler entrada", "uniforme valores...", ... , null] por passo; lista vazia = sem filtro */
J(void, filtro)(JNIEnv *e, jclass c, jobjectArray l) {
    Filtro *f = calloc(1, sizeof *f); int i, n = (*e)->GetArrayLength(e, l), campo = 0; Passo *p = NULL; (void)c;
    for (i = 0; f && i < n; i++) {
        jstring js = (*e)->GetObjectArrayElement(e, l, i); const char *s;
        if (!js) { campo = 0; continue; }
        s = (*e)->GetStringUTFChars(e, js, NULL);
        if (campo == 0) { if (f->n < MAXP) { p = &f->p[f->n++]; p->fs = strdup(s); p->ent[0] = p->ent[1] = -1; } else p = NULL; }
        else if (p && campo == 1) { int an = 0; sscanf(s, "%d %d %d %d %d", &p->w, &p->h, &p->linear, &p->prev, &an); f->anim |= an; }
        else if (p && campo == 2) sscanf(s, "%15s %d %15s %d", p->sam[0], &p->ent[0], p->sam[1], &p->ent[1]);
        else if (p && p->nu < MAXU) {
            Uni *x = &p->u[p->nu]; char *d = strdup(s), *t, *r = NULL; x->v = calloc(96, sizeof(float));
            if ((t = strtok_r(d, " ", &r))) { strncpy(x->nome, t, sizeof x->nome - 1); while ((t = strtok_r(NULL, " ", &r)) && x->n < 96) x->v[x->n++] = strtof(t, NULL); p->nu++; } else free(x->v);
            free(d);
        }
        campo++; (*e)->ReleaseStringUTFChars(e, js, s); (*e)->DeleteLocalRef(e, js);
    }
    for (i = 0; f && i < f->n; i++) { int k; for (k = 0; k < 2; k++) if (f->p[i].ent[k] >= i) f->p[i].ent[k] = -1; if (f->p[i].w < 0 || f->p[i].w > 1024 || f->p[i].h < 0 || f->p[i].h > 1024) f->p[i].w = f->p[i].h = 128; }
    atomic_store(&f_erro, 0);
    pthread_mutex_lock(&trava); filtro_solta(f_novo); f_novo = f; acorda(); pthread_mutex_unlock(&trava);
}
J(jboolean, filtroRuim)(JNIEnv *e, jclass c) { (void)e; (void)c; return atomic_load(&f_erro) != 0; }
/* [quadros, tempo jogado ms, tempo ocupado ms, vezes que o som secou, reserva de som ms, pior quadro ms x10, lado da tela do jogo] */
J(jintArray, contas)(JNIEnv *e, jclass c) {
    jint v[9]; jintArray a = (*e)->NewIntArray(e, 9); (void)c;
    pthread_mutex_lock(&trava); v[7] = nuc_aberto() ? (jint)nuc_quadro()->serie : 0; v[8] = nuc_cpu(); pthread_mutex_unlock(&trava);
    v[0] = atomic_load(&c_quadros); v[1] = (jint)(c_tempo * 1000); v[2] = (jint)(c_ocupado * 1000); v[3] = atomic_load(&s_secou); v[4] = atomic_load(&s_alvo) * 1000 / SAIDA; v[5] = (jint)(c_pior * 10000); v[6] = tela_w < tela_h ? tela_w : tela_h;
    (*e)->SetIntArrayRegion(e, a, 0, 9, v); return a;
}
J(jint, fim)(JNIEnv *e, jclass c) { int r; (void)e; (void)c; pthread_mutex_lock(&trava); r = nuc_fim(); pthread_mutex_unlock(&trava); return r; }
