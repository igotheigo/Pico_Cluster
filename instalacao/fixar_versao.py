"""Fixa no instalar.sh o commit (REV) e o manifesto sha256 dos arquivos do servidor nesse commit. Uso: python fixar_versao.py [commit]"""
import hashlib
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
rev = subprocess.check_output(["git", "-C", str(HERE), "rev-parse", sys.argv[1] if len(sys.argv) > 1 else "HEAD"], text=True).strip()
names = subprocess.check_output(["git", "-C", str(HERE.parent), "ls-tree", "-r", "--name-only", rev, "--",
                                 "servidor/app.py", "servidor/cartinfo.py", "servidor/bbs.py", "servidor/requirements.txt", "servidor/Dockerfile", "servidor/pc", "servidor/static"], text=True).split()
lines = []
for n in sorted(names):
    data = subprocess.check_output(["git", "-C", str(HERE.parent), "show", "%s:%s" % (rev, n)])
    lines.append("%s  %s" % (hashlib.sha256(data).hexdigest(), n[len("servidor/"):]))
p = HERE / "instalar.sh"
s = p.read_text()
s = re.sub(r"^REV=[0-9a-f]+$", "REV=" + rev, s, count=1, flags=re.M)
s = re.sub(r"(<<'MANIFESTO'\n).*?(\nMANIFESTO\n)", lambda m: m.group(1) + "\n".join(lines) + m.group(2), s, count=1, flags=re.S)
p.write_text(s)
print("REV", rev[:7], "-", len(lines), "arquivos")
