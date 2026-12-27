#ifndef PC_PONTE_H
#define PC_PONTE_H
#include "SDL_stdinc.h"
#include "ponte_memoria.h"
Ponte *pc_ponte(void); Uint64 pc_desconto(void); void pc_congela(void);
void pc_imagem(const Uint32 *px, int passo, int w, int h); int pc_som_espera(void); void pc_som(const Sint16 *a, int n);
#endif
