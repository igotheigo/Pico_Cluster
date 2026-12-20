"""Estraga um ponto por vez do https.sh e confere que os testes pegam."""
import subprocess, sys
from pathlib import Path
H = Path(__file__).resolve().parent.parent
orig = (H / "https.sh").read_text()
MUT = [
    ('  tailscale serve --https="$P" off < /dev/null > /dev/null 2>&1\n  echo "ERRO: https://', '  echo "ERRO: https://'),
    ('for i in $(seq 1 12); do if ok_https "$P"; then OK=1; break; fi; sleep 5; done', 'OK=1'),
    ('if [ -n "$FORA" ]; then', 'if false; then'),
    ('if [ -n "$JA" ]; then', 'if false; then'),
    ('  if grep -q "ts\\.net:$c\\b" "$TMP/antes.txt"; then continue; fi\n', ''),
    ("grep -Eq \"[:.]$c\\$\"", 'grep -Eq "NADA"'),
    ('cp "$TMP/antes.txt" "$BASE/tailscale-serve.bak-$STAMP.txt"', ':'),
    ('if curl -fsS --max-time 5 "http://$IP:$PORT/healthz"', 'if true || curl -fsS --max-time 5 "http://$IP:$PORT/healthz"'),
]
bad = 0
try:
    for a, b in MUT:
        if orig.count(a) != 1: print("NAO APLICOU:", a[:50]); bad += 1; continue
        (H / "https.sh").write_text(orig.replace(a, b))
        subprocess.run([sys.executable, str(H / "make_block.py")], capture_output=True)
        r = subprocess.run([sys.executable, str(H / "tests/test_https.py")], capture_output=True, text=True)
        n = r.stdout.count("FALHA")
        print(("pegou (%d) " % n if n else "NAO PEGOU ") + a[:60].replace("\n", " ")); bad += 0 if n else 1
finally:
    (H / "https.sh").write_text(orig); subprocess.run([sys.executable, str(H / "make_block.py")], capture_output=True)
sys.exit(1 if bad else 0)
