"""Testa o bloco https com tailscale/curl/ss de mentira (estado num arquivo). Uso: python3 test_https.py"""
import os, subprocess, tempfile, sys, pty, select, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
BLOCO = (HERE.parent / "https-bloco.txt").read_text()
SCRIPT = (HERE.parent / "https.sh").read_text()

FAKE_TS = r'''#!/bin/bash
ST="$FAKE_DIR/serve"; touch "$ST"
case "$1 $2" in
  "serve --help") [ -n "$OLD" ] && echo "usage: serve [flags]" || echo "  --bg   run in background"; exit 0;;
  "status --json") printf '{\n  "Version": "1.80",\n  "Self": {\n    "HostName": "vmi3667820",\n    "DNSName": "vmi3667820.taile2b6be.ts.net.",\n  },\n  "Peer": {\n    "x": {\n      "DNSName": "outro.taile2b6be.ts.net."\n    }\n  }\n}\n'; exit 0;;
  "serve status") if [ -s "$ST" ]; then while read p alvo; do if [ "$p" = 443 ]; then echo "https://vmi3667820.taile2b6be.ts.net (tailnet only)"; else echo "https://vmi3667820.taile2b6be.ts.net:$p (tailnet only)"; fi; echo "|-- / proxy $alvo"; echo; done < "$ST"; else echo "No serve config"; fi; exit 0;;
esac
if [ "$2" = "--bg" ]; then
  [ -n "$FAIL_SERVE" ] && { echo "Serve is not enabled on your tailnet. To enable, visit: https://login.tailscale.com/f/serve?node=abc"; exit 1; }
  p=${3#--https=}; [ -n "$CLOBBER" ] && : > "$ST"; echo "$p $4" >> "$ST"; echo "Available within your tailnet: https://vmi3667820.taile2b6be.ts.net:$p/"; exit 0
fi
if [ "$3" = "off" ]; then p=${2#--https=}; grep -v "^$p " "$ST" > "$ST.n"; mv "$ST.n" "$ST"; exit 0; fi
echo "fake tailscale: $*" >&2; exit 2
'''
FAKE_CURL = r'''#!/bin/bash
for a in "$@"; do u="$a"; done
case "$u" in
  http://100.80.17.50:8097/healthz) [ -n "$PICO_DOWN" ] && exit 7; echo ok; exit 0;;
  https://vmi3667820.taile2b6be.ts.net:*/healthz) p=${u#https://vmi3667820.taile2b6be.ts.net:}; p=${p%%/*}
     [ -n "$FAIL_HTTPS" ] && exit 35; grep -q "^$p http://100.80.17.50:8097" "$FAKE_DIR/serve" 2>/dev/null && { echo ok; exit 0; }; exit 7;;
esac
exit 6
'''
FAKE_SS = '#!/bin/bash\nfor p in $BUSY; do echo "LISTEN 0 4096 100.80.17.50:$p 0.0.0.0:*"; done\n'
FAKE_SLEEP = '#!/bin/bash\nexit 0\n'

def env_for(d, **kw):
    b = d / "bin"; b.mkdir(exist_ok=True)
    for n, s in (("tailscale", FAKE_TS), ("curl", FAKE_CURL), ("ss", FAKE_SS), ("sleep", FAKE_SLEEP)):
        (b / n).write_text(s); (b / n).chmod(0o755)
    e = {"PATH": "%s:/usr/bin:/bin" % b, "FAKE_DIR": str(d), "PC_BASE": str(d / "pc"), "HOME": str(d)}
    e.update({k: str(v) for k, v in kw.items()})
    return e

def run(d, **kw):
    r = subprocess.run(["bash", "-c", BLOCO], env=env_for(d, **kw), capture_output=True, text=True, timeout=60)
    return r.stdout + r.stderr

fails = []
def check(ok, msg):
    print(("OK    " if ok else "FALHA ") + msg); ok or fails.append(msg)

d = Path(tempfile.mkdtemp())
o = run(d); st = (d / "serve").read_text()
check("PRONTO: PicoCluster tambem em https://vmi3667820.taile2b6be.ts.net:8443" in o and st.strip() == "8443 http://100.80.17.50:8097" and "tailscale serve --https=8443 off" in o, "1a vez: liga na 8443 e mostra como desfazer")
check(list((d / "pc").glob("tailscale-serve.bak-*.txt")), "guarda a config anterior do serve")
o = run(d); check("Nada a fazer" in o and (d / "serve").read_text() == st, "2a vez: nada a fazer, nada muda")

d = Path(tempfile.mkdtemp()); (d / "serve").write_text("443 http://127.0.0.1:3000\n8443 http://127.0.0.1:9000\n")
o = run(d); st = (d / "serve").read_text()
check("https://vmi3667820.taile2b6be.ts.net:9443" in o and "443 http://127.0.0.1:3000" in st and "8443 http://127.0.0.1:9000" in st and "ATENCAO" not in o, "servicos que ja usam https ficam intactos; escolhe a 9443")

d = Path(tempfile.mkdtemp()); (d / "serve").write_text("443 http://127.0.0.1:3000\n"); o = run(d, CLOBBER=1)
check("ATENCAO: algo que ja existia" in o and "proxy http://127.0.0.1:3000" in o, "se o Tailscale apagar outro servico, o bloco avisa qual era")

d = Path(tempfile.mkdtemp()); o = run(d, BUSY="8443 9443")
check(":10443" in o and "PRONTO" in o, "porta ocupada por outro programa: pula para a proxima livre")

d = Path(tempfile.mkdtemp()); o = run(d, BUSY="8443 9443 10443 8497")
check("estao todas em uso" in o and not (d / "serve").exists() or (d / "serve").read_text() == "", "todas as portas ocupadas: recusa sem mexer")

d = Path(tempfile.mkdtemp()); o = run(d, FAIL_HTTPS=1)
check("nao respondeu" in o and "Deixei o Tailscale como estava" in o and (d / "serve").read_text().strip() == "", "https nao responde (certificados desligados): desfaz sozinho")

d = Path(tempfile.mkdtemp()); (d / "serve").write_text("443 http://127.0.0.1:3000\n"); o = run(d, FAIL_SERVE=1)
check("login.tailscale.com/f/serve" in o and (d / "serve").read_text() == "443 http://127.0.0.1:3000\n", "Tailscale recusa (HTTPS nao liberado): mostra o link e nao mexe no resto")

d = Path(tempfile.mkdtemp()); o = run(d, PICO_DOWN=1)
check("nao responde em http://100.80.17.50:8097" in o and not (d / "serve").exists(), "PicoCluster fora do ar: recusa antes de tudo")

d = Path(tempfile.mkdtemp()); o = run(d, OLD=1)
check("Tailscale e antigo" in o, "Tailscale antigo: avisa")

d = Path(tempfile.mkdtemp()); (d / "serve").write_text("9443 http://100.80.17.50:8097\n"); o = run(d)
check("Nada a fazer" in o and "9443" in o, "ja ligado numa porta diferente: reconhece e nao duplica")

# colagem num terminal de verdade (bash interativo, colagem com bracketed paste)
d = Path(tempfile.mkdtemp()); e = env_for(d); e["TERM"] = "xterm"
pid, fd = pty.fork()
if pid == 0:
    os.execve("/bin/bash", ["bash", "--norc", "--noprofile", "-i"], e)
out = b""
def rd(t):
    global out
    end = time.time() + t
    while time.time() < end:
        r, _, _ = select.select([fd], [], [], 0.2)
        if r:
            try: out += os.read(fd, 65536)
            except OSError: return
rd(1); os.write(fd, b"\x1b[200~" + BLOCO.encode() + b"\x1b[201~"); rd(0.5); os.write(fd, b"\r"); rd(8); os.write(fd, b"exit\r"); rd(1)
txt = out.decode("utf8", "replace")
check("PRONTO: PicoCluster tambem em https://" in txt and "8443 http://100.80.17.50:8097" in (d / "serve").read_text(), "colado no terminal (bracketed paste) funciona")
sys.exit(1 if fails else 0)
