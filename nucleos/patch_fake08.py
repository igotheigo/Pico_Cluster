"""Remendos do PicoCluster no FAKE-08 (aplicados na hora de compilar; o codigo original nao fica no repositorio).
1) Save state: na versao fixada, a chamada eris.init_persist_all() esta comentada, entao o estado do Lua nunca e salvo
   (persist_all falha ao encontrar funcoes C fora da tabela de permanentes) e "carregar estado" so volta a memoria do PICO-8.
   Religamos a chamada logo depois de carregar a BIOS Lua, antes do cartucho rodar (onde o proprio comentario diz que deve ficar).
2) Erros do persist/unpersist aparecem no log (printf) em vez de sumir.
3) pc_flush_cartdata(): grava o cartdata no arquivo AGORA (o FAKE-08 so grava ao fechar o cartucho), para o PicoCluster
   sincronizar o save com o servidor durante o jogo, como faz com o PICO-8.
4) pc_som_separado(1) e pc_som(n): o som sai quando quem toca pede, sem depender da velocidade do jogo. Antes ele vinha preso
   a cada quadro: se o aparelho e fraco e o jogo roda devagar, faltava som e a musica picotava (Mi Box S, 26/12)."""
import sys
from pathlib import Path

root = Path(sys.argv[1])


def sub(rel, old, new, count=1):
    p = root / rel
    s = p.read_text()
    if s.count(old) != count:
        sys.exit("remendo nao bate em %s: %r" % (rel, old[:60]))
    p.write_text(s.replace(old, new))


sub("source/vm.cpp", """    // lua_getglobal(luaState, "eris");
	// lua_getfield(luaState, -1, "init_persist_all");

    // if (lua_pcall(luaState, 0, 0, 0)){
    //     Logger_Write("Error setting up lua persistence: %s\\n", lua_tostring(luaState, -1));
    //     lua_pop(luaState, 1);
    //     return false;
    // }

    // //pop the eris.init_persist_all fuction off the stack now that we're done with it
    // lua_pop(luaState, 1);""", """    lua_getglobal(luaState, "eris");
    lua_getfield(luaState, -1, "init_persist_all");

    if (lua_pcall(luaState, 0, 0, 0)){
        printf("Error setting up lua persistence: %s\\n", lua_tostring(luaState, -1));
        lua_pop(luaState, 2);
        return false;
    }

    lua_pop(luaState, 1);""")
sub("source/vm.cpp", """	if (lua_pcall(_luaState, 0, 1, 0) != 0) {
		std::string e = lua_tostring(_luaState, -1);
		lua_pop(_luaState, 1);
		return 0;
	}""", """	if (lua_pcall(_luaState, 0, 1, 0) != 0) {
		std::string e = lua_tostring(_luaState, -1);
		printf("pc: persist_all falhou: %s\\n", e.c_str());
		lua_pop(_luaState, 2);
		return 0;
	}""")
sub("source/vm.cpp", """	if (lua_pcall(_luaState, 1, 0, 0) != 0) {
		std::string e = lua_tostring(_luaState, -1);
		lua_pop(_luaState, 1);
		return;
	}""", """	if (lua_pcall(_luaState, 1, 0, 0) != 0) {
		std::string e = lua_tostring(_luaState, -1);
		printf("pc: restore_all falhou: %s\\n", e.c_str());
		lua_pop(_luaState, 2);
		return;
	}""")
# 7) memcpy do PICO-8 aceita areas que se sobrepoem (e' assim que os jogos rolam a tela); o memcpy do C nao: usa memmove
sub("source/vm.cpp", """    memcpy(&_memory->data[destaddr], &_memory->data[sourceaddr], len);
}""", """    memmove(&_memory->data[destaddr], &_memory->data[sourceaddr], len);
}""")
# 6) ler um campo que chama uma funcao (__index) pode mudar a pilha do Lua de lugar; o codigo seguinte usava o endereco velho
#    (heap-use-after-free em lvm.c, visto com AddressSanitizer no meio do jogo). O endereco e' calculado de novo.
sub("libs/z8lua/lvm.c", """        Protect(luaV_gettable(L, cl->upvals[b]->v, RKC(i), ra));
""", """        Protect(luaV_gettable(L, cl->upvals[b]->v, RKC(i), ra));
        ra = RA(i);
""")
sub("libs/z8lua/lvm.c", """        Protect(luaV_gettable(L, RB(i), RKC(i), ra));
""", """        Protect(luaV_gettable(L, RB(i), RKC(i), ra));
        ra = RA(i);
""")
# 8) a parte que executa os jogos (luaV_execute) era compilada SEM otimizacao, porque com ela o "for" errava ao passar de 32767
#    (a conta que da a volta e' indefinida em C). Compilando com -fwrapv a volta e' definida: da para otimizar. Conferido com 14
#    cartuchos, 1500 quadros identicos, e com um teste so de lacos nos limites. Quem compila TEM de usar -fwrapv.
sub("libs/z8lua/lvm.c", "[[clang::optnone]]\nvoid luaV_execute", "void luaV_execute")
# 9) campo vazio com nome de funcao do PICO-8 (obj.t, obj.del, obj.map...) devolvia a FUNCAO em vez de nil, e o jogo quebrava
#    (Slimeclimb: "attempt to perform arithmetic on field 't' (a function value)"). Essa ajuda so vale para nomes soltos dentro de
#    um _ENV trocado (for _ENV in all(objs) do circ() end), que e' para o que o FAKE-08 a criou: confere se a tabela e' o _ENV.
sub("libs/z8lua/lvm.c", """        if (ttisnil(ra) && ttisstring(RKC(i))) {""", """        if (ttisnil(ra) && ttisstring(RKC(i)) && cl->p->upvalues[b].name && strcmp(getstr(cl->p->upvalues[b].name), "_ENV") == 0) {""")
sub("libs/z8lua/lvm.c", """        if (ttisnil(ra) && ttisstring(RKC(i)) && ttistable(RB(i))) {
          Table *reg = hvalue(&G(L)->l_registry);
          TString *sandboxKey = luaS_newliteral(L, "__PICO8_SANDBOX");
          const TValue *sandbox = luaH_getstr(reg, sandboxKey);
          if (ttistable(sandbox)) {
            const TValue *sandboxRes = luaH_get(hvalue(sandbox), RKC(i));
            if (!ttisnil(sandboxRes)) {""", """        if (ttisnil(ra) && ttisstring(RKC(i)) && !ISK(GETARG_B(i)) && ttistable(RB(i))) {
          Table *reg = hvalue(&G(L)->l_registry);
          TString *sandboxKey = luaS_newliteral(L, "__PICO8_SANDBOX");
          const TValue *sandbox = luaH_getstr(reg, sandboxKey);
          if (ttistable(sandbox)) {
            const TValue *sandboxRes = luaH_get(hvalue(sandbox), RKC(i));
            const char *pcNome = ttisnil(sandboxRes) ? NULL : luaF_getlocalname(cl->p, GETARG_B(i) + 1, pcRel(ci->u.l.savedpc, cl->p));
            if (pcNome && strcmp(pcNome, "_ENV") == 0) {""")
# 10) som mais leve, com o MESMO resultado (amostra por amostra; conferido com 14 cartuchos). Fazer o som custava mais que o jogo
#     em varios cartuchos: por amostra e por canal eram contas de exp2, fmod e divisao em double, 32 notas relidas para achar a
#     ultima, e canal calado passava por tudo. Agora: tabelas, parte fracionaria direta, para na primeira nota e pula canal calado.
sub("source/synth.cpp", """// Simple random function""", """// fmod(x, 1) e fmod(x, 2) exatos e sem chamada de biblioteca (fora da faixa cai no fmod de verdade)
static inline float frac1(float x) { return x >= 0.f && x < 8388608.f ? x - (float)(int32_t)x : std::fmod(x, 1.f); }
static inline float frac2(float x) { return x >= 0.f && x < 8388608.f ? x - 2.f * (float)(int32_t)(x * 0.5f) : std::fmod(x, 2.f); }

// Simple random function""")
sub("source/synth.cpp", "fmod(advance, 1.f)", "frac1(advance)")
sub("source/synth.cpp", "fmod(advance, 2.f)", "frac2(advance)")
sub("source/synth.cpp", "fmod(advance * 109.f/110.f, 1.f)", "frac1(advance * 109.f/110.f)")
sub("source/synth.cpp", "fmod(advance * 2.0f + 0.5f, 1.f)", "frac1(advance * 2.0f + 0.5f)")
sub("source/synth.cpp", "fmod(advance * 4.0f, 1.f)", "frac1(advance * 4.0f)")
sub("source/Audio.cpp", """int16_t Audio::getCurrentSfxId(int channel){""", """// tabelas: a frequencia de cada nota (64), o volume (8) e o avanco por velocidade (1 a 255), com as mesmas contas de antes
struct TabelasDoSom {
    float freq[64], vol[8]; double avanco[256];
    TabelasDoSom() {
        for (int k = 0; k < 64; k++) freq[k] = key_to_freq((float)k);
        for (int v = 0; v < 8; v++) vol[v] = v / 7.f;
        avanco[0] = 0;
        for (int s = 1; s < 256; s++) avanco[s] = 22050.0 / (183.0 * s);
    }
};
static const TabelasDoSom tabSom;
static inline float fracF(double x) { return (float)(x >= 0 && x < 1e9 ? x - (double)(int32_t)x : std::fmod(x, 1.0)); }

int16_t Audio::getCurrentSfxId(int channel){""")
sub("source/Audio.cpp", "    double const offset_per_second = 22050.0 / (183.0 * speed);\n", "    double const offset_per_second = tabSom.avanco[speed & 255];\n")
sub("source/Audio.cpp", """        if (!is_music)
        {
            int last_note = 0;
            for (int n = 0; n < 32; ++n)
            {
                if (sfx_data.notes[n].getVolume() > 0)
                {
                    last_note = std::min(32, n + 1);
                }
            }
            end_time = std::min(end_time, float(last_note));
        }""", """        if (!is_music)
        {
            // acabou quando nao sobra nota com volume daqui para a frente: quase sempre a primeira olhada ja responde
            int n = next_time < 32 ? (next_time > 0 ? (int)next_time : 0) : 32;
            while (n < 32 && sfx_data.notes[n].getVolume() == 0) ++n;
            if (n >= 32) end_time = std::min(end_time, 0.f);
        }""")
sub("source/Audio.cpp", """        int const note_id = (int)floor(offset);
        int const next_note_id = (int)floor(next_offset);
""", """        int const note_id = (int)offset;          // offset nunca e' negativo: truncar e' o mesmo que floor
        int const next_note_id = (int)next_offset;
""")
sub("source/Audio.cpp", """        float volume = sfx_data.notes[note_id].getVolume() / 7.f;
        float freq = key_to_freq(key) * freq_factor;
""", """        float volume = tabSom.vol[sfx_data.notes[note_id].getVolume()];
        float freq = tabSom.freq[key] * freq_factor;
""")
sub("source/Audio.cpp", "                float t = (float)fmod(offset, 1.0);\n", "                float t = fracF(offset);\n")
sub("source/Audio.cpp", "lerp(key_to_freq((float)cur_sfx.prev_key), freq, t)", "lerp(cur_sfx.prev_key < 64 ? tabSom.freq[cur_sfx.prev_key] : key_to_freq((float)cur_sfx.prev_key), freq, t)")
sub("source/Audio.cpp", "1.f - (float)fmod(offset, 1.0)", "1.f - fracF(offset)", 2)
sub("source/Audio.cpp", "volume *= (float)fmod(offset, 1.0)", "volume *= fracF(offset)")
sub("source/Audio.cpp", "freq = key_to_freq(sfx_data.notes[arp_note].getKey());", "freq = tabSom.freq[sfx_data.notes[arp_note].getKey()];")
sub("source/Audio.cpp", """            z8::synth_param& last_synth = channel_state.last_synth;
            z8::synth_param new_synth;
            new_synth.phi = last_synth.phi;
            new_synth.last_advance = last_synth.last_advance;
            new_synth.last_sample = last_synth.last_sample;
            float value = 0.0f;

            if (!is_pause)
            {
                double main_sfx_base_offset = channel_state.main_sfx.offset;
                bool half_rate = _memory->hwState.half_rate & (1 << (chan + 4));
                // update main sfx""", """            z8::synth_param& last_synth = channel_state.last_synth;

            // canal calado, sem resto de eco nem de filtro: so anda o eco (com zeros) e passa para o proximo
            if ((is_pause || channel_state.main_sfx.sfx == -1) && last_synth.volume == 0.0f && last_synth.freq == 0.0f
                && last_synth.instrument == 0 && last_synth.filters == 0 && !(channel_state.fade > 0.0f)
                && !((_memory->hwState.reverb | _memory->hwState.lowpass) & (0x11 << chan))
                && quieto(channel_state.damp1) && quieto(channel_state.damp2))
            {
                channel_state.reverb_2[channel_state.reverb_index % 366] = 0.0f;
                channel_state.reverb_4[channel_state.reverb_index % 732] = 0.0f;
                ++channel_state.reverb_index;
                continue;
            }

            z8::synth_param new_synth;
            new_synth.phi = last_synth.phi;
            new_synth.last_advance = last_synth.last_advance;
            new_synth.last_sample = last_synth.last_sample;
            float value = 0.0f;

            if (!is_pause)
            {
                double main_sfx_base_offset = channel_state.main_sfx.offset;
                bool half_rate = _memory->hwState.half_rate & (1 << (chan + 4));
                // update main sfx""")
sub("source/Audio.cpp", """void Audio::FillAudioBuffer(void *audioBuffer, size_t offset, size_t size){""", """// o filtro ainda guarda algum resto que se ouca? (abaixo disto nao muda nenhuma amostra; vira zero e para de custar)
static inline bool quieto(z8::filter& f)
{
    if (f.linput == 0 && f.llinput == 0 && f.loutput == 0 && f.lloutput == 0) return true;
    if (std::fabs(f.linput) > 1e-12f || std::fabs(f.llinput) > 1e-12f || std::fabs(f.loutput) > 1e-12f || std::fabs(f.lloutput) > 1e-12f) return false;
    f.linput = f.llinput = f.loutput = f.lloutput = 0;
    return true;
}

void Audio::FillAudioBuffer(void *audioBuffer, size_t offset, size_t size){""")
# 11) desenho mais leve, com a MESMA imagem: ler e escrever um pontinho deixa de ser chamada de funcao; letra comum (sem largura ou
#     altura dobrada) pula o ponto vazio sem dividir; e a imagem pronta sai de dois em dois pontos quando nao ha corte nem esticado.
sub("source/nibblehelpers.h", """void setPixelNibble(const int x, const int y, uint8_t value, uint8_t* targetBuffer);

uint8_t getPixelNibble(const int x, const int y, const uint8_t* targetBuffer);""", """static inline void setPixelNibble(const int x, const int y, uint8_t value, uint8_t* targetBuffer) {
	uint8_t &b = targetBuffer[COMBINED_IDX(x, y)];
	b = (x & 1) ? (uint8_t)((b & 0x0f) | (value << 4 & 0xf0)) : (uint8_t)((b & 0xf0) | (value & 0x0f));
}

static inline uint8_t getPixelNibble(const int x, const int y, const uint8_t* targetBuffer) {
	return (x & 1) ? targetBuffer[COMBINED_IDX(x, y)] >> 4 : targetBuffer[COMBINED_IDX(x, y)] & 0x0f;
}""")
sub("source/nibblehelpers.cpp", """void setPixelNibble(const int x, const int y, uint8_t value, uint8_t* targetBuffer) {""", """#if 0
void setPixelNibble(const int x, const int y, uint8_t value, uint8_t* targetBuffer) {""")
p = root / "source/nibblehelpers.cpp"
p.write_text(p.read_text() + "\n#endif\n")
sub("source/graphics.cpp", """	const int maxFontDataRows = 8;
	
""", """	const int maxFontDataRows = 8;

	if (wFactor == 1 && hFactor == 1 && !invertColors && !solidBg) {
		for (int fontRow = 0; fontRow < charHeight && fontRow < 8; fontRow++) {
			uint8_t linha = chBytes[fontRow];
			for (int fontCol = 0; linha && fontCol < charWidth; fontCol++, linha >>= 1) {
				if ((linha & 1) && isWithinClip(x + fontCol, y + fontRow))
					setPixelNibble(x + fontCol, y + fontRow, fgColor, screenBuffer);
			}
		}
		return std::tuple<int, int>(extraCharWidth, extraCharHeight);
	}
	
""")
sub("platform/libretro/libretro.cpp", """    else {
        for(unsigned scry = 0; scry < height; scry++) {""", """    else {
        if (width == 128 && height == 128 && drawModeScaleX == 1 && drawModeScaleY == 1) {
            uint16_t cor[16];
            for (int c = 0; c < 16; c++) cor[c] = _rgb565Colors[screenPaletteMap[c] & 0x8f];
            uint16_t* sai = screenBuffer;
            for (int i = 0; i < 128 * 64; i++, sai += 2) { uint8_t b = picoFb[i]; sai[0] = cor[b & 15]; sai[1] = cor[b >> 4]; }
        }
        else for(unsigned scry = 0; scry < height; scry++) {""")
# 12) figuras (spr e map) mais leves, com a MESMA imagem: sem mascara de cores e sem canto quebrado, copia direto linha a linha; e o
#     map nem chama a copia para o que cai fora da tela. O resto continua no caminho antigo.
sub("source/graphics.cpp", """	uint8_t lastScreenBuffByte = 0;
	int lastScreenBuffIdx = -1;

	bool startWithHalf = false;
	//starting with odd pixel""", """	if (scr_w <= 0 || scr_h <= 0) return;
	if (hwState.colorBitmask == 0xff && spritebuffer != screenBuffer
		&& scr_x >= 0 && scr_x + scr_w <= 128 && scr_y >= 0 && scr_y + scr_h <= 128 && spr_x >= 0 && spr_y >= 0
		&& spr_y + (flip_y ? spr_h : scr_h) <= 128 && (!flip_y || spr_h >= scr_h)
		&& (flip_x ? !((spr_x | spr_w | scr_w) & 1) && spr_w >= scr_w && spr_x + spr_w <= 128 : spr_x + scr_w <= 128)) {
		const uint8_t *pal = drawState.drawPaletteMap;
		const bool zeroVazio = pal[0] >> 4;
		for (int y = 0; y < scr_h; y++) {
			const uint8_t *de = spritebuffer + ((spr_y + (flip_y ? spr_h - 1 - y : y)) << 6);
			uint8_t *para = screenBuffer + ((scr_y + y) << 6);
			int sx = flip_x ? spr_x + spr_w - 1 : spr_x;
			const int passo = flip_x ? -1 : 1;
			for (int x = 0; x < scr_w; x++, sx += passo) {
				const uint8_t dois = de[sx >> 1];
				if (dois == 0 && zeroVazio) {                       // dois pontos vazios de uma vez
					if ((sx & 1) == (flip_x ? 1 : 0)) { x++; sx += passo; }
					continue;
				}
				const uint8_t c = pal[(sx & 1) ? dois >> 4 : dois & 0x0f];
				if (c >> 4) continue;
				const int dx = scr_x + x;
				uint8_t &b = para[dx >> 1];
				b = (dx & 1) ? (uint8_t)((b & 0x0f) | (c << 4)) : (uint8_t)((b & 0xf0) | c);
			}
		}
		return;
	}
	uint8_t lastScreenBuffByte = 0;
	int lastScreenBuffIdx = -1;

	bool startWithHalf = false;
	//starting with odd pixel""")
sub("source/graphics.cpp", """	for (int y = 0; y < celh; y++) {
		for (int x = 0; x < celw; x++) {
			uint8_t cell = mget(celx + x, cely + y);""", """	const drawState_t &ds = _memory->drawState;
	for (int y = 0; y < celh; y++) {
		const int ty = sy + y * 8 - ds.camera_y;
		if (ty >= ds.clip_ye || ty + 8 <= ds.clip_yb) continue;
		for (int x = 0; x < celw; x++) {
			const int tx = sx + x * 8 - ds.camera_x;
			if (tx >= ds.clip_xe || tx + 8 <= ds.clip_xb) continue;
			uint8_t cell = mget(celx + x, cely + y);""")
# 13) jogo com argumento fora do normal nao pode derrubar o emulador (no navegador a pagina se protege; no app nativo o app fecharia).
#     Achados com AddressSanitizer e cartuchos sorteados (nucleos/sorteio.py):
#     a memoria do PICO-8 ganha uma folga de 64 KB antes e depois (poke no ultimo endereco, tela apontada para o fim...);
sub("platform/libretro/libretro.cpp", "	_memory = new PicoRam();\n", """	alignas(16) static uint8_t pcFolga[0x10000 * 3 + 64];      // zeros | PicoRam | zeros
	memset(pcFolga, 0, sizeof(pcFolga));
	_memory = new (pcFolga + 0x10000) PicoRam();
""")
sub("source/vm.cpp", """        if (_memory != nullptr) {
            delete _memory;
        }""", """        // a memoria agora e' fixa (libretro.cpp): nao e' do new, nao pode ir para o delete""")
sub("platform/libretro/libretro.cpp", "#include \"../../source/Audio.h\"\n", "#include \"../../source/Audio.h\"\n#include <new>\n#include <cstring>\n")
#     sspr com origem fora da folha de figuras: ponto vazio, como ja era do lado direito e embaixo;
sub("source/graphics.cpp", "			if (sprY > 127) {", "			if (sprY > 127 || sprY < 0) {", 2)
sub("source/graphics.cpp", "					if (shiftedPixIndex > 127) {", "					if (shiftedPixIndex > 127 || shiftedPixIndex < 0) {", 4)
#     sin(0.25), cos(0) e vizinhos liam UM valor depois do fim da tabela (o certo ali e' 0: seno exato de 1);
sub("libs/z8lua/lpico8lib.c", "lua_Number::frombits((a >> 2 << 4) + sintable[a >> 2])", "lua_Number::frombits((a >> 2 << 4) + ((a >> 2) < 4096 ? sintable[a >> 2] : 0))")
#     sfx em canal que nao existe;
sub("source/Audio.cpp", "channel < -2 || channel > 4 ||", "channel < -2 || channel > 3 ||")
#     reload alem do fim do cartucho;
sub("source/vm.cpp", "    memcpy(&_memory->data[destaddr], &cart->CartRom.data[sourceaddr], len);\n", """    if (sourceaddr < 0 || sourceaddr >= (int)sizeof(CartRomData)) return;
    if (len > (int)sizeof(CartRomData) - sourceaddr) len = (int)sizeof(CartRomData) - sourceaddr;
    if (destaddr < 0 || destaddr >= (int)sizeof(PicoRam)) return;
    if (len > (int)sizeof(PicoRam) - destaddr) len = (int)sizeof(PicoRam) - destaddr;
    memcpy(&_memory->data[destaddr], &cart->CartRom.data[sourceaddr], len);
""")
#     print: codigo de controle cortado no fim do texto, texto de musica (\\a) com mais de 32 letras (passava por cima de outras variaveis),
#     tabulacao de tamanho zero, e rolar a tela apagando memoria depois dela.
sub("source/printHelper.cpp", "    int length = str.length();\n", "    int length = str.length();\n    str.append(40, '\\0');      // os codigos de controle leem as letras seguintes sem conferir se o texto acabou\n")
sub("source/printHelper.cpp", "audioStrBytes[audioStrIdx++] = nextChar;", "audioStrBytes[audioStrIdx++ & 31] = nextChar;")
sub("source/printHelper.cpp", "while (x % (tabStopWidth*4) > 0) {", "while (tabStopWidth > 0 && x % (tabStopWidth*4) > 0) {")
sub("source/printHelper.cpp", "for(size_t i = 0; i < size; i++) {", "for(size_t i = 0; i < size && i < binStr.size() && addr + i < 0x10000; i++) {", 2)
sub("source/printHelper.cpp", "                int size = length - n;\n", "                int size = std::max(0, length - (int)n);\n")
sub("source/printHelper.cpp", "            startY * 64);", "            std::min(startY, 7) * 64);", 2)
sub("source/printHelper.cpp", "#include <string>\n", "#include <string>\n#include <algorithm>\n")
#     btnp com o intervalo de repeticao trocado pelo atraso (poke(0x5f5d, n) sozinho dividia por zero).
sub("source/Input.cpp", """        ? 4 
        : _memory->hwState.btnpRepeatDelay;""", """        ? 4 
        : _memory->hwState.btnpRepeatInterval;""")
# 14) poke2/poke4 com varios valores gravavam um por cima do outro (andavam 1 byte por valor, nao 2 ou 4); peek2/peek4 ignoravam
#     a quantidade (peek4(e, 8) devolvia so o primeiro). Como no PICO-8.
sub("source/picoluaapi.cpp", "_vmForLuaApi->vm_poke2(dest + i, (int16_t)val);", "_vmForLuaApi->vm_poke2(dest + i * 2, (int16_t)val);")
sub("source/picoluaapi.cpp", "_vmForLuaApi->vm_poke4(dest + i, val);", "_vmForLuaApi->vm_poke4(dest + i * 4, val);")
for tam, tipo, poe in ((2, "int16_t", "integer"), (4, "fix32", "number")):
    sub("source/picoluaapi.cpp", """    %s val = _vmForLuaApi->vm_peek%d(addr);

    lua_push%s(L, val);

    return 1;""" % (tipo, tam, poe), """    int quantos = lua_gettop(L) > 1 ? (int)lua_tonumber(L, 2) : 1;
    if (quantos < 1) quantos = 1;
    if (quantos > 8192) quantos = 8192;
    lua_checkstack(L, quantos);
    for (int i = 0; i < quantos; i++) {
        %s val = _vmForLuaApi->vm_peek%d(addr + i * %d);
        lua_push%s(L, val);
    }

    return quantos;""" % (tipo, tam, tam, poe))
# 5) carregar estado: a limpeza de memoria do Lua (GC) rodava no meio e apagava funcoes que ainda estavam sendo montadas
#    (heap-use-after-free em eris.c u_proto, visto com AddressSanitizer): travava ou derrubava a pagina, ao acaso. Fica parada ali.
sub("source/vm.cpp", """void Vm::deserializeLuaState(const char* src, size_t len) {
    lua_getglobal(_luaState, "eris");""", """void Vm::deserializeLuaState(const char* src, size_t len) {
    struct SemGC { lua_State* L; SemGC(lua_State* l) : L(l) { lua_gc(L, LUA_GCCOLLECT, 0); lua_gc(L, LUA_GCSTOP, 0); } ~SemGC() { lua_gc(L, LUA_GCRESTART, 0); } } semGC(_luaState);
    lua_getglobal(_luaState, "eris");""")
sub("source/vm.cpp", """size_t Vm::serializeLuaState(char* dest) {""", """void Vm::pcFlushCartData() {
    if (_currentCartdataKey.length() > 0) {
        _host->saveCartData(_currentCartdataKey, getSerializedCartData());
    }
}

size_t Vm::serializeLuaState(char* dest) {""")
sub("source/vm.h", """    size_t serializeLuaState(char* dest);""", """    size_t serializeLuaState(char* dest);
    void pcFlushCartData();""")
sub("platform/libretro/libretro.cpp", """EXPORT void retro_cheat_reset()""", """EXPORT void pc_flush_cartdata()
{
    if (_vm) _vm->pcFlushCartData();
}

/* som separado do jogo: com pc_som_separado(1) o retro_run nao gera som; quem toca pede com pc_som(n) quantas amostras quer */
EXPORT void pc_som_separado(int on) { pcSomFora = on != 0; }
EXPORT void pc_som(int n)
{
    while (_audio && n > 0) {
        int k = n < SAMPLESPERFRAME ? n : SAMPLESPERFRAME;
        _audio->FillAudioBuffer(&audioBuffer, 0, k);
        audio_batch_cb(audioBuffer, k);
        n -= k;
    }
}

EXPORT void retro_cheat_reset()""")
sub("platform/libretro/libretro.cpp", """    if (frame % 2 == 0) {
        _audio->FillAudioBuffer""", """    if (frame % 2 == 0 && !pcSomFora) {
        _audio->FillAudioBuffer""")
sub("platform/libretro/libretro.cpp", """Host* _host;
""", """Host* _host;
static bool pcSomFora = false;
""")
print("remendos do PicoCluster aplicados no FAKE-08")
