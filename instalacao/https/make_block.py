"""Gera https-bloco.txt a partir de https.sh e confere as regras do bloco colavel."""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
body = (HERE / "https.sh").read_text()
block = "# PicoCluster - liga o endereco https pelo Tailscale (so no Tailscale). Cole tudo e de Enter.\nbash <<'INSTALAR'\n" + body.rstrip("\n") + "\nINSTALAR\n"
errs = []
if any(ord(c) > 127 for c in block): errs.append("caractere nao ASCII")
if "!" in block: errs.append("contem !")
if "\t" in block: errs.append("contem TAB")
if "\r" in block: errs.append("contem CR")
long = [i + 1 for i, l in enumerate(block.splitlines()) if len(l) > 200]
if long: errs.append("linhas > 200: %s" % long)
if len(block.encode()) >= 25000: errs.append("grande demais")
if block.count("\nINSTALAR\n") != 1: errs.append("marcador repetido")
if errs:
    print("RECUSADO:", "; ".join(errs)); sys.exit(1)
(HERE / "https-bloco.txt").write_text(block)
print("ok: %d bytes, %d linhas" % (len(block.encode()), block.count("\n")))
