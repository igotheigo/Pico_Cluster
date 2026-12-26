"""Remendos no Retro8 (GPLv3, github.com/libretro/retro8) para rodar no PicoCluster. Uso: python3 patch_retro8.py <pasta do retro8>
1) time()/t(): o nucleo libretro devolvia sempre 0 (jogos que animam por tempo ficavam parados): agora conta pelo quadro (60/s).
2) cartdata()/dget()/dset(): eram de mentira (nao guardavam nada e cortavam a fracao). Agora guardam como o PICO-8 (numero 16.16
   no 0x5e00) e gravam em /user_data/cdata/<id>.p8d.txt no mesmo formato do PICO-8 e do FAKE-08 (8 linhas de 64 hex).
3) pc_flush_cartdata(): o PicoCluster chama a cada 3 s para o save ir para o IndexedDB (e dali para o servidor).
4) a 7) mais abaixo: som separado do jogo, formatos de .p8.png e nomes com simbolos do PICO-8."""
import sys
from pathlib import Path

root = Path(sys.argv[1])


def patch(rel, old, new):
    p = root / rel
    s = p.read_text()
    if s.count(old) != 1:
        raise SystemExit("remendo nao bate em %s: %r" % (rel, old[:60]))
    p.write_text(s.replace(old, new))


patch("src/libretro/libretro.cpp", "uint32_t Platform::getTicks() { return 0; }",
      "uint32_t Platform::getTicks() { return (uint32_t)((uint64_t)env.frameCounter * 1000 / 60); }   // PicoCluster: tempo do jogo")

patch("src/vm/lua_bridge.cpp", """  int cartdata(lua_State* L)
  {
    //TODO: implement
    return 0;
  }

  int dset(lua_State* L)
  {
    index_t idx = lua_tonumber(L, 1);
    integral_t value = lua_tonumber(L, 2);

    *machine->memory().cartData(idx) = value;
    return 0;
  }

  int dget(lua_State* L)
  {
    index_t idx = lua_tonumber(L, 1);

    lua_pushnumber(L, *machine->memory().cartData(idx));

    return 1;
  }""", """  /* PicoCluster: cartdata de verdade (formato do PICO-8/FAKE-08) */
  static char pc_cart_path[200] = { 0 };
  static bool pc_cart_dirty = false;

  int cartdata(lua_State* L)
  {
    const char* id = lua_tostring(L, 1);
    if (!id || pc_cart_path[0]) { lua_pushboolean(L, 0); return 1; }
    char safe[80]; size_t n = 0;
    for (const char* c = id; *c && n < sizeof(safe) - 1; ++c)
      safe[n++] = ((*c >= 'a' && *c <= 'z') || (*c >= 'A' && *c <= 'Z') || (*c >= '0' && *c <= '9') || *c == '_' || *c == '-') ? *c : '_';
    safe[n] = 0;
    mkdir("/user_data/cdata", 0777);
    snprintf(pc_cart_path, sizeof(pc_cart_path), "/user_data/cdata/%s.p8d.txt", safe);
    FILE* f = fopen(pc_cart_path, "rb");
    if (!f) { lua_pushboolean(L, 0); return 1; }
    uint32_t word = 0; int digits = 0, k = 0, ch;
    while ((ch = fgetc(f)) != EOF && k < 64)
    {
      int v = (ch >= '0' && ch <= '9') ? ch - '0' : (ch >= 'a' && ch <= 'f') ? ch - 'a' + 10 : (ch >= 'A' && ch <= 'F') ? ch - 'A' + 10 : -1;
      if (v < 0) continue;
      word = (word << 4) | (uint32_t)v;
      if (++digits == 8) { *machine->memory().cartData(k++) = (integral_t)word; word = 0; digits = 0; }
    }
    fclose(f);
    lua_pushboolean(L, 1);
    return 1;
  }

  int dset(lua_State* L)
  {
    index_t idx = lua_tonumber(L, 1);
    double value = lua_tonumber(L, 2);
    if (idx >= 64) return 0;
    *machine->memory().cartData(idx) = (integral_t)(int64_t)(value * 65536.0);
    pc_cart_dirty = true;
    return 0;
  }

  int dget(lua_State* L)
  {
    index_t idx = lua_tonumber(L, 1);
    if (idx >= 64) { lua_pushnumber(L, 0); return 1; }
    integral_t raw = *machine->memory().cartData(idx);
    if ((raw & 0xffff) == 0) lua_pushinteger(L, raw >> 16);   // inteiro aparece como "2", igual ao PICO-8 (nao "2.0")
    else lua_pushnumber(L, raw / 65536.0);
    return 1;
  }
}

extern "C" void pc_flush_cartdata(void)
{
  using namespace platform;
  if (!pc_cart_dirty || !pc_cart_path[0] || !machine) return;
  FILE* f = fopen(pc_cart_path, "wb");
  if (!f) return;
  for (int i = 0; i < 64; i++)
  {
    fprintf(f, "%08x", (unsigned)*machine->memory().cartData(i));
    if (i % 8 == 7) fputc('\\n', f);
  }
  fclose(f);
  pc_cart_dirty = false;
}

namespace platform
{""")

patch("src/vm/lua_bridge.cpp", '#include "lua_bridge.h"\n', '#include "lua_bridge.h"\n#include <cstdio>\n#include <sys/stat.h>   // PicoCluster: mkdir da pasta cdata\n')
# 4) cartucho .p8.png antigo com o codigo em texto puro (sem ":c:" nem "pxa"): o PICO-8 aceita; o Retro8 fechava com assert
patch("src/io/stegano.cpp", """  else if (magic == expected2)
    load20(data, m);
  else
    assert(false);""", """  else if (magic == expected2)
    load20(data, m);
  else
  {
    std::string code;   // PicoCluster: codigo sem compressao (formato legado)
    for (size_t i = RAW_DATA_LENGTH; i < RAW_DATA_LENGTH + 0x3d00 && i < data.length; ++i)
    {
      uint8_t v = assembleByte(d[i]);
      if (!v) break;
      code += (char)v;
    }
    m.code().initFromSource(code);
  }""")
# 5) formato ":c:": o tamanho do cabecalho e o do codigo JA descomprimido; o Retro8 o usava como tamanho comprimido
#    (cortava o codigo quando o comprimido era maior que o original)
patch("src/io/stegano.cpp", """  for (size_t i = 0; i < compressedLength; ++i)
  {
    uint8_t v = assembleByte(d[o + i]);""", """  for (size_t i = 0; code.length() < compressedLength && o + i < data.length; ++i)   // PicoCluster: ate completar o codigo
  {
    uint8_t v = assembleByte(d[o + i]);""")

# 6) nomes com simbolos do PICO-8 (P8SCII 0x80-0xff, ex.: "p1➡️" ou "█"): o PICO-8 aceita; o Lua do Retro8 dava erro de
#    sintaxe e o jogo nem comecava (quase todo cartucho novo usa). As setas/botoes sozinhos continuam virando 0..5.
patch("src/lua/llex.c", """        if (lislalpha(ls->current)) {  /* identifier or reserved word? */
          TString *ts;
          do {
            save_and_next(ls);
          } while (lislalnum(ls->current));""", """        if (lislalpha(ls->current) || ls->current >= 0x80) {  /* identifier or reserved word? (PicoCluster: simbolos P8SCII valem) */
          TString *ts;
          do {
            save_and_next(ls);
          } while (lislalnum(ls->current) || ls->current >= 0x80);""")

# 7) erro no codigo do cartucho: o Retro8 parava esperando uma tecla (getchar) - no navegador isso abria a caixa "Input".
#    Agora so registra; o PicoCluster mostra um aviso claro no lugar do jogo.
patch("src/vm/lua_bridge.cpp", """      std::cout << message << std::endl;
    }
  }
  getchar();
}""", """      std::cout << message << std::endl;
    }
  }
}""")

print("remendos do retro8 aplicados")

# 7) som separado do jogo (igual ao FAKE-08): pc_som_separado(1) tira o som do retro_run e pc_som(n) gera n amostras na hora
patch("src/libretro/libretro.cpp", """#if SOUND_ENABLED
    machine->sound().renderSounds(audioBuffer, SAMPLES_PER_FRAME);""", """#if SOUND_ENABLED
    if (!pcSomFora) {
    machine->sound().renderSounds(audioBuffer, SAMPLES_PER_FRAME);""")
patch("src/libretro/libretro.cpp", """    env.audioBatch(audioBuffer2, SAMPLES_PER_FRAME);
#else""", """    env.audioBatch(audioBuffer2, SAMPLES_PER_FRAME);
    }
#else""")
patch("src/libretro/libretro.cpp", """  void retro_run()
  {""", """  static bool pcSomFora = false;
  void pc_som_separado(int on) { pcSomFora = on != 0; }
  void pc_som(int n)
  {
    auto* dois = audioBuffer + SAMPLE_RATE;
    while (machine && n > 0)
    {
      int k = n < SAMPLES_PER_FRAME ? n : SAMPLES_PER_FRAME;
      machine->sound().renderSounds(audioBuffer, k);
      for (int i = 0; i < k; ++i) { dois[2*i] = audioBuffer[i]; dois[2*i + 1] = audioBuffer[i]; }
      env.audioBatch(dois, k);
      n -= k;
    }
  }

  void retro_run()
  {""")

# 8) musica de um trecho so, que comeca e termina no mesmo lugar (marcas 1 e 2 juntas): o Retro8 lia so a primeira e nao repetia
patch("src/io/loader.cpp", "else if (flags & 0b10) music->markLoopEnd();", "if (flags & 0b10) music->markLoopEnd();")
patch("src/io/loader.cpp", "else if (flags & 0b100) music->markStop();", "if (flags & 0b100) music->markStop();")
