"""Gera picocluster-bloco.txt a partir de instalar.sh e confere as regras do bloco colavel."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
src = (HERE / "instalar.sh").read_text()
body = "\n".join(l for l in src.splitlines() if not l.startswith("# shellcheck"))
block = "# PicoCluster - instala o servico na VM (porta 8097 no Tailscale). Cole tudo e de Enter.\nbash <<'INSTALAR'\n" + body.rstrip("\n") + "\nINSTALAR\n"
errs = []
if any(ord(c) > 127 for c in block): errs.append("caractere nao ASCII")
if "!" in block: errs.append("contem !")
if "\t" in block: errs.append("contem TAB")
if "\r" in block: errs.append("contem CR")
long = [i + 1 for i, l in enumerate(block.splitlines()) if len(l) > 200]
if long: errs.append("linhas > 200: %s" % long)
if len(block.encode()) >= 25000: errs.append("bloco grande demais: %d" % len(block.encode()))
if block.count("\nINSTALAR\n") != 1: errs.append("marcador INSTALAR repetido no corpo")
if body.strip() not in block: errs.append("corpo diferente do script")
if errs:
    print("RECUSADO:", "; ".join(errs)); sys.exit(1)
(HERE / "picocluster-bloco.txt").write_text(block)
print("ok: %d bytes, %d linhas" % (len(block.encode()), block.count("\n")))
