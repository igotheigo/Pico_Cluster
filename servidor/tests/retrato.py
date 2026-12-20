"""Retrato da tela: para cada tela x tema x tamanho, guarda a arvore de elementos com o estilo calculado de cada um.
Serve para mexer no codigo por dentro (separar arquivos, reorganizar CSS) e provar que NADA mudou na tela:
    python tests/retrato.py antes.json      (com o codigo antigo)
    python tests/retrato.py depois.json     (com o codigo novo)
    python tests/compara_retrato.py antes.json depois.json
Numeros nos textos viram '#' (tempo jogado, datas) e o aviso (toast) fica de fora."""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e2e_fixture  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "retrato.json")
TEMAS = ["preto", "branco", "picocluster", "candy", "sun", "aurora", "1996"]
PAGINAS = ["lobby", "biblioteca", "busca", "favoritos", "admin", "ajustes"]

PROPS = ["display", "position", "visibility", "opacity", "color", "background-color", "background-image", "background-size", "background-position",
         "font-family", "font-size", "font-weight", "font-style", "letter-spacing", "text-transform", "line-height", "text-align", "text-shadow",
         "white-space", "border-top", "border-right", "border-bottom", "border-left", "border-radius", "box-shadow", "outline", "padding", "margin",
         "transform", "filter", "backdrop-filter", "z-index", "overflow-x", "overflow-y", "cursor", "pointer-events", "grid-template-columns",
         "flex-direction", "flex-wrap", "gap", "justify-content", "align-items", "transition-property", "transition-duration", "animation-name",
         "image-rendering", "object-fit", "aspect-ratio", "stroke", "stroke-width", "fill"]
PSEUDO = ["content", "display", "background-color", "background-image", "width", "height", "color", "border-top", "box-shadow", "transform"]

JS = """([props, pseudo]) => {
  document.getAnimations().forEach(a => { try { a.pause(); a.currentTime = 0; } catch (e) {} });   // animacoes (equalizador, girando) no quadro 0
  const out = [];
  const norm = s => (s || '').replace(/\\d+/g, '#').replace(/\\s+/g, ' ').trim().slice(0, 40);
  const walk = (el, depth) => {
    if (el.id === 'toast' || el.tagName === 'SCRIPT' || el.tagName === 'STYLE' || el.tagName === 'HEAD') return;
    const cs = getComputedStyle(el), r = el.getBoundingClientRect();
    const own = Array.from(el.childNodes).filter(n => n.nodeType === 3).map(n => n.textContent).join(' ');
    const attrs = Array.from(el.attributes).filter(a => /^(data-|aria-|role$|class$|id$|type$|disabled$|hidden$|checked$)/.test(a.name))
      .map(a => a.name + '=' + norm(a.value)).sort().join(' ');
    const e = { d: depth, t: el.tagName.toLowerCase(), a: attrs, x: norm(own), r: [r.x, r.y, r.width, r.height].map(v => Math.round(v)), s: {} };
    props.forEach(p => { e.s[p] = cs.getPropertyValue(p); });
    for (const ps of ['::before', '::after']) {
      const c = getComputedStyle(el, ps);
      if (c.content && c.content !== 'none' && c.content !== 'normal') e.s[ps] = pseudo.map(p => c.getPropertyValue(p)).join(' | ');
    }
    out.push(e);
    for (const ch of el.children) walk(ch, depth + 1);
  };
  walk(document.documentElement, 0);
  return out;
}"""


def main():
    base = Path(tempfile.mkdtemp())
    carts, pbin = e2e_fixture.build(base)
    (pbin / "VERSAO.txt").write_text("0.2.5g\n")
    port, bbs = 8799, e2e_fixture.fake_bbs(base / "bbs")
    env = dict(os.environ, PICO_MIN_TOKENS="0", PICO_BBS_SITE="http://127.0.0.1:%d" % bbs, PICO_BBS_CARTS="http://127.0.0.1:%d/carts" % bbs, PICO_DATA=str(base / "data"),
               PICO_CARTS=str(carts), PICO_BIN=str(pbin), PORT=str(port), PYTHONPATH=str(ROOT))
    srv = subprocess.Popen([sys.executable, str(ROOT / "app.py")], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = "http://127.0.0.1:%d" % port
    for _ in range(60):
        try:
            urllib.request.urlopen(url + "/healthz", timeout=1)
            break
        except Exception:
            time.sleep(.25)
    shots, errs = {}, []
    try:
        with sync_playwright() as pw:
            br = pw.chromium.launch()

            def snap(p, key):
                p.wait_for_timeout(900)
                shots[key] = p.evaluate(JS, [PROPS, PSEUDO])

            tamanhos = [("cel", dict(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)),
                        ("pc", dict(viewport={"width": 1280, "height": 800})),
                        ("deitado", dict(viewport={"width": 844, "height": 390}, has_touch=True, is_mobile=True))]
            for tag, opts in tamanhos:
                c = br.new_context(reduced_motion="reduce", **opts)
                p = c.new_page()
                p.on("pageerror", lambda e: errs.append(str(e)))
                p.goto(url)
                p.wait_for_selector("#auth")
                p.fill("#u", "igor"); p.fill("#p", "segredo1")
                if p.locator("#p2").count():
                    p.fill("#p2", "segredo1")
                p.click("button[type=submit]"); p.wait_for_selector(".nav")
                temas = TEMAS if tag != "deitado" else ["preto", "1996"]
                for t in temas:
                    p.evaluate("t => fetch('/api/me/prefs', {method: 'PUT', headers: {'X-PC': '1', 'Content-Type': 'application/json'}, body: JSON.stringify({theme: t})})", t)
                    p.goto(url + "/#/lobby"); p.reload(); p.wait_for_selector(".nav")
                    for pg in (PAGINAS if tag != "deitado" else ["biblioteca"]):
                        p.goto(url + "/#/" + pg); p.wait_for_timeout(300)
                        snap(p, "%s/%s/%s" % (tag, t, pg))
                    p.goto(url + "/#/biblioteca"); p.wait_for_selector(".grid .card")
                    p.locator(".card", has_text="Freecell").first.click(); p.wait_for_selector("#sheet.on")
                    snap(p, "%s/%s/jogo" % (tag, t))
                    if t in ("preto", "1996", "aurora") and tag != "pc":
                        p.goto(url + "/#/biblioteca"); p.wait_for_selector(".grid .card")
                        p.locator(".card", has_text="Freecell").first.click(); p.wait_for_selector("#sheet.on")
                        p.click("#sheet [data-play]"); p.wait_for_timeout(2500)
                        snap(p, "%s/%s/jogando" % (tag, t))
                        p.click("#player .hbtn[data-pl=home]"); p.wait_for_selector("#player .homemenu.on")
                        snap(p, "%s/%s/menu" % (tag, t))
                        for pg in ("filter", "ctl"):
                            p.click("#player [data-pl=pg-%s]" % pg)
                            snap(p, "%s/%s/menu-%s" % (tag, t, pg))
                            p.click("#player .hm-back"); p.wait_for_timeout(300)
                        p.evaluate("() => { Object.assign(PicoPlayer.dev, {turbo: 'add', style: 'translucido'}); PicoPlayer.applyDev(); }")
                        p.click("#player .hm-go")
                        snap(p, "%s/%s/turbo" % (tag, t))
                        p.evaluate("() => { Object.assign(PicoPlayer.dev, {turbo: 'off', style: 'transparente'}); PicoPlayer.applyDev(); }")
                        p.click("#player .hbtn[data-pl=home]"); p.wait_for_selector("#player .homemenu.on")
                        p.click("[data-pl=exit]"); p.wait_for_timeout(1200)
                if tag == "pc":
                    for t in ("preto", "1996"):
                        p.evaluate("t => fetch('/api/me/prefs', {method: 'PUT', headers: {'X-PC': '1', 'Content-Type': 'application/json'}, body: JSON.stringify({theme: t})})", t)
                        p.goto(url + "/#/biblioteca"); p.reload(); p.wait_for_selector("[data-upload]")
                        p.click("[data-upload]")
                        snap(p, "pc/%s/enviar" % t)
                        p.keyboard.press("Escape"); p.goto(url + "/#/ajustes"); p.reload(); p.wait_for_selector("#themes")
                c.close()
            br.close()
    finally:
        srv.terminate()
    OUT.write_text(json.dumps(shots))
    print("%d telas, %d elementos -> %s; erros de JS: %s" % (len(shots), sum(len(v) for v in shots.values()), OUT, errs[:3]))


if __name__ == "__main__":
    main()
