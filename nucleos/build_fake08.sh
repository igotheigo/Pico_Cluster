#!/bin/bash
# Compila o FAKE-08 (MIT, github.com/jtothebell/fake-08) como nucleo libretro em WebAssembly, SEM o RetroArch:
# o PicoCluster tem o proprio "frontend" (servidor/static/cores.js) que chama retro_run, le a imagem, toca o som e faz save state.
# Uso: source emsdk_env.sh; OUT=pasta bash build_fake08.sh   (versao do FAKE-08 fixa abaixo)
set -euo pipefail
FAKE08_REV=814991a2571ad3970e386cef48f3b148aa1c27b9
OUT=${OUT:-$PWD/out}
WORK=$(mktemp -d)
git clone -q https://github.com/jtothebell/fake-08 "$WORK/fake-08"
git -C "$WORK/fake-08" fetch -q --depth 1 origin "$FAKE08_REV" 2>/dev/null || true
git -C "$WORK/fake-08" checkout -q "$FAKE08_REV"
git -C "$WORK/fake-08" submodule -q update --init --depth 1 libs/z8lua 2>/dev/null || git -C "$WORK/fake-08" submodule -q update --init libs/z8lua
echo "z8lua $(git -C "$WORK/fake-08/libs/z8lua" rev-parse HEAD)" > "$WORK/z8lua.txt"
python3 "$(dirname "$0")/patch_fake08.py" "$WORK/fake-08"
cd "$WORK/fake-08/platform/libretro"
# o Lua do FAKE-08 e compilado como C++ (erros viram excecoes): precisa de excecoes no WebAssembly
CFLAGS="-fwasm-exceptions -fwrapv" CXXFLAGS="-fwasm-exceptions -fwrapv" emmake make platform=emscripten SHARED="-r" -j"$(nproc)" > "$WORK/make.log" 2>&1 || { tail -30 "$WORK/make.log"; exit 1; }
mkdir -p "$OUT"
EXP='["_retro_init","_retro_deinit","_retro_api_version","_retro_set_environment","_retro_set_video_refresh","_retro_set_audio_sample","_retro_set_audio_sample_batch","_retro_set_input_poll","_retro_set_input_state","_retro_get_system_info","_retro_get_system_av_info","_retro_set_controller_port_device","_retro_load_game","_retro_unload_game","_retro_run","_retro_reset","_retro_serialize_size","_retro_serialize","_retro_unserialize","_pc_flush_cartdata","_pc_som","_pc_som_separado","_malloc","_free"]'
cp fake08_libretro_emscripten.bc fake08_core.o     # e um objeto WebAssembly (nao bitcode), apesar do nome
em++ fake08_core.o -O2 -fwasm-exceptions -o "$OUT/fake08.js" \
  -sMODULARIZE=1 -sEXPORT_NAME=createFake08 -sENVIRONMENT=web,worker -sALLOW_MEMORY_GROWTH=1 -sINITIAL_MEMORY=33554432 \
  -sALLOW_TABLE_GROWTH=1 -sFILESYSTEM=1 -lidbfs.js -sEXPORTED_FUNCTIONS="$EXP" \
  -sEXPORTED_RUNTIME_METHODS='["addFunction","removeFunction","FS","UTF8ToString","stringToUTF8","lengthBytesUTF8","HEAPU8","HEAP16","HEAPU16","HEAP32","HEAPU32"]'
cp "$WORK/fake-08/LICENSE.MD" "$OUT/FAKE08-LICENSE.md"
{ echo "fake-08 $FAKE08_REV (+ remendos de nucleos/patch_fake08.py)"; cat "$WORK/z8lua.txt"; em++ --version | head -1; } > "$OUT/BUILDINFO-fake08.txt"
rm -rf "$WORK"
