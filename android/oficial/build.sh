#!/bin/bash
# Compila as pecas do "PICO-8 oficial na TV": biblioteca C do Linux (glibc 2.28, LGPL), SDL 2.30.9 com a nossa ponte (zlib) e partida.so.
# Nada do PICO-8 entra aqui. Uso: OUT=pasta bash build.sh [armeabi-v7a] [x86]   -> OUT/<abi>/libp8*.so   (x86 = so a TV simulada)
# Por que uma glibc antiga: as novas usam chamadas (rseq, statx, clone3, relogio de 64 bits) que o Android mata; a 2.28 so tinha uma
# (set_robust_list), tirada aqui com uma troca de #ifdef. Precisa de: gcc-10-arm-linux-gnueabihf / gcc-10-i686-linux-gnu, cmake, ninja, bison, gawk.
set -euo pipefail
A="$(cd "$(dirname "$0")" && pwd)"; OUT=${OUT:-$PWD/out}; W=${WORK:-$HOME/.cache/pc-oficial}; mkdir -p "$W" "$OUT"; [ $# -gt 0 ] || set -- armeabi-v7a
[ -d "$W/glibc" ] || { git clone -q --depth 1 -b glibc-2.28 https://github.com/bminor/glibc "$W/glibc"; sed -i 's/#ifdef __NR_set_robust_list/#ifdef PC_NUNCA_set_robust_list/' "$W/glibc/nptl/nptl-init.c" "$W/glibc/nptl/pthread_create.c"; }
[ -d "$W/SDL" ] || git clone -q --depth 1 -b release-2.30.9 https://github.com/libsdl-org/SDL "$W/SDL"
for ABI in "$@"; do
  case $ABI in
    armeabi-v7a) T=arm-linux-gnueabihf; F="-march=armv7-a -mfpu=neon -mfloat-abi=hard -mthumb"; LD=ld-linux-armhf.so.3; P=armv7l;;
    x86) T=i686-linux-gnu; F="-march=i686 -msse2 -mfpmath=sse -fcf-protection=none"; LD=ld-linux.so.2; P=i686;;
    *) echo "ABI desconhecida: $ABI"; exit 1;;
  esac
  CC="$T-gcc-10"; B="$W/$ABI"; RZ="$B/raiz"; O="$OUT/$ABI"; mkdir -p "$B/g" "$O"
  if [ ! -f "$RZ/pronto" ]; then
    (cd "$B/g"; CC="$CC $F" CXX="$T-g++-10" CFLAGS="-O2 -g0" "$W/glibc/configure" --prefix=/usr --host=$T --build=x86_64-linux-gnu --enable-kernel=3.2 --disable-werror --disable-profile \
      --without-selinux --disable-nscd --disable-build-nscd --with-headers=/usr/$T/include libc_cv_slibdir=/lib > conf.log 2>&1; make -j"$(nproc)" > make.log 2>&1 || { tail -5 make.log; exit 1; }; make install DESTDIR="$RZ" > inst.log 2>&1)
    cp -r /usr/$T/include/linux /usr/$T/include/asm /usr/$T/include/asm-generic "$RZ/usr/include/"
    for f in $(grep -lI GROUP "$RZ"/usr/lib/*.so); do sed -i 's#/usr/lib/##g; s#/lib/##g' "$f"; done; touch "$RZ/pronto"
  fi
  GI=$($CC -print-file-name=include); INC="-nostdinc -isystem $GI -isystem $GI-fixed -isystem $RZ/usr/include"; LK="-static-libgcc -B$RZ/usr/lib -L$RZ/lib -L$RZ/usr/lib -Wl,-rpath-link=$RZ/lib"
  cat > "$B/t.cmake" <<T2
set(CMAKE_SYSTEM_NAME Linux)
set(CMAKE_SYSTEM_PROCESSOR $P)
set(CMAKE_C_COMPILER $CC)
set(CMAKE_CXX_COMPILER $T-g++-10)
set(CMAKE_C_COMPILER_WORKS 1)
set(CMAKE_CXX_COMPILER_WORKS 1)
set(CMAKE_C_FLAGS_INIT "$F $INC")
set(CMAKE_SHARED_LINKER_FLAGS_INIT "$LK")
set(CMAKE_EXE_LINKER_FLAGS_INIT "$LK")
set(CMAKE_FIND_ROOT_PATH $RZ)
set(CMAKE_FIND_ROOT_PATH_MODE_PROGRAM NEVER)
set(CMAKE_FIND_ROOT_PATH_MODE_LIBRARY ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_INCLUDE ONLY)
T2
  rm -rf "$B/SDL" "$B/s"; cp -rL "$W/SDL" "$B/SDL"; python3 "$A/remenda_sdl.py" "$B/SDL"
  D=""; for o in STATIC TEST X11 WAYLAND KMSDRM RPI OPENGL OPENGLES VULKAN ALSA PULSEAUDIO OSS DISKAUDIO HIDAPI DBUS IBUS LIBUDEV JACK PIPEWIRE SNDIO ESD ARTS NAS FUSIONSOUND LIBSAMPLERATE; do D="$D -DSDL_$o=OFF"; done
  cmake -S "$B/SDL" -B "$B/s" -G Ninja -DCMAKE_TOOLCHAIN_FILE="$B/t.cmake" -DCMAKE_BUILD_TYPE=Release -DSDL_UNIX_CONSOLE_BUILD=ON $D > "$B/s.log" 2>&1 || { grep -A6 Error "$B/s.log" | head -20; exit 1; }
  ninja -C "$B/s" > "$B/n.log" 2>&1 || { grep -E "error|undefined" "$B/n.log" | head; exit 1; }
  # nomes que o instalador do Android aceita (lib*.so); JogoNativo cria os nomes de verdade com atalhos (Oficial.java)
  cp -L "$RZ/lib/$LD" "$O/libp8ld.so"; for p in c:libc.so.6 m:libm.so.6 pt:libpthread.so.0 dl:libdl.so.2 rt:librt.so.1; do cp -L "$RZ/lib/${p#*:}" "$O/libp8${p%%:*}.so"; done; cp -L "$B/s/libSDL2-2.0.so.0" "$O/libp8sdl.so"
  $CC $F $INC -O2 -Wall -fPIC -shared $LK -o "$O/libp8partida.so" "$A/partida.c"
  $T-strip "$O"/libp8*.so
  V=$(readelf -V "$O/libp8sdl.so" "$O/libp8partida.so" | grep -oE "GLIBC_[0-9.]+" | sort -uV | tail -1); [ "$(printf '%s\n' "$V" GLIBC_2.28 | sort -V | tail -1)" = GLIBC_2.28 ] || { echo "ERRO: pede $V"; exit 1; }
  echo "$ABI: $(ls "$O"/libp8*.so | wc -l) pecas, $(du -ck "$O"/libp8*.so | tail -1 | cut -f1) KB"
done
cp "$W/glibc/COPYING.LIB" "$OUT/GLIBC-LGPL.txt"; cp "$W/SDL/LICENSE.txt" "$OUT/SDL-LICENSE.txt"
