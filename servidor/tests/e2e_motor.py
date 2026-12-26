"""Ponta a ponta (Chromium) - o MOTOR dos emuladores (static/corehost.js): linha separada, som sob demanda, pausa, plano B e save state pesado.
Sozinha: python tests/e2e_motor.py [pasta_de_capturas]   |   todas, ao mesmo tempo: python tests/e2e.py"""
from e2e_base import *  # noqa: F401,F403

ADM = criar_admin()
(carts / "motor.p8").write_text(e2e_fixture.motor_cart())
varrer(ADM)
JS = (ROOT / "static/corehost.js").read_text()
PASSO = "M._retro_run(); acc"
assert JS.count(PASSO) == 1
# aparelho lento de mentira: cada quadro do jogo leva 30 ms (o certo seria caber em 16,7): o jogo fica a uns 55%
LENTO = JS.replace(PASSO, "{ var z = performance.now(); M._retro_run(); while (performance.now() - z < 30); } acc")
TV = "window.PicoApp = {endereco: function () { return 'x'; }, versao: function () { return '1.3'; }, salvar: function () {}, trocar: function () {}, insets: function () { return '0,0,0,0'; }, tv: function () { return true; }};"
PICO = "(() => { let m = 0; for (const v of __pcAudio.buf) m = Math.max(m, Math.abs(v)); return m; })()"
MUDO = "(() => { let n = 0, pior = 0; for (const v of __pcAudio.buf) { n = v === 0 ? n + 1 : 0; pior = Math.max(pior, n); } return pior / __pcAudio.src; })()"   # maior trecho mudo do ultimo segundo
VERDE = "(() => { const d = document.getElementById('canvas').getContext('2d').getImageData(3, 3, 1, 1).data; return d[1] > 180 && d[0] < 80; })()"


def abre(br, core="fake08", js=None, antes="", tv=True):
    cx = br.new_context(viewport={"width": 960, "height": 540}, service_workers="block"); p = cx.new_page()
    p.on("pageerror", lambda e: errors.append(str(e)))
    if tv:
        cx.add_init_script(TV)
    if antes:
        cx.add_init_script(antes)
    if js:
        cx.route("**/static/corehost.js", lambda r: r.fulfill(content_type="text/javascript", body=js))
    login(p, "igor", "segredo1")
    gid = p.evaluate("fetch('/api/games').then(r => r.json()).then(j => j.games.find(g => /motor/i.test(g.title)).id)")
    p.evaluate("([id, core]) => fetch('/api/games/' + id + '/state', {method: 'PUT', headers: {'X-PC': '1', 'Content-Type': 'application/json'}, body: JSON.stringify({core: core})})", [gid, core])
    p.goto(URL + "/#/jogo/" + gid); p.reload(); p.wait_for_selector("#sheet.on [data-play]"); p.wait_for_timeout(300); p.click("#sheet [data-play]")
    f = None
    for _ in range(80):
        f = [x for x in p.frames if "/frame/core.html" in x.url]
        if f and f[0].evaluate("!!(window.__pcCore && (__pcCore.ready || __pcCore.error))"):
            break
        p.wait_for_timeout(250)
    f[0].evaluate("p8_create_audio_context()")
    return cx, p, f[0]


def mede(p, f, seg=5):
    a = f.evaluate("[__pcCore.frames, __pcAudio.vazio, performance.now()]"); p.wait_for_timeout(seg * 1000)
    b = f.evaluate("[__pcCore.frames, __pcAudio.vazio, performance.now(), __pcAudio.rate]"); dt = (b[2] - a[2]) / 1000
    return (b[0] - a[0]) / dt / 60, (b[1] - a[1]) / b[3] / dt


with navegador() as (pw, br):
    for core in ("fake08", "retro8"):
        cx, p, f = abre(br, core)
        p.wait_for_timeout(2500); vel, falta = mede(p, f, 3)
        check(f.evaluate("__pcCore.modo") == "separado" and not f.evaluate("__pcCore.error"), "%s roda numa linha separada (Web Worker)" % core)
        check(vel > 0.8 and falta < 0.02 and f.evaluate(PICO) > 0.02, "%s: jogo inteiro e som sem buraco (velocidade %.0f%%, sem som %.1f%%)" % (core, vel * 100, falta * 100))
        cx.close()
    # ---------- aparelho lento: o jogo atrasa, a musica nao ----------
    for core in ("fake08", "retro8"):
        cx, p, f = abre(br, core, LENTO)
        p.wait_for_timeout(5000); vel, falta = mede(p, f, 6)
        check(0.25 < vel < 0.75, "%s em aparelho lento: o jogo fica lento, sem travar (%.0f%%)" % (core, vel * 100))
        check(falta < 0.02 and f.evaluate(PICO) > 0.02 and f.evaluate(MUDO) < 0.05, "%s em aparelho lento: o som continua inteiro (sem som %.1f%% do tempo, maior mudo %.0f ms)" % (core, falta * 100, f.evaluate(MUDO) * 1000))
        if core == "fake08":
            inf = p.evaluate("JSON.parse(localStorage.getItem('pc.tvsom.info') || '{}')")
            check(inf.get("nucleo") and inf.get("modo") == "separado" and 25 < inf.get("vel", 0) < 75 and inf.get("carga", 0) > 80, "TV: anota velocidade e ocupacao do ultimo jogo (%s)" % inf)
            menu_open(p); p.click("[data-pl=exit]"); p.wait_for_selector("#sheet.on", timeout=15000)
            check(True, "da para sair do jogo mesmo com o emulador no limite")
        cx.close()
    # ---------- pausar, esconder e voltar ----------
    cx, p, f = abre(br); p.wait_for_timeout(1500)
    menu_open(p); p.wait_for_timeout(500); a = f.evaluate("[__pcCore.frames, __pcAudio.ctx.state]"); p.wait_for_timeout(700); b = f.evaluate("__pcCore.frames")
    menu_close(p); p.wait_for_timeout(1500); vel, falta = mede(p, f, 2)
    check(b - a[0] <= 1 and a[1] == "suspended" and vel > 0.8 and falta < 0.02, "menu Home: jogo e som param e voltam juntos (parado %d quadros, som %s, depois %.0f%%)" % (b - a[0], a[1], vel * 100))
    f.evaluate("() => { Object.defineProperty(document, 'hidden', {value: true, configurable: true}); document.dispatchEvent(new Event('visibilitychange')); }"); p.wait_for_timeout(500)
    a = f.evaluate("[__pcCore.frames, __pcAudio.ctx.state]"); p.wait_for_timeout(700); b = f.evaluate("__pcCore.frames")
    f.evaluate("() => { delete document.hidden; document.dispatchEvent(new Event('visibilitychange')); }"); p.wait_for_timeout(1500); vel, falta = mede(p, f, 2)
    check(b - a[0] <= 1 and a[1] == "suspended" and vel > 0.8 and falta < 0.02, "tela escondida: congela sem gastar processador, e volta (parado %d, som %s, depois %.0f%%)" % (b - a[0], a[1], vel * 100))
    # ---------- save state de jogo grande: carregar varias vezes (a limpeza de memoria do Lua derrubava a pagina, ao acaso) ----------
    check(f.evaluate(VERDE), "memcpy com areas sobrepostas (rolar a tela) da o resultado do PICO-8")
    p.evaluate("PicoPlayer.saveState('1').then(() => 1)")
    ok = 0
    for i in range(8):
        try:
            p.evaluate("PicoPlayer.loadState('1').then(() => 1)"); n = f.evaluate("__pcCore.frames"); p.wait_for_timeout(500)
            ok += 1 if f.evaluate("__pcCore.frames") > n + 10 and f.evaluate(VERDE) and not f.evaluate("__pcCore.error") else 0
        except Exception as e:   # noqa: BLE001
            print("carregar", i, str(e)[:120]); break
    check(ok == 8, "save state com centenas de funcoes carrega 8 vezes seguidas e o jogo continua (%d de 8)" % ok)
    cx.close()
    # ---------- plano B: navegador que nao deixa usar a linha separada ----------
    quebrado = "(() => { const W = window.Worker; window.Worker = function () { return new W('/static/nao-existe.js'); }; })();"
    for nome, antes in (("sem Web Worker", "window.__pcSemWorker = true;"), ("Web Worker que nao abre", quebrado)):
        cx, p, f = abre(br, "fake08", None, antes); p.wait_for_timeout(2500); vel, falta = mede(p, f, 3)
        p.evaluate("PicoPlayer.saveState('2').then(() => 1)"); p.evaluate("PicoPlayer.loadState('2').then(() => 1)"); p.wait_for_timeout(300)
        check(f.evaluate("__pcCore.modo") == "junto" and vel > 0.5 and f.evaluate(PICO) > 0.02 and not f.evaluate("__pcCore.error"),
              "%s: roda na propria pagina, com som e save state (velocidade %.0f%%, sem som %.1f%%)" % (nome, vel * 100, falta * 100))
        cx.close()

terminar()
