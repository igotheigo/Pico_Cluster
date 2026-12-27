/* Programa de mentira com o jeito do PICO-8 (SDL 2 embutida, tela 128x128, som de 22050 Hz, controle, save em -home/cdata): prova a ponte na TV
   simulada, que e' x86 (o PICO-8 de ARM nao roda la). Compilado contra a mesma glibc 2.28; a SDL dele e' trocada pela nossa por SDL_DYNAMIC_API. */
#include <SDL.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>
static double fase; static int tom = 440;
static void som(void *u, Uint8 *b, int n) { Sint16 *a = (Sint16 *)b; int i; (void)u; for (i = 0; i < n / 2; i++) { a[i] = (Sint16)(6000 * sin(fase)); fase += 6.2831853 * tom / 22050; if (fase > 6.2831853) fase -= 6.2831853; } }
int main(int n, char **v) {
    static const Uint32 PAL[16] = {0x000000, 0x1D2B53, 0x7E2553, 0x008751, 0xAB5236, 0x5F574F, 0xC2C3C7, 0xFFF1E8, 0xFF004D, 0xFFA300, 0xFFEC27, 0x00E436, 0x29ADFF, 0x83769C, 0xFF77A8, 0xFFCCAA};
    const char *casa = ".", *jogo = ""; char arq[600]; int i, conta = 0, ant = 0, x, y; SDL_Window *w; SDL_AudioSpec s, r; SDL_GameController *c = NULL; FILE *f; SDL_version li; Uint32 quadro = 0;
    for (i = 1; i < n - 1; i++) { if (!strcmp(v[i], "-home")) casa = v[i + 1]; if (!strcmp(v[i], "-run")) jogo = v[i + 1]; }
    if (access(jogo, R_OK)) { puts("sem cartucho"); return 3; }
    if (strstr(jogo, "cai")) { puts("vou cair"); fflush(stdout); abort(); }
    /* chamadas antigas que o Android nao deixa: partida.so tem de atender */
    snprintf(arq, sizeof arq, "%s/teste", casa); mkdir(arq, 0755); chmod(arq, 0700); if (rmdir(arq)) { perror("rmdir"); return 4; } if (time(NULL) < 1000000) return 5;
    if (SDL_Init(SDL_INIT_VIDEO | SDL_INIT_AUDIO | SDL_INIT_JOYSTICK | SDL_INIT_GAMECONTROLLER | SDL_INIT_HAPTIC | SDL_INIT_TIMER)) { printf("SDL: %s\n", SDL_GetError()); return 6; }
    SDL_GetVersion(&li); printf("SDL %d.%d.%d, %d controles\n", li.major, li.minor, li.patch, SDL_NumJoysticks()); fflush(stdout);
    w = SDL_CreateWindow("falso8", 0, 0, 128, 128, 0); if (!w) return 7;
    if (SDL_NumJoysticks() > 0) c = SDL_GameControllerOpen(0);
    SDL_zero(s); s.freq = 22050; s.format = AUDIO_S16SYS; s.channels = 1; s.samples = 1024; s.callback = som; if (SDL_OpenAudio(&s, &r)) { printf("som: %s\n", SDL_GetError()); return 8; } SDL_PauseAudio(0);
    snprintf(arq, sizeof arq, "%s/cdata", casa); mkdir(arq, 0755); snprintf(arq, sizeof arq, "%s/cdata/pc_guarda_1.p8d.txt", casa); if ((f = fopen(arq, "r"))) { unsigned a = 0; if (fscanf(f, "%4x", &a) == 1) conta = (int)a; fclose(f); }
    for (;;) {
        SDL_Event e; SDL_Surface *t = SDL_GetWindowSurface(w); int b = 0, sai = 0;
        while (SDL_PollEvent(&e)) if (e.type == SDL_QUIT) sai = 1;
        if (c) for (i = 0; i < 7; i++) { static const int q[7] = {SDL_CONTROLLER_BUTTON_DPAD_LEFT, SDL_CONTROLLER_BUTTON_DPAD_RIGHT, SDL_CONTROLLER_BUTTON_DPAD_UP, SDL_CONTROLLER_BUTTON_DPAD_DOWN, SDL_CONTROLLER_BUTTON_A, SDL_CONTROLLER_BUTTON_B, SDL_CONTROLLER_BUTTON_START}; if (SDL_GameControllerGetButton(c, q[i])) b |= 1 << i; }
        if (b && !ant) { conta++; tom = 220 + conta * 20; }
        if (sai || (b && !ant)) if ((f = fopen(arq, "w"))) { fprintf(f, "%04x0000", conta & 0xffff); for (i = 0; i < 63; i++) fprintf(f, "00000000"); fputc('\n', f); fclose(f); }
        if (sai) break;
        if (b & 64) { puts("SHUTDOWN"); return 0; }
        ant = b;
        for (y = 0; y < 128; y++) { Uint32 *l = (Uint32 *)((Uint8 *)t->pixels + y * t->pitch); for (x = 0; x < 128; x++) l[x] = y >= 100 ? PAL[x / 8] : PAL[y < 21 ? 0 : conta % 16]; }
        for (x = 0; x < 20; x++) for (y = 40; y < 60; y++) ((Uint32 *)((Uint8 *)t->pixels + y * t->pitch))[(quadro + (Uint32)x) % 128] = 0xffffff;      /* anda: da para ver se parou */
        SDL_UpdateWindowSurface(w); quadro++;
        { static Uint32 prox; Uint32 g = SDL_GetTicks(); if (!prox) prox = g; prox += 16; while (SDL_GetTicks() < prox) SDL_Delay(1); if (g > prox + 100) prox = g; }
    }
    SDL_Quit(); puts("saiu direito"); return 0;
}
