# shellcheck shell=bash
# PicoCluster - instalacao na VM. Roda dentro do bloco colavel (bash <<'INSTALAR').
REV=8a9f662b2dbd2ec78977e91ac9648679d8280db8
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
# usa o zip amd64 MAIS NOVO que achar (ex.: 0.2.7 ganha de 0.2.5g)
ZIP=$(find /root "$MEDIA" -maxdepth 4 -name 'pico-8_*_amd64.zip' 2>/dev/null | sed 's#^\(.*/\)\(pico-8_[^/]*\)$#\2 \1\2#' | sort -V -k1,1 | tail -1 | cut -d' ' -f2-)
if [ -z "$ZIP" ]; then echo "ERRO: nao achei nenhum pico-8_*_amd64.zip. Nada foi alterado."; exit 1; fi
echo "Zip do PICO-8: $ZIP"
echo "Cartuchos: $CARTS ($(find "$CARTS" -maxdepth 3 \( -name '*.p8' -o -name '*.p8.png' \) | wc -l) arquivos)"
RUNNING=$(docker ps -q -f name=^picocluster$ < /dev/null)
if [ -z "$RUNNING" ] && ss -ltnH 2>/dev/null | grep -q ":$PORT\b"; then
  echo "ERRO: a porta $PORT ja esta em uso por outro servico. Nada foi alterado."; exit 1
fi
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
echo "-- 1/5 baixando o codigo (versao ${REV:0:7}) do GitHub"
if curl -fsSL --max-time 180 -o "$TMP/src.tgz" "https://codeload.github.com/$REPO/tar.gz/$REV"; then :; else
  echo "ERRO: nao consegui baixar do GitHub. Nada foi alterado."; exit 1; fi
mkdir -p "$TMP/src"
tar -xzf "$TMP/src.tgz" -C "$TMP/src" --strip-components=2 --wildcards '*/servidor/app.py' '*/servidor/cartinfo.py' '*/servidor/bbs.py' '*/servidor/requirements.txt' \
  '*/servidor/Dockerfile' '*/servidor/static/*' 2>/dev/null
cat > "$TMP/manifest" <<'MANIFESTO'
d3046e7b9f4f12e7dfbb86542521f8bb117f53812e60074af9fcea82ae9bcfd3  Dockerfile
0fe415274a44836fe430eee4671c13fdfe484fca736b963e05abf46cc59e8ba4  app.py
cc6a940676088b826663d9d3f49ea69eb7b30b9424f2a5eaf18601b3fc9f64bf  bbs.py
4720edf617cf57e9f32c338840c93408566e40188e60dd242187067e31c711d2  cartinfo.py
b9b4d56308f91387a86f28d4cac4369c1425423aa7383bcc1f6bfa7308dd9871  requirements.txt
181aa394220ffb18059a8165891cbf0b86e2882d0c42a2589d67dc53927603a4  static/app.css
662c60658ff3e095666f4c9467876f03fbadf13a9a5a189978308f19f676d605  static/app.js
b3564bc6ba9493d483ac7290c2d0114fb68b7c9c0dc73e8ee100427d64f77b9c  static/awake.mp4
5f02a2686bf765a25a2f1107c9171b288cb92a3d5a11c2b8eadee610f48015e0  static/awake.webm
c64fe3ee064582afec24aab702e44936adf143856de5e3a3702f06cfc1b96f66  static/corehost.js
d168488ac9e8a5db8eb9e9d5df0b9cc88d74f081ec28b5510cc2c1751e36574f  static/cores/BUILDINFO-fake08.txt
1884b0375588a1cbd536557991a037b2f747a2eda7f13bf93c3fd46e6b7ca139  static/cores/FAKE08-LICENSE.md
2991d8d3c226462f59df87075e4ee4686a3fd4eea3dfd57a00dd6ff2a4116c49  static/cores/fake08.js
6293b41cf31c75a0de1f68e731aee69ef6a4c71922ff3fde47d2a285e9b0b73b  static/cores/fake08.wasm
81715d4e9da72dbdd499e09a728a38095c471afcb6b62dc8136ea89a866a6db6  static/filters.js
6f4bf0ae5ede70f7b7fc6424f19400fe95db86bbe00bd55cf2cb6e9447d2c7d6  static/index.html
2e2329734b51e96d1473d654bc2cb1a475c67f95380f95254fac1cacecedc56e  static/music.js
f0b9974d4501c8b6b34d6f6a079f51c910788a690f15cd51eb97be76704dfa7d  static/player.js
MANIFESTO
if (cd "$TMP/src" && sha256sum --quiet -c "$TMP/manifest" > "$TMP/chk" 2>&1); then :; else
  echo "ERRO: arquivos baixados nao conferem:"; head -5 "$TMP/chk"; echo "Nada foi alterado."; exit 1; fi
N=$(find "$TMP/src" -type f | wc -l); M=$(grep -c . "$TMP/manifest")
if [ "$N" -eq "$M" ]; then :; else echo "ERRO: esperava $M arquivos, vieram $N. Nada foi alterado."; exit 1; fi
echo "   $N arquivos conferidos (sha256)"
echo "-- 2/5 descompactando o PICO-8 (fica so na VM)"
mkdir -p "$TMP/z"
cp "$ZIP" "$TMP/z/p8.zip"
docker run --rm -v "$TMP/z":/a python:3.13-alpine python -I -c \
  "import zipfile; zipfile.ZipFile('/a/p8.zip').extractall('/a/x')" < /dev/null > "$TMP/unzip.log" 2>&1
BIN=$(find "$TMP/z/x" -type f -name pico8 2>/dev/null | head -1)
if [ -z "$BIN" ] || [ -f "$(dirname "$BIN")/pico8.dat" ]; then :; else BIN=""; fi
if [ -z "$BIN" ]; then echo "ERRO: pico8 e pico8.dat nao encontrados no zip."; tail -3 "$TMP/unzip.log"; echo "Nada foi alterado."; exit 1; fi
mkdir -p "$TMP/pico8"
cp -p "$(dirname "$BIN")"/* "$TMP/pico8"/
chmod 755 "$TMP/pico8/pico8"
cat > "$TMP/src/docker-compose.yml" <<COMPOSE
# PicoCluster - gerado pelo instalador. Porta so no IP do Tailscale.
services:
  picocluster:
    build: .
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
  if cmp -s "$BKP8/pico8" "$BASE/pico8/pico8" && cmp -s "$BKP8/pico8.dat" "$BASE/pico8/pico8.dat"; then :; else
    rm -rf "$BASE/data/exports"; echo "   PICO-8 mudou: cache de jogos exportados limpo (serao exportados de novo)"; fi
fi
cmp -s "$TMP/src/app.py" "$BASE/app/app.py" && cmp -s "$TMP/pico8/pico8" "$BASE/pico8/pico8" || { echo "ERRO: copia nao confere."; desfazer; exit 1; }
echo "-- 4/5 montando e subindo o container (a primeira vez demora alguns minutos)"
if (cd "$BASE/app" && $DC -p picocluster up -d --build < /dev/null > "$TMP/up.log" 2>&1); then :; else
  echo "ERRO: o docker compose falhou:"; tail -8 "$TMP/up.log"; desfazer; exit 1; fi
OK=0
for i in $(seq 1 45); do if health; then OK=1; break; fi; sleep 2; done
if [ "$OK" = 1 ]; then :; else echo "ERRO: o servico nao respondeu em http://$IP:$PORT"; docker logs --tail 8 picocluster < /dev/null 2>&1; desfazer; exit 1; fi
echo "-- 5/5 testando a exportacao com o PICO-8 dentro do container"
docker exec picocluster sh -c 'C=$(find /carts -name "*.p8.png" | head -1); [ -z "$C" ] && C=$(find /carts -name "*.p8" | head -1);
  D=$(mktemp -d); cp "$C" "$D/c.p8.png"; cd "$D"; SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy timeout 90 /pico8/pico8 -home "$D" -root_path "$D" -x "$D/c.p8.png" -export game.html > "$D/log" 2>&1;
  if [ -s "$D/game.html" ] && [ -s "$D/game.js" ]; then echo EXPORT_OK; else echo EXPORT_FALHOU; tail -3 "$D/log"; fi; rm -rf "$D"' < /dev/null > "$TMP/exp.log" 2>&1
if grep -q EXPORT_OK "$TMP/exp.log"; then EXP=1; else EXP=0; fi
echo
if [ "$EXP" = 1 ]; then echo "PRONTO: PicoCluster no ar em http://$IP:$PORT"; else
  echo "ATENCAO: o servico subiu em http://$IP:$PORT, mas a exportacao do PICO-8 falhou dentro do container:"; sed 's/^/   /' "$TMP/exp.log" | tail -4; fi
echo "Conferido: codigo do GitHub (sha256), pico8 e pico8.dat, /healthz respondendo$( [ "$EXP" = 1 ] && echo ', exportacao de um cartucho real')."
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
