# PicoCluster - endereco https pelo Tailscale (tailscale serve). So dentro do Tailscale; o http de sempre continua.
IP=${PC_IP:-100.80.17.50}
PORT=${PC_PORT:-8097}
BASE=${PC_BASE:-/root/picocluster}
CANDIDATAS=${PC_HTTPS_PORTS:-"8443 9443 10443 8497"}
STAMP=$(date +%Y%m%d-%H%M%S)
echo "== PicoCluster: endereco https pelo Tailscale =="
if command -v tailscale >/dev/null 2>&1; then :; else echo "ERRO: tailscale nao encontrado nesta maquina. Nada foi alterado."; exit 1; fi
if command -v curl >/dev/null 2>&1; then :; else echo "ERRO: curl nao encontrado. Nada foi alterado."; exit 1; fi
if curl -fsS --max-time 5 "http://$IP:$PORT/healthz" > /dev/null 2>&1; then :; else
  echo "ERRO: o PicoCluster nao responde em http://$IP:$PORT. Suba ele primeiro. Nada foi alterado."; exit 1; fi
if tailscale serve --help 2>&1 | grep -q -- '--bg'; then :; else
  echo "ERRO: este Tailscale e antigo (sem 'tailscale serve --bg'). Atualize o Tailscale e rode de novo. Nada foi alterado."; exit 1; fi
NAME=$(tailscale status --json 2>/dev/null | awk '/"Self"/{s=1} s && /"DNSName"/{print; exit}' | sed -e 's/.*"DNSName": *"//' -e 's/[".,]*$//')
if echo "$NAME" | grep -Eq '^[a-z0-9-]+\.[a-z0-9-]+\.ts\.net$'; then :; else
  echo "ERRO: nao achei o nome desta maquina no Tailscale (MagicDNS ligado?). Veio: '$NAME'. Nada foi alterado."; exit 1; fi
echo "Maquina no Tailscale: $NAME"
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
tailscale serve status > "$TMP/antes.txt" 2>&1 < /dev/null
ok_https() { curl -fsS --max-time 15 --resolve "$NAME:$1:$IP" "https://$NAME:$1/healthz" > /dev/null 2>&1; }
# ja configurado? (uma porta https do Tailscale que leva ao PicoCluster)
JA=$(awk -v alvo="http://$IP:$PORT" '/^https:\/\//{u=$1} index($0, alvo){print u; exit}' "$TMP/antes.txt")
if [ -n "$JA" ]; then
  P=$(echo "$JA" | sed -n 's#^https://[^:/]*:\([0-9]*\).*#\1#p'); [ -z "$P" ] && P=443
  if ok_https "$P"; then
    echo "Nada a fazer: o PicoCluster ja abre em https://$NAME:$P"; exit 0
  fi
  echo "ATENCAO: ja existe https://$NAME:$P apontando para o PicoCluster, mas ele nao respondeu. Nao mexi em nada."
  echo "Confira em login.tailscale.com > DNS se 'HTTPS Certificates' esta ligado."; exit 1
fi
P=""
for c in $CANDIDATAS; do
  if ss -ltnH 2>/dev/null | awk '{print $4}' | grep -Eq "[:.]$c\$"; then continue; fi
  if grep -q "ts\.net:$c\b" "$TMP/antes.txt"; then continue; fi
  P=$c; break
done
if [ -z "$P" ]; then echo "ERRO: as portas $CANDIDATAS estao todas em uso. Nada foi alterado."; exit 1; fi
mkdir -p "$BASE"
cp "$TMP/antes.txt" "$BASE/tailscale-serve.bak-$STAMP.txt"
echo "-- 1/2 ligando https://$NAME:$P -> http://$IP:$PORT (so no Tailscale)"
if timeout 40 tailscale serve --bg --https="$P" "http://$IP:$PORT" < /dev/null > "$TMP/serve.log" 2>&1; then :; else
  echo "ERRO: o Tailscale recusou:"; sed 's/^/   /' "$TMP/serve.log" | head -8
  tailscale serve --https="$P" off < /dev/null > /dev/null 2>&1
  echo "Se aparecer um link acima, abra ele para liberar o HTTPS na sua conta e rode o bloco de novo."
  echo "Deixei o Tailscale como estava."; exit 1
fi
echo "-- 2/2 conferindo (o certificado pode levar alguns segundos na primeira vez)"
OK=0
for i in $(seq 1 12); do if ok_https "$P"; then OK=1; break; fi; sleep 5; done
if [ "$OK" = 1 ]; then :; else
  tailscale serve --https="$P" off < /dev/null > /dev/null 2>&1
  echo "ERRO: https://$NAME:$P nao respondeu. Confira em login.tailscale.com > DNS se 'HTTPS Certificates' esta ligado."
  echo "Deixei o Tailscale como estava."; exit 1
fi
tailscale serve status > "$TMP/depois.txt" 2>&1 < /dev/null
FORA=$(diff "$TMP/antes.txt" "$TMP/depois.txt" | grep '^[<]' | head -3)
if [ -n "$FORA" ]; then echo "ATENCAO: algo que ja existia no 'tailscale serve' mudou:"; echo "$FORA"; fi
echo
echo "PRONTO: PicoCluster tambem em https://$NAME:$P"
echo "Conferido: /healthz respondendo pelo https com o certificado do Tailscale; o http://$IP:$PORT continua igual."
echo "No endereco novo entre de novo com seu usuario (o navegador guarda login e ajustes por endereco)."
echo
echo "Para desfazer:"
echo "  tailscale serve --https=$P off"
