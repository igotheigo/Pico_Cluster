"""Testes de ponta a ponta (Chromium), em partes que rodam ao mesmo tempo, cada uma com o seu servidor (tests/e2e_<parte>.py).
Uso:  python tests/e2e.py [pasta_de_capturas] [--so parte1,parte2] [-j N]
      python tests/e2e_offline.py [pasta]      (uma parte so, mostrando cada linha)
Partes: principal, controles, contas_tv, loja, nucleos, offline, grande, musica, motor, nativo, tv_leve (ver e2e_base.PARTES)."""
import os
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
PARTES = ["principal", "controles", "contas_tv", "loja", "nucleos", "offline", "grande", "musica", "motor", "nativo", "tv_leve"]   # mesma lista do e2e_base (sem importa-lo: ele sobe servidor)
# as mais demoradas primeiro, para a fila andar melhor com 2 de cada vez
ORDEM = ["principal", "grande", "nucleos", "motor", "nativo", "offline", "controles", "musica", "contas_tv", "tv_leve", "loja"]


def main(argv):
    args, so, jobs = [], None, int(os.environ.get("PC_E2E_JOBS", "2"))
    it = iter(argv)
    for a in it:
        if a == "--so":
            so = next(it).split(",")
        elif a == "-j":
            jobs = int(next(it))
        else:
            args.append(a)
    pasta = Path(args[0]) if args else Path(tempfile.mkdtemp(prefix="pc-e2e-"))
    partes = [p for p in ORDEM if so is None or p in so]
    desconhecidas = [p for p in (so or []) if p not in PARTES]
    if desconhecidas:
        print("partes que nao existem:", desconhecidas, "| existem:", PARTES); return 2
    t0 = time.time()

    def roda(p):
        log = pasta / ("%s.log" % p)
        (pasta / p).mkdir(parents=True, exist_ok=True)
        ini = time.time()
        with open(log, "w") as f:
            r = subprocess.run([sys.executable, str(HERE / ("e2e_%s.py" % p)), str(pasta / p)], stdout=f, stderr=subprocess.STDOUT, cwd=str(HERE.parent))
        linhas = log.read_text(errors="replace").splitlines()
        ok = sum(1 for l in linhas if l.startswith("OK "))
        falhas = [l for l in linhas if l.startswith("FALHA")]
        quebrou = (r.returncode != 0 and not falhas) or any(l.startswith("Traceback") for l in linhas)
        print("%-10s %3d OK  %2d FALHA%s  (%ds)" % (p, ok, len(falhas), "  ERRO (ver %s)" % log if quebrou else "", time.time() - ini), flush=True)
        return p, ok, falhas, quebrou, linhas

    with ThreadPoolExecutor(max_workers=max(1, jobs)) as ex:
        res = list(ex.map(roda, partes))
    tot_ok = sum(r[1] for r in res); tot_f = sum(len(r[2]) for r in res); erros = [r for r in res if r[3]]
    for p, _, falhas, quebrou, linhas in res:
        for l in falhas:
            print("  [%s] %s" % (p, l))
        if quebrou:
            print("  [%s] parou com erro:\n    " % p + "\n    ".join(linhas[-12:]))
    print("\nTOTAL: %d OK, %d FALHA, %d parte(s) com erro, %ds  (capturas e logs em %s)" % (tot_ok, tot_f, len(erros), time.time() - t0, pasta))
    return 1 if tot_f or erros else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
