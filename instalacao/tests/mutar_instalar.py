"""Mutacao do instalador: estraga UM ponto por vez; test_instalar.py tem de falhar em cada uma."""
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "instalar.sh"
MUTS = [
    ("sort -k1,1 -k2,2V", "sort -k1,1r -k2,2V"),                          # PC antes do ARM (mesma versao: fica a de PC)
    ('if [ -d "$TMP/pico8/$V" ]; then echo', 'if false; then echo'),
    ('if [ "$K" = chip ]; then echo armhf', 'if false; then echo armhf'),
    ('        P8_ARM: "$ARM"', '        P8_ARM: "0"'),
    ("-name 'pico-8_*_chip.zip'", "-name 'pico-8_*_nada.zip'"),
    ('rm -rf "$BASE/data/exports"; echo', ': ; echo'),
    ('if diff -rq "$BKP8" "$BASE/pico8" > /dev/null 2>&1; then :; else', 'if true; then :; else'),
    ('sha256sum --quiet -c "$TMP/manifest"', 'true'),
    ('if [ "$N" -eq "$M" ]; then :;', 'if true; then :;'),
    ('if [ -z "$RUNNING" ] && ss -ltnH', 'if false && ss -ltnH'),
    ('then OK=1; break; fi', 'then OK=1; break; fi; OK=1'),
    ('  if [ "$FRESH" = 1 ]; then rm -rf "$BASE";', '  if [ "$FRESH" = 9 ]; then rm -rf "$BASE";'),
    ('  if [ -n "$BKAPP" ]; then mv "$BKAPP" "$BASE/app"; fi', '  :'),
    ('if [ -d "$BASE/app" ]; then BKAPP="$BASE/app.bak-$STAMP"; mv "$BASE/app" "$BKAPP"; fi', 'rm -rf "$BASE/app"'),
    ('      - "$IP:$PORT:8090"', '      - "$PORT:8090"'),
    ('      - $CARTS:/carts          #', '      - $CARTS:/carts:ro          #'),
    ('    network_mode: bridge', '    restart: always'),
    ('chmod 755 "$TMP/pico8/$V/pico8"', ':'),
    ('desfazer; exit 1; fi\nOK=0', 'exit 1; fi\nOK=0'),
    ('if grep -q EXPORT_FALHOU "$TMP/exp.log"; then EXP=0; elif', 'if false; then EXP=0; elif'),
    ('&& health; then\n  echo "Nada a fazer', '; then\n  echo "Nada a fazer'),
    ("trap 'rm -rf \"$TMP\"' EXIT", ':'),
]
orig = SRC.read_text()
bak = SRC.with_suffix(".orig")
shutil.copy(SRC, bak)
bad = []
try:
    for old, new in MUTS:
        if orig.count(old) != 1:
            print("NAO ACHADO:", old[:60]); bad.append(old); continue
        SRC.write_text(orig.replace(old, new, 1))
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", str(ROOT / "tests" / "test_instalar.py")], cwd=str(ROOT / "tests"),
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        print(("pega:      " if r.returncode else "SOBREVIVEU:"), old[:70].replace("\n", " "))
        if r.returncode == 0:
            bad.append(old)
finally:
    shutil.copy(bak, SRC); bak.unlink()
sys.exit(1 if bad else 0)
