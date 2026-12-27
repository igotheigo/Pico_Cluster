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
