#!/bin/bash
# Compila o FAKE-08 (mesma versao e mesmos remendos do navegador) para o app Android: lib nativa, codigo de maquina da TV/celular.
# Uso: NDK=pasta_do_ndk OUT=pasta bash build_fake08_android.sh [ABI...]     -> OUT/<abi>/libfake08.so e OUT/<abi>/prova (teste, estatico)
# -fwrapv e' obrigatorio (ver remendo 8). -fsigned-char: no ARM "char" nao tem sinal; no navegador tem. Assim o jogo e os save states batem.
set -euo pipefail
FAKE08_REV=814991a2571ad3970e386cef48f3b148aa1c27b9
: "${NDK:?defina NDK=pasta do android-ndk}"; OUT=${OUT:-$PWD/out}; AQUI="$(cd "$(dirname "$0")" && pwd)"
[ $# -gt 0 ] || set -- armeabi-v7a arm64-v8a
T="$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin"; WORK=$(mktemp -d); trap 'rm -rf "$WORK"' EXIT
git clone -q https://github.com/jtothebell/fake-08 "$WORK/f"
git -C "$WORK/f" checkout -q "$FAKE08_REV"
git -C "$WORK/f" submodule -q update --init --depth 1 libs/z8lua 2>/dev/null || git -C "$WORK/f" submodule -q update --init libs/z8lua
python3 "$AQUI/patch_fake08.py" "$WORK/f"
cd "$WORK/f"
SRC=$(CORE_DIR=. make -s -f - lista <<'MK'
CORE_DIR := .
include platform/libretro/Makefile.common
lista:
	@echo $(SOURCES_C) $(SOURCES_CXX)
MK
)
INC="-Isource -Ilibs/z8lua -Ilibs/lodepng -Ilibs/miniz -Ilibs/simpleini -Iplatform/libretro"
for ABI in "$@"; do
  case $ABI in
    armeabi-v7a) CC=armv7a-linux-androideabi24; X="-marm -mfpu=neon -mtune=cortex-a53";;
    arm64-v8a) CC=aarch64-linux-android24; X="-mtune=cortex-a53";;
    x86) CC=i686-linux-android24; X="-malign-double";;     # so para a TV simulada: mesmo formato de savestate do navegador e da TV de verdade
    *) echo "ABI desconhecida: $ABI"; exit 1;;
  esac
  O="$WORK/o-$ABI"; mkdir -p "$O" "$OUT/$ABI"
  export CXX="$T/$CC-clang++" FL="-O2 -g0 -std=c++17 -fPIC -fwrapv -fsigned-char -fexceptions -fvisibility=hidden -ffunction-sections -fdata-sections -D__LIBRETRO__ -w $X $INC" O
  echo "$SRC" | tr ' ' '\n' | xargs -P "$(nproc)" -I{} sh -c '$CXX $FL -x c++ -c "{}" -o "$O/$(basename "{}").o"'
  # TV simulada: com -malign-double, ler arquivo pela biblioteca padrao do C++ (compilada sem isso) vem vazio, e os saves sumiam
  [ "$ABI" != x86 ] || $CXX ${FL/-malign-double/} -x c++ -c source/filehelpers.cpp -o "$O/filehelpers.cpp.o"
  $CXX -shared -s -static-libstdc++ -Wl,--gc-sections -Wl,--exclude-libs,ALL -Wl,-z,max-page-size=16384 -o "$OUT/$ABI/libfake08.so" "$O"/*.o
  $CXX -O2 -static -fsigned-char -Iplatform/libretro -Wl,--gc-sections -o "$OUT/$ABI/prova" -x c++ "$AQUI/prova_android.cpp" -x none "$O"/*.o
  echo "$ABI: $(stat -c %s "$OUT/$ABI/libfake08.so") bytes"
done
cp "$WORK/f/LICENSE.MD" "$OUT/FAKE08-LICENSE.md"
