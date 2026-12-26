"""Laboratorio (a mao): jogo de verdade no FAKE-08, dentro do PicoCluster como na TV, com o processador da pagina freado N vezes.
Mostra a velocidade do jogo (100% = normal) e quanto do tempo ficou sem som. Uso: python tests/lab_fake08.py /tmp/x CARTUCHO.p8.png 1,8,12,16 [seg]"""
import re
import shutil
import sys
from pathlib import Path

CART, FREIOS, SEG = Path(sys.argv[2]), [float(x) for x in sys.argv[3].split(",")], int(sys.argv[4]) if len(sys.argv) > 4 else 12
from e2e_base import *  # noqa: E402,F401,F403

shutil.copy(CART, carts / CART.name)
ADM = criar_admin(); varrer(ADM)
TV = "window.PicoApp = {endereco: function () { return 'x'; }, versao: function () { return '1.3'; }, salvar: function () {}, trocar: function () {}, insets: function () { return '0,0,0,0'; }, tv: function () { return true; }};"
JS = (ROOT / "static/corehost.js").read_text()


def freada(n):
    """O freio do Chrome so vale para a pagina: aqui o emulador (Web Worker) tambem fica n vezes mais lento."""
    j = JS
    for a, b in (("M._retro_run(); acc", "freia(function () { M._retro_run(); }); acc"), ("if (n) img = imagem();", "if (n) img = freia(imagem);"), ("d = gera(m.n);", "d = freia(function () { return gera(m.n); });")):
        assert j.count(a) == 1, a
        j = j.replace(a, b)
    return ("var __d = 0; function freia(f) { var t = performance.now(), r = f(); __d += (performance.now() - t) * %g; var a = performance.now(); while (performance.now() - a < __d); __d -= performance.now() - a; return r; }\n" % (n - 1)) + j


with sync_playwright() as pw:
    br = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
    for fr in FREIOS:
        cx = br.new_context(viewport={"width": 960, "height": 540}, service_workers="block"); cx.add_init_script(TV)
        cx.route("**/static/corehost.js", (lambda f: lambda r: r.fulfill(content_type="text/javascript", body=freada(f)))(fr))
        p = cx.new_page(); login(p, "igor", "segredo1")
        gid = p.evaluate("n => fetch('/api/games').then(r => r.json()).then(j => j.games.filter(g => !/^(Celeste Classic|Dank Tomb|Driftmania)$/.test(g.title)).map(g => [g.id, g.title, g.relpath || '', g.size || 0]))", CART.name)
        gid = p.evaluate("async n => { const a = (await (await fetch('/api/games')).json()).games; for (const g of a) { const r = await fetch('/api/games/' + g.id + '/cart'); if (r.headers.get('X-Cart-Name') === n) return g.id; } return null; }", re.sub(r"[^A-Za-z0-9._-]", "_", CART.name))
        p.evaluate("id => fetch('/api/games/' + id + '/state', {method: 'PUT', headers: {'X-PC': '1', 'Content-Type': 'application/json'}, body: JSON.stringify({core: 'fake08'})})", gid)
        p.goto(URL + "/#/jogo/" + gid); p.reload(); p.wait_for_selector("#sheet.on [data-play]"); p.wait_for_timeout(300); p.click("#sheet [data-play]")
        f = None
        for _ in range(80):
            f = [x for x in p.frames if "/frame/core.html" in x.url]
            if f and f[0].evaluate("!!window.__ready"):
                break
            p.wait_for_timeout(250)
        f = f[0]; f.evaluate("p8_create_audio_context()")
        cx.new_cdp_session(p).send("Emulation.setCPUThrottlingRate", {"rate": fr})
        # joga: aperta O/X e anda, como quem sai do menu e joga
        f.evaluate("() => { let k = 0; setInterval(() => { k++; pico8_buttons[0] = (k % 6 === 0 ? 48 : 0) | (k % 24 < 10 ? 2 : k % 24 > 14 ? 1 : 0); }, 100); }")
        p.evaluate("PicoPlayer.written = []"); p.wait_for_timeout(6000)
        a = f.evaluate("[__pcCore.frames, __pcAudio.vazio || 0, performance.now(), __pcCore.faltas]"); p.wait_for_timeout(SEG * 1000)
        b = f.evaluate("[__pcCore.frames, __pcAudio.vazio || 0, performance.now(), __pcCore.faltas, __pcCore.uso, __pcAudio.rate, __pcCore.modo || '']")
        dt = (b[2] - a[2]) / 1000
        print("%-34s freio x%-3g velocidade %3.0f%%  sem som %4.1f%% do tempo  faltas %d  emulador ocupado %3.0f%%  %s" % (CART.name[:34], fr, (b[0] - a[0]) / dt / 60 * 100, (b[1] - a[1]) / b[5] / dt * 100, b[3] - a[3], b[4] * 100, b[6]), flush=True)
        cx.close()
    br.close()
