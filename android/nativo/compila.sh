#!/bin/bash
# Compila o motor (libmotor.so) e o nucleo do PICO-8 oficial (liboficial.so). Uso: NDK=... ./compila.sh PASTA_DE_SAIDA ABI...   (o emulador: ../../nucleos/build_fake08_android.sh)
set -euo pipefail; A=$(cd "$(dirname "$0")" && pwd); O=$1; shift; T="${NDK:?}/toolchains/llvm/prebuilt/linux-x86_64/bin"
for a in "$@"; do
  case $a in armeabi-v7a) c=armv7a-linux-androideabi26; x="-mfpu=neon -marm -mtune=cortex-a53";; arm64-v8a) c=aarch64-linux-android26; x="";; x86) c=i686-linux-android26; x="";; esac
  mkdir -p "$O/$a"
  "$T/$c-clang" -O2 -g0 $x -Wall -Wextra -Wno-unused-parameter -shared -fPIC -fvisibility=hidden -s -Wl,--no-undefined -Wl,-z,max-page-size=16384 -o "$O/$a/libmotor.so" "$A/motor.c" "$A/nucleo.c" -lEGL -lGLESv2 -laaudio -landroid -llog -ldl -lm
  [ "$a" = arm64-v8a ] || "$T/$c-clang" -O2 -g0 $x -Wall -Wextra -shared -fPIC -fvisibility=hidden -s -Wl,--no-undefined -Wl,-z,max-page-size=16384 -I"$A" -o "$O/$a/liboficial.so" "$A/../oficial/nucleo_oficial.c" -landroid -llog
done
