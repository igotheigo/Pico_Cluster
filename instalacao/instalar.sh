# shellcheck shell=bash
# PicoCluster - instalacao na VM. Roda dentro do bloco colavel (bash <<'INSTALAR').
REV=78e4f1a3f586c2cb6a882f1a04c2d9737b01708f
REPO=igotheigo/Pico_Cluster
IP=${PC_IP:-100.80.17.50}
PORT=${PC_PORT:-8097}
BASE=${PC_BASE:-/root/picocluster}
CARTS=${PC_CARTS:-/root/media/roms/roms/pico}
MEDIA=${PC_MEDIA:-/root/media}

STAMP=$(date +%Y%m%d-%H%M%S)
echo "== PicoCluster: instalacao =="
if command -v docker >/dev/null 2>&1; then :; else echo "ERRO: docker nao encontrado. Nada foi alterado."; exit 1; fi
if command -v curl >/dev/null 2>&1; then :; else echo "ERRO: curl nao encontrado. Nada foi alterado."; exit 1; fi
if docker compose version >/dev/null 2>&1 < /dev/null; then DC="docker compose"
elif command -v docker-compose >/dev/null 2>&1; then DC="docker-compose"
else echo "ERRO: docker compose nao encontrado. Nada foi alterado."; exit 1; fi
if [ -d "$CARTS" ]; then :; else echo "ERRO: pasta de cartuchos $CARTS nao existe. Nada foi alterado."; exit 1; fi
echo "Cartuchos: $CARTS ($(find "$CARTS" -maxdepth 3 \( -name '*.p8' -o -name '*.p8.png' \) | wc -l) arquivos)"
RUNNING=$(docker ps -q -f name=^picocluster$ < /dev/null)
if [ -z "$RUNNING" ] && ss -ltnH 2>/dev/null | grep -q ":$PORT\b"; then
  echo "ERRO: a porta $PORT ja esta em uso por outro servico. Nada foi alterado."; exit 1
fi
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
# TODOS os zips do PICO-8: de PC (_amd64) e do PocketCHIP (_chip, ARM: roda pelo tradutor qemu-arm so para exportar).
# Cada versao fica numa pasta; o PicoCluster usa a mais nova por padrao e mostra as outras na escolha do emulador.
# Mesma versao em PC e em ARM: fica a de PC.
find /root "$MEDIA" -maxdepth 4 \( -name 'pico-8_*_amd64.zip' -o -name 'pico-8_*_chip.zip' \) -not -path "$BASE/*" 2>/dev/null | sort -u | while IFS= read -r Z; do
  B=$(basename "$Z"); V=$(echo "$B" | sed -n 's/^pico-8_\([0-9][0-9a-z.]*\)_\(amd64\|chip\)\.zip$/\1/p'); K=${B##*_}; K=${K%.zip}
  [ -n "$V" ] && echo "$K $V $Z"
done | sort -k1,1 -k2,2V > "$TMP/zips.txt"
if [ -s "$TMP/zips.txt" ]; then :; else echo "ERRO: nao achei nenhum pico-8_*_amd64.zip (nem _chip.zip). Nada foi alterado."; exit 1; fi
while read -r K V Z; do echo "Zip do PICO-8: $Z"; done < "$TMP/zips.txt"
echo "-- 1/5 baixando o codigo (versao ${REV:0:7}) do GitHub"
if curl -fsSL --max-time 180 -o "$TMP/src.tgz" "https://codeload.github.com/$REPO/tar.gz/$REV"; then :; else
  echo "ERRO: nao consegui baixar do GitHub. Nada foi alterado."; exit 1; fi
mkdir -p "$TMP/src"
tar -xzf "$TMP/src.tgz" -C "$TMP/src" --strip-components=2 --wildcards '*/servidor/app.py' '*/servidor/cartinfo.py' '*/servidor/bbs.py' '*/servidor/requirements.txt' \
  '*/servidor/Dockerfile' '*/servidor/pc/*' '*/servidor/static/*' 2>/dev/null
cat > "$TMP/manifest" <<'MANIFESTO'
4f1999d10c82393ca51c3be447864f77faa17fe06b56ffc898aa0869a338ba14  Dockerfile
8fd4a1d17c64d1757bbbbb883a310e7cab1fb6449b4e4732281bb2dd7652c48e  app.py
cc6a940676088b826663d9d3f49ea69eb7b30b9424f2a5eaf18601b3fc9f64bf  bbs.py
55f871b9255424d4a2a57013367f0b112a0f50aa8343caf87a8c684eb09ad022  cartinfo.py
f0b8db947580d2f57e196f6b7983c567085964aa67f7aeeed0dfa5670e686582  pc/__init__.py
ae58c69c5e390761bd86c0743e465a0e50edfdfd2dbfab31467d239f8f471ece  pc/admin.py
afdf9da93b1e419b80ab36dad4eff3dc60fe1a52ea03bc0932f949f288d7e3ae  pc/banco.py
9d288027653b7546e8468612e0e490ebebfca85461a0e4872887f8fda41d5b97  pc/biblioteca.py
eef77aa9720f88658b94ef5c364e6968e3f7a5980461a647e7ac47a8e6828751  pc/comum.py
b58146d84600e159acf049eafe6a8a77a3e6e7f1f103af8e9b3026364379a2f3  pc/contas.py
3e880b4d06b3239c0559f37db9fb82839e4dd3582b1d4b3745c217366394849c  pc/inicio.py
6a40974d2fbc67fc103f0d6ee29538a6fa4e8e7697a4eb19552d8c3fe08ad5c2  pc/jogar.py
060fbe63276f732fa7a6460222c64bb1a5cca73ae43756e6151daf5ae72b43f7  pc/jogos.py
0dba9ba1f6b4c6a68c6ef2a63aa4e5b0dde19855a081fb694b94431c736aaa92  pc/loja.py
7e03b3dce008c16fafff9a9ecb9016b687550929593fcd1d95db9d7d96f67703  pc/pequenos.py
d6cab580581bcd67cb3c65bc100fb4587b364bcbf879757ba37062aa76a2c43d  pc/pico8.py
c9fc74c45430c014aca5f510be89501c3d125a6542b53ecd02b287bbd6576cb1  pc/saves.py
c391d5db196a50e81b6ce7a9fdeba333ef3a9f44e61611abe7490c96f17ca591  requirements.txt
fdb74742b3cf2c6596fb7c857dc338fd488a9e53e3a87222d49843c93a300d37  static/PicoCluster.apk
bde271885171616e923ea225fe7ed051084a26466222a48ad7a37bd6ae032fd9  static/app/admin.js
1b7fd1232e900f571bb9c85d0ccf091aa1039ad726f5ca51ff8fdec636f3cfd1  static/app/ajustes.js
5f896503a80ede1813e901b13a438197a3286c0f6da8680c080bba4a7680f082  static/app/biblioteca.js
79f521ae0b34fef2aced8feb026ecd9ba9ec104ccc560335132dd70776812d93  static/app/casca.js
cc47b52882bfa6e5d8ef2d7506fc4c031079708196dc930d00fedf215c2e3dcf  static/app/cenas.js
afa2b4beb2d7fade091eda6d16e406452b1802ec63fa688c1a2a7767c0378183  static/app/cliques.js
f4be3550c2380e8f291c53cd719c10206c02dbad063204850b9ee6b6cfb24e82  static/app/filtros.js
d939fc20883338626e0bdd38ee6c28d3fba5750acdc94e67416a8e822ff7c4c0  static/app/inicio.js
a04dc643c6a22f3250ff5c31bdceb9f898e63937b47d29e34992252938ea6f14  static/app/jogo.js
82e29715c82978f2869aaafea0151904685f11612e3dfd323f9ef3041e74acfa  static/app/loja.js
5ddc54f66092c473f0863a9661454c95077350794f2749a81ae592f134c8aceb  static/app/menu-home.js
4eaf4e4e21d7df7266989f7d5af0c47aedd627f0b754684799bafaa18fec8b3a  static/app/modo-tv.js
3887db474ea8cacae1e41842420cc8eee4de6215c671a40fe853f507b963aa31  static/app/nucleo.js
f98c4842a7f2242069d6c6ea3cf0c23f090fccea49c59572849d5605154af5a6  static/app/tv.js
b3564bc6ba9493d483ac7290c2d0114fb68b7c9c0dc73e8ee100427d64f77b9c  static/awake.mp4
5f02a2686bf765a25a2f1107c9171b288cb92a3d5a11c2b8eadee610f48015e0  static/awake.webm
eb4e9fe43f3c82a57a7892409625e465393b841dd88718d13d26c218ab7b9fb7  static/corehost.js
d168488ac9e8a5db8eb9e9d5df0b9cc88d74f081ec28b5510cc2c1751e36574f  static/cores/BUILDINFO-fake08.txt
ff71680c968203f2ab7c2abf3bcb2f951e12019d358a1a4cc281b8001cfc7188  static/cores/BUILDINFO-retro8.txt
1884b0375588a1cbd536557991a037b2f747a2eda7f13bf93c3fd46e6b7ca139  static/cores/FAKE08-LICENSE.md
3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986  static/cores/RETRO8-LICENSE.txt
2991d8d3c226462f59df87075e4ee4686a3fd4eea3dfd57a00dd6ff2a4116c49  static/cores/fake08.js
6293b41cf31c75a0de1f68e731aee69ef6a4c71922ff3fde47d2a285e9b0b73b  static/cores/fake08.wasm
335a272d64d8bf9e9f06eb85538f040a8ffe4b1d5c83d881e8efd5eccaf30df4  static/cores/retro8.js
833ec99a369e10a77e586c7b067199d4e5007df396501851bfc6be804e8b184e  static/cores/retro8.wasm
315292a1f400e2736415a9ace6504a908ed135303548b9384f97ceb81e4ed9e9  static/css/ajustes.css
7eb5b54a2baa2da15dac706fe942a8c0bde6b92e94b759f00ac8568384de7dba  static/css/base.css
e7a24e29316cfd39a9aa5d7ea39fe2f338d2ded5223c7035d3b0cca1d28f74b7  static/css/biblioteca.css
2a6c386cd701f8922916e895f127893e75219b6e1b5f92c86b723b8627a97599  static/css/jogador.css
785075a07ab4c12f65e7b27bff0720edce30c10f2d4be590439b8749144ea827  static/css/jogo.css
1475bb8c608d6ec5ef780b5f1999cd5f0d247a0a34a71e3fff791be77c8acd71  static/css/loja.css
a33709fae190760c99883fdf6d9241f1d8c6133efc9160596207d451f105680c  static/css/menu-home.css
47b54629b8a1f1ecfe38efe41b827c14656f3ec5e6d74938cb5df2f59309497b  static/css/movimento.css
23650c62baacdc7b9b84a78cb95ff4c4a9428c5d6a887c07d44a5def142cff3a  static/css/temas.css
e2d59c41dd9a5bad26750dbb955bda6607c26ce8e3d5a53e7c8f9bff5690a377  static/css/tv.css
649bf89ce8c17d150bd3a576504c288681d8ed4a6076fa7caa3fa636e5700522  static/filters.js
b6ec416ba169516f793f2a15c46ecc069fb20c1a8ebeb5d142e96cff0d225b15  static/icons/apple-touch-icon.png
2678eef81a7edf03dbe0ae6ee17b3e285b1bcf36cdbeab991076a669ff6ac8c9  static/icons/icon-192.png
39238eff65bcc9dea76c37e17180d5ebc67768e729fa1dcb3e5fbcceaad7fd69  static/icons/icon-512.png
1a203a58b046581e931df56d9d16a11da238496f4b9226cefed978fe8ff8ec87  static/icons/icon-maskable-512.png
a0848e77688ce12e09778d77ecd4b9c65114ebdb6d7b4b9d763ac1ac25471e2b  static/index.html
64679e241b5a6b8a0b38ea3263a2e1e85dd011c400f1f3f70a5ee165bfdc32a5  static/manifest.webmanifest
08002f28dae66c8d36073d22d6dc817022e31dc5456875129bcee7c9cc3e8d80  static/music.js
f865e969e6c2519f98c7b0655f9ad6faab20a111bb577c828990af9a3ddc7cf0  static/offline.js
41dc192cdb3eef0ba9a378fb5bb4f055470705a9dc9b287bc1ff49a5f68a4afa  static/player.js
5a9726151bb4ec9c52343354fab7d8bf4ecd6dd726730a91937eeaac9bc7c7c5  static/somfila.js
552a3888d6c3289c9e3a4f61a5b43068ddc7e4eb12b7473702aa2af7ac93efa9  static/sw.js
MANIFESTO
if (cd "$TMP/src" && sha256sum --quiet -c "$TMP/manifest" > "$TMP/chk" 2>&1); then :; else
  echo "ERRO: arquivos baixados nao conferem:"; head -5 "$TMP/chk"; echo "Nada foi alterado."; exit 1; fi
N=$(find "$TMP/src" -type f | wc -l); M=$(grep -c . "$TMP/manifest")
if [ "$N" -eq "$M" ]; then :; else echo "ERRO: esperava $M arquivos, vieram $N. Nada foi alterado."; exit 1; fi
echo "   $N arquivos conferidos (sha256)"
echo "-- 2/5 descompactando o PICO-8 (fica so na VM)"
mkdir -p "$TMP/pico8"
ARM=0; NV=0; VERS=""
while read -r K V Z; do
  if [ -d "$TMP/pico8/$V" ]; then echo "   $(basename "$Z"): a versao $V ja veio do zip de PC, este fica de fora"; continue; fi
  W="$TMP/z/$K-$V"; mkdir -p "$W"; cp "$Z" "$W/p8.zip"
  docker run --rm -v "$W":/a python:3.13-alpine python -I -c \
    "import zipfile; zipfile.ZipFile('/a/p8.zip').extractall('/a/x')" < /dev/null > "$TMP/unzip.log" 2>&1
  BIN=$(find "$W/x" -type f -name pico8 2>/dev/null | head -1)
  if [ -z "$BIN" ] || [ -f "$(dirname "$BIN")/pico8.dat" ]; then :; else BIN=""; fi
  if [ -z "$BIN" ]; then echo "ERRO: pico8 e pico8.dat nao encontrados em $(basename "$Z")."; tail -3 "$TMP/unzip.log"; echo "Nada foi alterado."; exit 1; fi
  mkdir -p "$TMP/pico8/$V"
  cp -p "$(dirname "$BIN")"/* "$TMP/pico8/$V"/
  chmod 755 "$TMP/pico8/$V/pico8"
  rm -rf "$W"
  if [ "$K" = chip ]; then echo armhf > "$TMP/pico8/$V/ARQ"; ARM=1; VERS="$VERS $V(ARM)"; else echo amd64 > "$TMP/pico8/$V/ARQ"; VERS="$VERS $V"; fi
  NV=$((NV + 1))
done < "$TMP/zips.txt"
echo "Versoes do PICO-8:$VERS  (a mais nova e a padrao)"
cat > "$TMP/src/docker-compose.yml" <<COMPOSE
# PicoCluster - gerado pelo instalador. Porta so no IP do Tailscale.
services:
  picocluster:
    build:
      context: .
      args:
        P8_ARM: "$ARM"     # 1 = instala o tradutor qemu-arm (ha versao do PICO-8 de ARM, como a do PocketCHIP)
    image: picocluster:local
    container_name: picocluster
    restart: unless-stopped
    network_mode: bridge   # usa a rede padrao: a VM nao tem mais faixas livres para redes novas
    ports:
      - "$IP:$PORT:8090"
    volumes:
      - $BASE/data:/data
      - $BASE/pico8:/pico8:ro
      - $CARTS:/carts          # gravavel: o admin pode enviar cartuchos pelo navegador
COMPOSE
health() { curl -fsS --max-time 4 "http://$IP:$PORT/healthz" > /dev/null 2>&1; }
if [ -n "$RUNNING" ] && diff -rq "$TMP/src" "$BASE/app" > /dev/null 2>&1 && diff -rq "$TMP/pico8" "$BASE/pico8" > /dev/null 2>&1 && health; then
  echo "Nada a fazer: o PicoCluster ja esta instalado nesta versao e respondendo em http://$IP:$PORT"; exit 0
fi
echo "-- 3/5 gravando em $BASE"
FRESH=1; [ -d "$BASE" ] && FRESH=0
BKAPP=""; BKP8=""
if [ -d "$BASE/app" ]; then BKAPP="$BASE/app.bak-$STAMP"; mv "$BASE/app" "$BKAPP"; fi
if [ -d "$BASE/pico8" ]; then BKP8="$BASE/pico8.bak-$STAMP"; mv "$BASE/pico8" "$BKP8"; fi
desfazer() {
  echo "Desfazendo..."
  if [ -d "$BASE/app" ]; then (cd "$BASE/app" && $DC -p picocluster down < /dev/null > /dev/null 2>&1); fi
  rm -rf "$BASE/app" "$BASE/pico8"
  if [ -n "$BKAPP" ]; then mv "$BKAPP" "$BASE/app"; fi
  if [ -n "$BKP8" ]; then mv "$BKP8" "$BASE/pico8"; fi
  if [ "$FRESH" = 1 ]; then rm -rf "$BASE"; echo "Deixei a VM como estava (nada do PicoCluster ficou)."
  else
    if [ -n "$BKAPP" ] && [ -n "$RUNNING" ]; then (cd "$BASE/app" && $DC -p picocluster up -d < /dev/null > /dev/null 2>&1); fi
    echo "Deixei $BASE/app e $BASE/pico8 como estavam."
  fi
}
mkdir -p "$BASE/data"
if cp -r "$TMP/src" "$BASE/app" && cp -rp "$TMP/pico8" "$BASE/pico8"; then :; else echo "ERRO: falha ao gravar arquivos."; desfazer; exit 1; fi
if [ -n "$BKP8" ] && [ -d "$BASE/data/exports" ]; then
  if diff -rq "$BKP8" "$BASE/pico8" > /dev/null 2>&1; then :; else
    rm -rf "$BASE/data/exports"; echo "   PICO-8 mudou: cache de jogos exportados limpo (serao exportados de novo)"; fi
fi
cmp -s "$TMP/src/app.py" "$BASE/app/app.py" && diff -rq "$TMP/pico8" "$BASE/pico8" > /dev/null 2>&1 || { echo "ERRO: copia nao confere."; desfazer; exit 1; }
echo "-- 4/5 montando e subindo o container (a primeira vez demora alguns minutos)"
if (cd "$BASE/app" && $DC -p picocluster up -d --build < /dev/null > "$TMP/up.log" 2>&1); then :; else
  echo "ERRO: o docker compose falhou:"; tail -8 "$TMP/up.log"; desfazer; exit 1; fi
OK=0
for i in $(seq 1 45); do if health; then OK=1; break; fi; sleep 2; done
if [ "$OK" = 1 ]; then :; else echo "ERRO: o servico nao respondeu em http://$IP:$PORT"; docker logs --tail 8 picocluster < /dev/null 2>&1; desfazer; exit 1; fi
echo "-- 5/5 testando a exportacao com cada versao do PICO-8 dentro do container"
docker exec picocluster sh -c 'C=$(find /carts -name "*.p8.png" | head -1); [ -z "$C" ] && C=$(find /carts -name "*.p8" | head -1);
  for V in /pico8/*/; do V=${V%/}; R=""; if [ "$(cat "$V/ARQ" 2>/dev/null)" = armhf ]; then
      Q=$(command -v qemu-arm || command -v qemu-arm-static); if [ -z "$Q" ]; then echo "EXPORT_FALHOU ${V##*/}: sem o tradutor qemu-arm"; continue; fi
      R="$Q -L /usr/arm-linux-gnueabihf"; fi
    D=$(mktemp -d); cp "$C" "$D/c.p8.png"; cd "$D"; SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy timeout 90 $R "$V/pico8" -home "$D" -root_path "$D" -x "$D/c.p8.png" -export game.html > "$D/log" 2>&1;
    if [ -s "$D/game.html" ] && [ -s "$D/game.js" ]; then echo "EXPORT_OK ${V##*/}"
    else echo "EXPORT_FALHOU ${V##*/}"; tail -3 "$D/log"; fi
    SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy timeout 90 $R "$V/pico8" -home "$D" -root_path "$D" -x "$D/c.p8.png" -export "-w leve.html" > "$D/log2" 2>&1;
    if [ -s "$D/leve.html" ] && [ -s "$D/leve.js" ] && [ -n "$(ls "$D"/*.wasm 2>/dev/null)" ]; then echo "LEVE_OK ${V##*/}"
    else echo "LEVE_FALHOU ${V##*/}: $(tail -1 "$D/log2" | cut -c1-120)"; fi; cd /; rm -rf "$D"; done' < /dev/null > "$TMP/exp.log" 2>&1
sed -n 's/^LEVE_OK /   modo leve para a TV: funciona no PICO-8 /p; s/^LEVE_FALHOU /   modo leve para a TV: nao deu (a TV usa o normal) no PICO-8 /p' "$TMP/exp.log"
sed -i '/^LEVE_/d' "$TMP/exp.log"
if grep -q EXPORT_FALHOU "$TMP/exp.log"; then EXP=0; elif grep -q EXPORT_OK "$TMP/exp.log"; then EXP=1; else EXP=0; fi
echo
if [ "$EXP" = 1 ]; then echo "PRONTO: PicoCluster no ar em http://$IP:$PORT"; else
  echo "ATENCAO: o servico subiu em http://$IP:$PORT, mas a exportacao do PICO-8 falhou dentro do container:"; sed 's/^/   /' "$TMP/exp.log" | tail -4; fi
echo "Conferido: codigo do GitHub (sha256), pico8 e pico8.dat de cada versao, /healthz respondendo$( [ "$EXP" = 1 ] && echo ', exportacao de um cartucho real em cada versao')."
echo "Abra o endereco acima: o PRIMEIRO acesso cria a sua conta de administrador."
echo
echo "Para desfazer:"
if [ "$FRESH" = 1 ]; then
  echo "  cd $BASE/app && $DC -p picocluster down --rmi local; rm -rf $BASE"
  echo "  (isso apaga tambem usuarios e saves do PicoCluster)"
else
  echo "  cd $BASE/app && $DC -p picocluster down; rm -rf $BASE/app $BASE/pico8"
  [ -n "$BKAPP" ] && echo "  mv $BKAPP $BASE/app"
  [ -n "$BKP8" ] && echo "  mv $BKP8 $BASE/pico8"
  echo "  cd $BASE/app && $DC -p picocluster up -d --build"
fi
