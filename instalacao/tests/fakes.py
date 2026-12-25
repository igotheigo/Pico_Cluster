"""Docker/curl/ss/sleep de mentira para testar o instalador sem tocar em nada real."""
import os
import stat
from pathlib import Path

DOCKER = r'''#!/bin/bash
S="$FAKE_STATE"; echo "docker $*" >> "$S/calls"
if [ "$1" = compose ] && [ "$2" = version ]; then [ -n "$FAKE_NOCOMPOSE" ] && exit 1; echo v2; exit 0; fi
if [ "$1" = ps ]; then [ -f "$S/running" ] && echo abc123; exit 0; fi
if [ "$1" = run ]; then
  for a in "$@"; do case "$a" in *:/a) M="${a%%:/a}";; esac; done
  python3 -c "import zipfile; zipfile.ZipFile('$M/p8.zip').extractall('$M/x')"; exit $?
fi
if [ "$1" = compose ]; then
  case "$*" in
    *" up "*) cp docker-compose.yml "$S/compose.used"; [ -n "$FAKE_UPFAIL" ] && { echo "build falhou"; exit 1; }; touch "$S/running"; echo "$PWD" > "$S/upfrom"; exit 0;;
    *" down"*) rm -f "$S/running"; exit 0;;
  esac
fi
if [ "$1" = exec ]; then [ -n "$FAKE_EXPFAIL" ] && { echo EXPORT_FALHOU; echo "libX nao achada"; exit 0; }
  [ -n "$FAKE_EXPPARCIAL" ] && { echo "EXPORT_OK 0.2.5g"; echo "EXPORT_FALHOU 0.2.6b: sem o tradutor qemu-arm"; exit 0; }
  echo EXPORT_OK; if [ -n "$FAKE_LEVEFAIL" ]; then echo "LEVE_FALHOU 0.2.5g: erro x"; else echo "LEVE_OK 0.2.5g"; fi; exit 0; fi
if [ "$1" = logs ]; then echo "log do container"; exit 0; fi
exit 0
'''
CURL = r'''#!/bin/bash
S="$FAKE_STATE"; echo "curl $*" >> "$S/calls"
OUT=""; URL=""
while [ $# -gt 0 ]; do case "$1" in -o) OUT="$2"; shift 2;; --max-time) shift 2;; -*) shift;; *) URL="$1"; shift;; esac; done
case "$URL" in
  *codeload*) [ -n "$FAKE_NONET" ] && exit 6; cp "$FAKE_TGZ" "$OUT"; exit 0;;
  *healthz) [ -f "$S/running" ] && [ -z "$FAKE_NOHEALTH" ] && exit 0; exit 7;;
esac
exit 1
'''
SS = '#!/bin/bash\n[ -n "$FAKE_SS" ] && echo "LISTEN 0 4096 100.80.17.50:$FAKE_SS 0.0.0.0:*"\nexit 0\n'
SLEEP = '#!/bin/bash\nexit 0\n'


def install(d: Path):
    d.mkdir(parents=True, exist_ok=True)
    for name, body in (("docker", DOCKER), ("curl", CURL), ("ss", SS), ("sleep", SLEEP)):
        p = d / name
        p.write_text(body)
        p.chmod(p.stat().st_mode | stat.S_IEXEC)
