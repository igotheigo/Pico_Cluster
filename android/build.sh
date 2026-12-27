#!/bin/bash
# PicoCluster para Android - compila o APK so com as ferramentas do Android (sem Gradle, sem bibliotecas).
# Uso: CHAVE=/caminho/picocluster.jks SENHA=... LIBS=/pasta ./build.sh [versionCode] [versionName]
# LIBS tem uma pasta por ABI com libmotor.so (nativo/compila.sh) e libfake08.so (../nucleos/build_fake08_android.sh). Padrao: armeabi-v7a (TV box)
# e arm64-v8a so com o motor: o celular continua um app de 64 bits e joga pela pagina (o savestate de 64 bits tem outro formato).
# Baixa (1a vez) build-tools 36.1 (o d8 do 34 quebra com classes internas do javac 21) e a plataforma android-34 de dl.google.com para $ANDROID_SDK (padrao ~/android-sdk).
# A chave de assinatura NUNCA vai para o repositorio (o repositorio e publico).
set -euo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
SDK="${ANDROID_SDK:-$HOME/android-sdk}"
VC="${1:-1}"; VN="${2:-1.0}"
: "${LIBS:?defina LIBS=/pasta/das/bibliotecas}"; ABIS="${ABIS:-armeabi-v7a arm64-v8a}"
: "${CHAVE:?defina CHAVE=/caminho/da/chave.jks}"; : "${SENHA:?defina SENHA=senha da chave}"
mkdir -p "$SDK"
baixa() {   # baixa e descompacta o pacote $1 (nome no repositorio do Android) em $SDK/$2
  [ -d "$SDK/$2" ] && return 0
  local url
  url=$(python3 - "$1" <<'PY'
import re, sys, urllib.request
xml = urllib.request.urlopen("https://dl.google.com/android/repository/repository2-3.xml", timeout=60).read().decode()
pkg = re.search(r'<remotePackage path="%s">(.*?)</remotePackage>' % re.escape(sys.argv[1]), xml, re.S).group(1)
for arch in re.findall(r"<archive>(.*?)</archive>", pkg, re.S):
    if "<host-os>" in arch and "<host-os>linux</host-os>" not in arch:
        continue
    print("https://dl.google.com/android/repository/" + re.search(r"<url>(.*?)</url>", arch).group(1)); break
PY
)
  echo "baixando $1: $url"
  local t; t=$(mktemp -d); curl -fsSL -o "$t/p.zip" "$url"; unzip -q "$t/p.zip" -d "$t/x"
  mkdir -p "$(dirname "$SDK/$2")"; mv "$t/x/"* "$SDK/$2"; rm -rf "$t"
}
baixa "build-tools;36.1.0" build-tools/36.1.0
baixa "platforms;android-34" platforms/android-34
BT="$SDK/build-tools/36.1.0"; JAR="$SDK/platforms/android-34/android.jar"
O="$AQUI/build"; rm -rf "$O"; mkdir -p "$O/gen" "$O/classes" "$O/dex"
"$BT/aapt2" compile --dir "$AQUI/res" -o "$O/res.zip"
"$BT/aapt2" link -o "$O/base.apk" -I "$JAR" --manifest "$AQUI/AndroidManifest.xml" -A "$AQUI/assets" --java "$O/gen" "$O/res.zip" \
  --min-sdk-version 24 --target-sdk-version 34 --version-code "$VC" --version-name "$VN" --replace-version
javac -nowarn -source 8 -target 8 -bootclasspath "$JAR" -d "$O/classes" $(find "$AQUI/src" "$O/gen" -name '*.java') 2>&1 | grep -v "^warning\|^Note\|^1 warning\|bootstrap" || true
[ -n "$(find "$O/classes" -name '*.class')" ] || { echo "ERRO: javac nao gerou classes"; exit 1; }
"$BT/d8" --min-api 24 --release --lib "$JAR" --output "$O/dex" $(find "$O/classes" -name '*.class')
(cd "$O/dex" && zip -q -u "$O/base.apk" classes.dex)
for a in $ABIS; do
  mkdir -p "$O/z/lib/$a"; cp "$LIBS/$a/libmotor.so" "$O/z/lib/$a/"
  [ "$a" = arm64-v8a ] || cp "$LIBS/$a/libfake08.so" "$LIBS/$a/liboficial.so" "$LIBS/$a"/libp8*.so "$O/z/lib/$a/"      # libp8*: oficial/build.sh
done
(cd "$O/z" && zip -q -r "$O/base.apk" lib)
"$BT/zipalign" -p -f 4 "$O/base.apk" "$O/alinhado.apk"
"$BT/apksigner" sign --ks "$CHAVE" --ks-pass "pass:$SENHA" --out "$O/PicoCluster.apk" "$O/alinhado.apk"
"$BT/apksigner" verify --verbose "$O/PicoCluster.apk" | head -5
echo "PRONTO: $O/PicoCluster.apk ($(du -k "$O/PicoCluster.apk" | cut -f1) KB)"
