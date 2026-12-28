"""Medida (nao e' teste): o PicoCluster na TV box com a biblioteca grande do Igor (16 mil cartuchos).
Um Chromium com o app Android de mentira (app_falso.js) e o processador freado imita a box; mostra quanto cada tela demora e quanto a
pagina fica travada. Os numeros servem para comparar antes e depois, nao para dizer quanto demora na box de verdade.
Uso: python tests/lab_grande.py [quantos_jogos=16000] [freio=8]"""
import json
import os
import random
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import e2e_fixture  # noqa: E402

N = int(sys.argv[1]) if len(sys.argv) > 1 else 16000
FREIO = float(sys.argv[2]) if len(sys.argv) > 2 else 8
base = Path(tempfile.mkdtemp(prefix="pc-lab-grande-"))
carts, pbin = e2e_fixture.build(base)
(pbin / "VERSAO.txt").write_text("0.2.6b\n")
random.seed(8)
A = "Super Tiny Dark Pixel Lost Magic Last Cosmic Little Neon Dungeon Ástro Ghost Iron Café Água Crystal Midnight".split()
B = "Quest Racer Hero Garden Tower Cave Runner Golf Ninja Wizard Snake Island Factory Knight Puzzle Coração Machine".split()
for i in range(N):
    t = "%s %s %d" % (random.choice(A), random.choice(B), i)
    (carts / ("%s-%d.p8" % (t.lower().replace(" ", "_"), i % 9))).write_text("pico-8 cartridge\nversion 42\n__lua__\n-- %s\n-- by autor%d\nx=%d\n" % (t, i % 900, i))
PORT = 8871
env = dict(os.environ, PICO_DATA=str(base / "data"), PICO_CARTS=str(carts), PICO_BIN=str(pbin), PORT=str(PORT), PYTHONPATH=str(ROOT), PICO_WATCH="0",
           PICO_MIN_TOKENS="0", PICO_BBS_SITE="http://127.0.0.1:9", PICO_BBS_CARTS="http://127.0.0.1:9")
srv = subprocess.Popen([sys.executable, str(ROOT / "app.py")], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
URL = "http://127.0.0.1:%d" % PORT
FALSO = (ROOT / "tests" / "app_falso.js").read_text()
VIGIA = "window.__lt = []; try { new PerformanceObserver(function (l) { l.getEntries().forEach(function (e) { __lt.push(e.duration); }); }).observe({ type: 'longtask', buffered: true }); } catch (e) {}"

try:
    for _ in range(240):
        try:
            urllib.request.urlopen(URL + "/healthz", timeout=1); break
        except Exception:
            time.sleep(.25)
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=["--enable-precise-memory-info", "--js-flags=--expose-gc"])
        cx = br.new_context(viewport={"width": 960, "height": 540}, device_scale_factor=2)      # como o WebView da Mi Box: 1080p, densidade 2
        rq = cx.request
        h = {"X-PC": "1"}
        rq.post(URL + "/api/setup", data={"username": "igor", "password": "segredo1"}, headers=h)
        for _ in range(600):
            r = rq.get(URL + "/api/games", headers=h); n = len(r.json()["games"])
            if n >= N:
                break
            time.sleep(1)
        g = r.json()["games"]
        for k in range(12):
            rq.put(URL + "/api/games/%s/state" % g[k * 97]["id"], data={"favorite": True, "status": "jogando"}, headers=h)
        print("jogos: %d · lista: %.1f MB (%.0f KB comprimida)" % (n, len(r.body()) / 1e6, 0 if "content-length" not in r.headers else int(r.headers["content-length"]) / 1e3))
        cx.add_init_script(FALSO); cx.add_init_script(VIGIA)
        p = cx.new_page(); p.on("pageerror", lambda e: print("ERRO", e))
        cdp = cx.new_cdp_session(p); cdp.send("Emulation.setCPUThrottlingRate", {"rate": FREIO})
        pedidos = []
        p.on("response", lambda r: pedidos.append(r.url.split("/", 3)[3]) if "/api/" in r.url and "/cover" not in r.url else None)

        def mede(nome, faz, espera, vezes=1):
            ts, tr = [], []
            for _ in range(vezes):
                p.evaluate("window.__lt && (__lt.length = 0)") if vezes and p.url.startswith("http") else None
                del pedidos[:]; t0 = time.time(); faz(); p.wait_for_function(espera, timeout=240000); ts.append(time.time() - t0); p.wait_for_timeout(700)
                lt = p.evaluate("window.__lt || []"); tr.append((sum(lt), max(lt or [0])))
            print("%-34s %6.2f s   travada: soma %5.0f ms, maior %5.0f ms   pedidos: %s" % (nome, statistics.median(ts), statistics.median([x[0] for x in tr]), max(x[1] for x in tr), " ".join(q.replace("api/", "") for q in pedidos)[:120]))

        LOBBY = "document.querySelectorAll('.tv-row .card').length > 5 && document.querySelector('#page').dataset.view === 'lobby'"
        JOGOS = "document.querySelectorAll('#gal .card').length >= 100"
        mede("abrir o app (Lobby)", lambda: p.goto(URL + "/"), LOBBY)
        mede("Lobby -> Jogos", lambda: p.evaluate("location.hash = '#/biblioteca'"), JOGOS)
        mede("Jogos -> Lobby", lambda: p.evaluate("location.hash = '#/lobby'"), LOBBY)
        mede("Lobby -> Favoritos", lambda: p.evaluate("location.hash = '#/favoritos'"), "document.querySelectorAll('#gal .card').length > 5")
        p.evaluate("location.hash = '#/lobby'"); p.wait_for_function(LOBBY, timeout=240000); p.wait_for_timeout(1500)
        mede("abrir a ficha de um jogo", lambda: p.evaluate("document.querySelector('.tv-row .card').click()"), "!!document.querySelector('#sheet.on [data-play]')")
        mede("fechar a ficha (volta ao Lobby)", lambda: p.keyboard.press("Escape"), "!document.querySelector('#sheet') && " + LOBBY)
        p.evaluate("location.hash = '#/biblioteca'"); p.wait_for_function(JOGOS, timeout=240000); p.wait_for_timeout(1500)

        def seta(k):
            t = p.evaluate("""k => new Promise(ok => { var a = document.activeElement, t0 = performance.now();
                var ev = new KeyboardEvent('keydown', { key: k, code: k, bubbles: true, cancelable: true }); (a || document.body).dispatchEvent(ev);
                requestAnimationFrame(() => requestAnimationFrame(() => ok([performance.now() - t0, document.activeElement !== a]))); })""", k)
            p.wait_for_timeout(60); return t
        ts = [seta(k) for k in ["ArrowDown"] * 4 + ["ArrowRight", "ArrowDown", "ArrowLeft", "ArrowDown"] * 6]
        piores = sorted(range(len(ts)), key=lambda i: -ts[i][0])[:4]; print("   setas mais lentas:", ", ".join("%dª %d ms" % (i + 1, ts[i][0]) for i in piores))
        print("andar com o controle em Jogos       mediana %4.0f ms, pior %4.0f ms por seta (%d de %d andaram)" % (statistics.median(t[0] for t in ts), max(t[0] for t in ts), sum(t[1] for t in ts), len(ts)))
        cdp.send("HeapProfiler.collectGarbage"); m = p.evaluate("performance.memory.usedJSHeapSize")
        print("memoria do programa da pagina: %.0f MB · elementos na tela: %d" % (m / 1e6, p.evaluate("document.querySelectorAll('*').length")))
        br.close()
finally:
    srv.terminate(); shutil.rmtree(base, ignore_errors=True)
