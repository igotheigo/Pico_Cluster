"""Remendos do PicoCluster no FAKE-08 (aplicados na hora de compilar; o codigo original nao fica no repositorio).
1) Save state: na versao fixada, a chamada eris.init_persist_all() esta comentada, entao o estado do Lua nunca e salvo
   (persist_all falha ao encontrar funcoes C fora da tabela de permanentes) e "carregar estado" so volta a memoria do PICO-8.
   Religamos a chamada logo depois de carregar a BIOS Lua, antes do cartucho rodar (onde o proprio comentario diz que deve ficar).
2) Erros do persist/unpersist aparecem no log (printf) em vez de sumir.
3) pc_flush_cartdata(): grava o cartdata no arquivo AGORA (o FAKE-08 so grava ao fechar o cartucho), para o PicoCluster
   sincronizar o save com o servidor durante o jogo, como faz com o PICO-8."""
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

EXPORT void retro_cheat_reset()""")
print("remendos do PicoCluster aplicados no FAKE-08")
