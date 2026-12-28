# shellcheck shell=bash
# PicoCluster - instalacao na VM. Roda dentro do bloco colavel (bash <<'INSTALAR').
REV=1ca285b7542c691ff13d3af6937528a98fbd918b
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
10377c5d5eace4821af286ec8998dd9b34925749ad6c80b3b11cd5fd91613c02  app.py
cc6a940676088b826663d9d3f49ea69eb7b30b9424f2a5eaf18601b3fc9f64bf  bbs.py
55f871b9255424d4a2a57013367f0b112a0f50aa8343caf87a8c684eb09ad022  cartinfo.py
f0b8db947580d2f57e196f6b7983c567085964aa67f7aeeed0dfa5670e686582  pc/__init__.py
ae58c69c5e390761bd86c0743e465a0e50edfdfd2dbfab31467d239f8f471ece  pc/admin.py
afdf9da93b1e419b80ab36dad4eff3dc60fe1a52ea03bc0932f949f288d7e3ae  pc/banco.py
9d288027653b7546e8468612e0e490ebebfca85461a0e4872887f8fda41d5b97  pc/biblioteca.py
eef77aa9720f88658b94ef5c364e6968e3f7a5980461a647e7ac47a8e6828751  pc/comum.py
b58146d84600e159acf049eafe6a8a77a3e6e7f1f103af8e9b3026364379a2f3  pc/contas.py
3e880b4d06b3239c0559f37db9fb82839e4dd3582b1d4b3745c217366394849c  pc/inicio.py
9994cbd8a3177ccee9efaa66c8b6e01ad09bdc691b0435bd82d8c2aafde3c68c  pc/jogar.py
4de2f2f08ecbb33493ca820a64867c40a2b7b88a0b603db1a2e2311eb85f15f0  pc/jogos.py
9339911202df533a375e7ce8880c0321eafc755d2ee1a92a5eb999a0ddb22b7c  pc/loja.py
7e03b3dce008c16fafff9a9ecb9016b687550929593fcd1d95db9d7d96f67703  pc/pequenos.py
d6cab580581bcd67cb3c65bc100fb4587b364bcbf879757ba37062aa76a2c43d  pc/pico8.py
c9fc74c45430c014aca5f510be89501c3d125a6542b53ecd02b287bbd6576cb1  pc/saves.py
18b5efa92ea9320520c18c8a11cd81080062302d107b4d3c4962467ffdd16c60  pc/tv.py
c391d5db196a50e81b6ce7a9fdeba333ef3a9f44e61611abe7490c96f17ca591  requirements.txt
1bda139280a089a194bc73509ae39cb97007b75c834b07fdb081652ee6e7adcd  static/PicoCluster.apk
f609ec69130fc0ee03d79003b1cbbe4ed1ee6631c4dac114d7a79dac8ab0c5a6  static/PicoClusterTV.apk
bde271885171616e923ea225fe7ed051084a26466222a48ad7a37bd6ae032fd9  static/app/admin.js
d1bf8f51b54de0105be00bfdf190718c0056f0ad7c595f833f012bea25299a73  static/app/ajustes.js
70933fa3100be3f187c3147c80122c023a4d53ac8f2ea130e857742a6d298f1e  static/app/biblioteca.js
24e3c673f9e6a75853f66fed7b507be7273e4463b4528683033e9aa6e015f7a1  static/app/casca.js
ece0e77c61d4453cf66f46a8c4b48f83439499f91ed5ae283aa2a8092a9eefba  static/app/cenas.js
6488ae0e1adf3ec2f230e30e8f0f895788dcac41bd1d43ea6191aae428f2a9fe  static/app/cliques.js
f4be3550c2380e8f291c53cd719c10206c02dbad063204850b9ee6b6cfb24e82  static/app/filtros.js
2aeb3cf24dfa0f4bdd448cd82bbd41b2e33afb813bbc58f299e0b8d0db54699a  static/app/inicio.js
5a9d4beb69411521f8de72c9394f3932156874917560ff6d7ae9a0bad0049f13  static/app/jogo.js
82e29715c82978f2869aaafea0151904685f11612e3dfd323f9ef3041e74acfa  static/app/loja.js
a6cb66a3aeb13835dd6ac249bea4c8908615cfdbeba557768e62056622d74981  static/app/menu-home.js
a63db4b3f84d6d1d49cb77e5573c5d590bda5d333ee88b9f24e5f9af9a34b734  static/app/modo-tv.js
2a8baf9cbf27409925feee0f9153e2a041e5fc3c872102cc82315c26dbee1a04  static/app/nucleo.js
f98c4842a7f2242069d6c6ea3cf0c23f090fccea49c59572849d5605154af5a6  static/app/tv.js
b3564bc6ba9493d483ac7290c2d0114fb68b7c9c0dc73e8ee100427d64f77b9c  static/awake.mp4
5f02a2686bf765a25a2f1107c9171b288cb92a3d5a11c2b8eadee610f48015e0  static/awake.webm
551adf05a30e53cdb07b533650e5fc331056c63d3c2e09acea5500f72bdc308c  static/corehost.js
d168488ac9e8a5db8eb9e9d5df0b9cc88d74f081ec28b5510cc2c1751e36574f  static/cores/BUILDINFO-fake08.txt
ff71680c968203f2ab7c2abf3bcb2f951e12019d358a1a4cc281b8001cfc7188  static/cores/BUILDINFO-retro8.txt
1884b0375588a1cbd536557991a037b2f747a2eda7f13bf93c3fd46e6b7ca139  static/cores/FAKE08-LICENSE.md
3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986  static/cores/RETRO8-LICENSE.txt
dbf734085ba4bd2e86a84349207732c7f308b5129f4cbd4183cc1781d4b596cf  static/cores/fake08.js
c5223cd871514035404d091475f7bc50a8f8296f4f1486e7ec8f6d7c073853b8  static/cores/fake08.wasm
02793d3aef90b8907af6ed890321118d75406eb90adb59f3789b8569cf6af9cb  static/cores/retro8.js
589e5f42e5fdae00bb728057c79095e64dd541101327c47e673ede9612c347e6  static/cores/retro8.wasm
315292a1f400e2736415a9ace6504a908ed135303548b9384f97ceb81e4ed9e9  static/css/ajustes.css
5ba0abbdc91785533e51508f3081ce3add2145eb3648d25b0b7747d035c4fefa  static/css/antigo.css
b00a5f550c8259c31e9ebfdf2ca18c687d879310985d39d270b0e5c967c66fb5  static/css/base.css
a2aa5905e2bfd378732356cf6ac5dfff7952e16d9018e761dfe0874c7904a4cf  static/css/biblioteca.css
56f0dc458ca78fb064cb42eb04e4dc095228e6be85ce1ceb993ca59a808fc802  static/css/jogador.css
2540637e72480548b4031625c0c09bea7af0ff1edb5f08da2cab70ae791c20c4  static/css/jogo.css
1475bb8c608d6ec5ef780b5f1999cd5f0d247a0a34a71e3fff791be77c8acd71  static/css/loja.css
e4f4f9e389c7f92d06e295f11dabc9c7a0df15ef9a8e737b275ce0f9dfb6dbed  static/css/menu-home.css
47b54629b8a1f1ecfe38efe41b827c14656f3ec5e6d74938cb5df2f59309497b  static/css/movimento.css
69e4768a4349ee955baf737f824f310a4e979a10d52a7b559100b5e28ec11357  static/css/temas.css
d3a3409ff795c27f5f84d15f1a3eab83e436e5fc56ecf9333be59d6e8a42e159  static/css/tv.css
0062f898c49202050df2edf92a71f3f51cd0a1ff49a8d0ea6b45d373dad6ac10  static/filters.js
b6ec416ba169516f793f2a15c46ecc069fb20c1a8ebeb5d142e96cff0d225b15  static/icons/apple-touch-icon.png
2678eef81a7edf03dbe0ae6ee17b3e285b1bcf36cdbeab991076a669ff6ac8c9  static/icons/icon-192.png
39238eff65bcc9dea76c37e17180d5ebc67768e729fa1dcb3e5fbcceaad7fd69  static/icons/icon-512.png
1a203a58b046581e931df56d9d16a11da238496f4b9226cefed978fe8ff8ec87  static/icons/icon-maskable-512.png
b2a827b2839ac54287412edca7ece7b50fbd94216fc38d00490101f724f94016  static/index.html
64679e241b5a6b8a0b38ea3263a2e1e85dd011c400f1f3f70a5ee165bfdc32a5  static/manifest.webmanifest
39fec5d6332d81cbdd2e10d34d513a4b6d769e061b9e53e3bd5b942f801be6b1  static/music.js
6d6b9726b926a1395d7d89c7beb145de9fe11db6900e3dd95c35a964f8d64d6d  static/nativo.js
2406c61404b784a7d2820743ec96d137bce98ee392561c1416b08b1651d43a9a  static/offline.js
c1d23ebe5ec9ad7c51ca95088ea12e6cf55ee74e103c836e0e39f8234f680a92  static/player.js
5a9726151bb4ec9c52343354fab7d8bf4ecd6dd726730a91937eeaac9bc7c7c5  static/somfila.js
4035fe5745c7be489c36217cfcd1c51c779bd96db223fcfa825a49330431b57c  static/sw.js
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
