/* Roda um nucleo libretro (o mesmo tipo de emulador que o RomM usa na pagina). Sem nada de Android aqui dentro. */
#ifndef NUCLEO_H
#define NUCLEO_H
#include <stddef.h>
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
enum { NUC_OK = 0, NUC_SEM_BIBLIOTECA = 1, NUC_FUNCAO = 2, NUC_SEM_ARQUIVO = 3, NUC_RECUSOU = 4, NUC_MEMORIA = 5 };
enum { NUC_1555 = 0, NUC_8888 = 1, NUC_565 = 2 };

typedef struct {
    const void *dados;      /* ultimo quadro (vale ate a proxima rodada) */
    unsigned w, h; size_t passo; int formato;
    unsigned serie;         /* aumenta a cada quadro novo */
} NucQuadro;

typedef void (*NucSom)(const int16_t *amostras, size_t quadros);

int nuc_abrir(const char *so, const char *pasta_sistema, const char *pasta_saves, const char *jogo, const char *const *opcoes, int n_opcoes, NucSom som);
void nuc_fechar(void);
int nuc_aberto(void);
void nuc_rodar(int com_imagem);
int nuc_som(int n);          /* pede n amostras de som ao nucleo; 0 = este nucleo nao sabe (o som vem junto do quadro) */
void nuc_grava(void);        /* grava o save do jogo no arquivo agora */
int nuc_fim(void);           /* PICO-8 oficial: 0 = rodando; 1000 = saiu sozinho; outro = caiu */
int nuc_cpu(void);           /* PICO-8 oficial: processador gasto, em ms */
void nuc_reiniciar(void);
const NucQuadro *nuc_quadro(void);
double nuc_fps(void);
double nuc_taxa(void);
float nuc_proporcao(void);
unsigned nuc_giro(void);
const char *nuc_nome(void);
const char *nuc_versao(void);
/* controles: mascara RETRO_DEVICE_ID_JOYPAD_* por porta (0 a 3) e alavancas (-32767 a 32767) */
void nuc_botoes(int porta, unsigned mascara);
void nuc_alavancas(int porta, int ex, int ey, int dx, int dy);
void nuc_analogico(int porta, int sim);
/* savestate: os bytes do nucleo, iguais aos que a pagina guarda. Devolve bloco novo (free) */
void *nuc_salvar(size_t *tam);
int nuc_carregar(const void *dados, size_t tam);
/* save do proprio jogo; tipo 0 = save, 1 = relogio */
void *nuc_memoria(int tipo, size_t *tam);
/* quanto o som esta cheio (0 a 100), para o nucleo decidir pular imagem quando a box nao aguenta */
void nuc_folga_do_som(int ativo, unsigned cheio, int quase_vazio);
#ifdef __cplusplus
}
#endif
#endif

