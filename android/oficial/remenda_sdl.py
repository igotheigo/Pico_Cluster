"""Transforma a SDL 2.30.9 (github.com/libsdl-org/SDL, licenca zlib) na peca que liga o PICO-8 oficial ao app: os controladores "dummy" (tela e som
de mentira) passam a escrever na memoria dividida com o app, e 4 controles virtuais leem os botoes dela. Uso: python3 remenda_sdl.py PASTA_DA_SDL"""
import shutil, sys
from pathlib import Path
R = Path(sys.argv[1]); A = Path(__file__).resolve().parent


def sub(rel, *pares):
    p = R / rel; s = p.read_text()
    for a, b in pares:
        if s.count(a) != 1:
            sys.exit("remendo nao bate em %s: %r (%d)" % (rel, a[:70], s.count(a)))
        s = s.replace(a, b)
    p.write_text(s)


shutil.copy(A / "pc_ponte.c", R / "src/pc_ponte.c")
for h in ("pc_ponte.h", "ponte_memoria.h"):
    shutil.copy(A / h, R / "src" / h)
sub("src/video/dummy/SDL_nullframebuffer.c",
    ('#include "SDL_nullframebuffer_c.h"\n', '#include "SDL_nullframebuffer_c.h"\n#include "../../pc_ponte.h"\n'),
    ("    /* Send the data to the display */\n", "    /* Send the data to the display */\n    pc_imagem((const Uint32 *)surface->pixels, surface->pitch, surface->w, surface->h);\n"))
sub("src/video/dummy/SDL_nullevents.c",
    ('#include "SDL_nullevents_c.h"\n', '#include "SDL_nullevents_c.h"\n#include "../../pc_ponte.h"\n'),
    ("    /* do nothing. */\n", """    static int saiu;
    pc_congela();
    if (!saiu && pc_ponte() && atomic_load(&pc_ponte()->sair)) { saiu = 1; SDL_SendQuit(); }
"""))
sub("src/audio/dummy/SDL_dummyaudio.c",
    ('#include "SDL_dummyaudio.h"\n', """#include "SDL_dummyaudio.h"
#include "../../pc_ponte.h"

static Uint8 *pcBuf; static int pcCanais;
static void PC_WaitDevice(_THIS) { if (!pc_ponte()) SDL_Delay((_this->spec.samples * 1000) / _this->spec.freq); else pc_som_espera(); }
static Uint8 *PC_GetDeviceBuf(_THIS) { return pcBuf; }
static void PC_PlayDevice(_THIS)
{
    Sint16 *a = (Sint16 *)pcBuf; int i, n = (int)_this->spec.samples;
    if (pcCanais == 2) for (i = 0; i < n; i++) a[i] = (Sint16)((a[i * 2] + a[i * 2 + 1]) / 2);
    pc_som(a, n);
}
static void PC_CloseDevice(_THIS) { SDL_free(pcBuf); pcBuf = NULL; }
"""),
    ("    _this->hidden = (void *)0x1; /* just something non-NULL */\n", """    _this->hidden = (void *)0x1; /* just something non-NULL */
    if (!_this->iscapture) {
        _this->spec.format = AUDIO_S16LSB; if (_this->spec.channels != 2) _this->spec.channels = 1;
        pcCanais = _this->spec.channels; SDL_CalculateAudioSpec(&_this->spec);
        pcBuf = (Uint8 *)SDL_calloc(1, _this->spec.size + 16); if (!pcBuf) return SDL_OutOfMemory();
        if (pc_ponte()) atomic_store(&pc_ponte()->taxa, _this->spec.freq);
    }
"""),
    ("    impl->OpenDevice = DUMMYAUDIO_OpenDevice;\n", "    impl->OpenDevice = DUMMYAUDIO_OpenDevice;\n    impl->WaitDevice = PC_WaitDevice; impl->GetDeviceBuf = PC_GetDeviceBuf; impl->PlayDevice = PC_PlayDevice; impl->CloseDevice = PC_CloseDevice;\n"))
sub("src/joystick/virtual/SDL_virtualjoystick.c",
    ("static int VIRTUAL_JoystickInit(void)\n{\n    return 0;\n}\n", """/* 4 controles: os botoes vem da memoria dividida com o app (jogador 1 a 4) */
static void SDLCALL PC_Atualiza(void *quem)
{
    static const Uint8 qual[7] = {SDL_CONTROLLER_BUTTON_DPAD_LEFT, SDL_CONTROLLER_BUTTON_DPAD_RIGHT, SDL_CONTROLLER_BUTTON_DPAD_UP, SDL_CONTROLLER_BUTTON_DPAD_DOWN,
        SDL_CONTROLLER_BUTTON_A, SDL_CONTROLLER_BUTTON_B, SDL_CONTROLLER_BUTTON_START};
    static unsigned segura[4], desde[4];      /* o toque vale ate o jogo desenhar duas vezes, mesmo que o dedo ja tenha saido */
    int i, n = (int)(intptr_t)quem; Ponte *p = pc_ponte(); unsigned q = atomic_load(&p->quadro), novo = atomic_exchange(&p->novos[n], 0), b; joystick_hwdata *h;
    if (novo) { segura[n] |= novo; desde[n] = q; } else if (segura[n] && q - desde[n] >= 2) segura[n] = 0;
    b = atomic_load(&p->botoes[n]) | segura[n];
    for (h = g_VJoys; h; h = h->next) if (h->desc.userdata == quem) for (i = 0; i < 7; i++) h->buttons[qual[i]] = (b >> i) & 1;
}
static int VIRTUAL_JoystickInit(void)
{
    static int postos; int i;
    if (postos || !pc_ponte()) return 0;
    postos = 1;
    for (i = 0; i < 4; i++) {
        SDL_VirtualJoystickDesc d; SDL_zero(d);
        d.version = SDL_VIRTUAL_JOYSTICK_DESC_VERSION; d.type = SDL_JOYSTICK_TYPE_GAMECONTROLLER; d.naxes = SDL_CONTROLLER_AXIS_MAX; d.nbuttons = SDL_CONTROLLER_BUTTON_DPAD_RIGHT + 1;
        d.name = "PicoCluster"; d.userdata = (void *)(intptr_t)i; d.Update = PC_Atualiza;
        SDL_JoystickAttachVirtualInner(&d);
    }
    return 0;
}
"""),
    ('#include "SDL_virtualjoystick_c.h"\n', '#include "SDL_virtualjoystick_c.h"\n#include "../../pc_ponte.h"\n'))
sub("CMakeLists.txt", ('dep_option(SDL_VIRTUAL_JOYSTICK    "Enable the virtual-joystick driver" ON SDL_HIDAPI OFF)', 'set_option(SDL_VIRTUAL_JOYSTICK    "Enable the virtual-joystick driver" ON)'))
p = R / "src/timer/unix/SDL_systimer.c"; s = p.read_text()
for a in ("Uint64 SDL_GetTicks64(void)", "Uint64 SDL_GetPerformanceCounter(void)"):
    if s.count(a) != 1: sys.exit("relogio: %s" % a)
s = s.replace("Uint64 SDL_GetTicks64(void)", "static Uint64 PC_Ticks(void)").replace("Uint64 SDL_GetPerformanceCounter(void)", "static Uint64 PC_Contador(void)")
s = s.replace("#ifdef SDL_TIMER_UNIX\n", '#ifdef SDL_TIMER_UNIX\n#include "../../pc_ponte.h"\n', 1)
i = s.rindex("#endif /* SDL_TIMER_UNIX */")
s = s[:i] + """/* o tempo parado no menu Home nao conta para o jogo */
Uint64 SDL_GetTicks64(void) { return PC_Ticks() - pc_desconto() / 1000000; }
Uint64 SDL_GetPerformanceCounter(void) { return PC_Contador() - (Uint64)((double)pc_desconto() * ((double)SDL_GetPerformanceFrequency() / 1e9)); }

""" + s[i:]
p.write_text(s)
print("SDL remendada")
