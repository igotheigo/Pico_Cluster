#!/bin/bash
# Compila o Retro8 (GPLv3, github.com/libretro/retro8) como nucleo libretro em WebAssembly, SEM o RetroArch:
# o PicoCluster usa o mesmo "frontend" do FAKE-08 (servidor/static/corehost.js).
# Uso: source emsdk_env.sh; OUT=pasta bash build_retro8.sh   (versao do Retro8 fixa abaixo; o codigo-fonte e publico no GitHub)
set -euo pipefail
RETRO8_REV=ddc06a142398ee9755894b3f0bb17c8dc428151d
OUT=${OUT:-$PWD/out}
WORK=$(mktemp -d)
git clone -q https://github.com/libretro/retro8 "$WORK/retro8"
git -C "$WORK/retro8" checkout -q "$RETRO8_REV"
python3 "$(dirname "$0")/patch_retro8.py" "$WORK/retro8"
cd "$WORK/retro8"
emmake make platform=emscripten SHARED="-r" -j"$(nproc)" > "$WORK/make.log" 2>&1 || { tail -30 "$WORK/make.log"; exit 1; }
mkdir -p "$OUT"
EXP='["_retro_init","_retro_deinit","_retro_api_version","_retro_set_environment","_retro_set_video_refresh","_retro_set_audio_sample","_retro_set_audio_sample_batch","_retro_set_input_poll","_retro_set_input_state","_retro_get_system_info","_retro_get_system_av_info","_retro_set_controller_port_device","_retro_load_game","_retro_unload_game","_retro_run","_retro_reset","_retro_serialize_size","_retro_serialize","_retro_unserialize","_pc_flush_cartdata","_pc_som","_pc_som_separado","_malloc","_free"]'
cp retro8_libretro_emscripten.bc retro8_core.o     # e um objeto WebAssembly (nao bitcode), apesar do nome
em++ retro8_core.o -O2 -o "$OUT/retro8.js" \
  -sMODULARIZE=1 -sEXPORT_NAME=createRetro8 -sENVIRONMENT=web,worker -sALLOW_MEMORY_GROWTH=1 -sINITIAL_MEMORY=33554432 \
  -sALLOW_TABLE_GROWTH=1 -sFILESYSTEM=1 -lidbfs.js -sEXPORTED_FUNCTIONS="$EXP" \
  -sEXPORTED_RUNTIME_METHODS='["addFunction","removeFunction","FS","UTF8ToString","stringToUTF8","lengthBytesUTF8","HEAPU8","HEAP16","HEAPU16","HEAP32","HEAPU32"]'
cp LICENSE "$OUT/RETRO8-LICENSE.txt"
{ echo "retro8 $RETRO8_REV (+ remendos de nucleos/patch_retro8.py)"; echo "codigo-fonte: https://github.com/libretro/retro8/tree/$RETRO8_REV"; em++ --version | head -1; } > "$OUT/BUILDINFO-retro8.txt"
rm -rf "$WORK"
