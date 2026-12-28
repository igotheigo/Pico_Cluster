"""Ponta a ponta (Chromium) - app leve na TV box com biblioteca grande: o Lobby nao baixa a biblioteca inteira, Jogos baixa uma vez so,
fundo animado economico (que para sozinho se a TV nao acompanhar), musica fabricada fora da linha da tela, vidro sem desfoque.
Sozinha: python tests/e2e_tv_leve.py [pasta_de_capturas]   |   todas, ao mesmo tempo: python tests/e2e.py"""
from e2e_base import *  # noqa: F401,F403

for i in range(150):
    (carts / ("leve_%03d.p8" % i)).write_text("pico-8 cartridge\nversion 42\n__lua__\n-- %s jogo %03d\n-- by teste\nx=%d\n" % ("zbam"[i % 4], i, i))
ADM = criar_admin(); varrer(ADM)
J = ADM.call("GET", "/api/games")["games"]
APP = (ROOT / "tests/app_falso.js").read_text()
FAV, LONGE = J[60], sorted(J, key=lambda g: g["title"].lower())[-1]
ADM.call("PUT", "/api/games/%s/state" % FAV["id"], {"favorite": True, "status": "jogando"})
IGUAL = """async () => { const a = (await (await fetch('/api/games', { headers: { 'X-PC': '1' } })).json()).games, b = PC.S.games;
  const n = o => JSON.stringify(Object.keys(o).sort().map(k => [k, o[k]])); return a.length === b.length && a.every((g, i) => n(g) === n(b[i])); }"""


def tema(p, t, **mais):
    p.evaluate("j => fetch('/api/me/prefs', { method: 'PUT', headers: { 'X-PC': '1', 'Content-Type': 'application/json' }, body: JSON.stringify(j) })", dict({"theme": t}, **mais)); p.wait_for_timeout(200)


def pagina(br, antes="", tv=True):
    cx = br.new_context(viewport={"width": 960, "height": 540}, service_workers="block")
    cx.add_init_script((APP if tv else "") + "\n" + antes); p = cx.new_page(); p.pedidos = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("request", lambda r: p.pedidos.append(r.url.split("/", 3)[3]) if "/api/" in r.url and "/cover" not in r.url else None)
    login(p, "igor", "segredo1"); return cx, p


def listas(p):
    return [u for u in p.pedidos if u.split("?")[0] == "api/games"]


with navegador() as (pw, br):
    # ---- Lobby sem a biblioteca inteira ----
    cx, p = pagina(br); p.wait_for_selector(".tv-row .card"); p.wait_for_timeout(500)
    check(listas(p) == [], "abrir o app na TV nao baixa a biblioteca inteira %s" % listas(p))
    n = p.evaluate("PC.S.games.length")
    check(p.evaluate("PC.S.parcial") and n < len(J), "a pagina so tem os jogos do Lobby (%d de %d)" % (n, len(J)))
    az = p.evaluate("[...document.querySelectorAll('.tv-row')].filter(s => s.querySelector('h2').textContent === 'Todos de A a Z').map(s => [...s.querySelectorAll('.card')].map(c => c.innerText))[0]")
    check(len(az) == 31 and "%d jogos" % len(J) in az[-1], "Todos de A a Z: 30 jogos e Ver todos com o total (%s)" % az[-1].replace("\n", " "))
    check(p.locator(".tv-row", has_text="Favoritos").locator("[data-game='%s']" % FAV["id"]).count() == 1, "favorito aparece no Lobby")
    # Favoritos sai do que o Lobby ja trouxe
    p.evaluate("location.hash = '#/favoritos'"); p.wait_for_selector("#gal .card")
    check(p.locator("#gal .card").count() == 1 and listas(p) == [], "Favoritos abre sem baixar a biblioteca")
    # ficha de jogo que nao esta no Lobby (nome da musica): busca so aquele jogo
    p.evaluate("location.hash = '#/jogo/%s'" % LONGE["id"]); p.wait_for_selector("#sheet.on")
    check(LONGE["title"].lower() in p.inner_text("#sh-name").lower() and listas(p) == [], "ficha de jogo fora do Lobby abre sozinha")
    p.click("[data-fav]"); p.wait_for_timeout(500); p.keyboard.press("Escape"); p.wait_for_selector("#sheet", state="detached")
    p.evaluate("location.hash = '#/lobby'"); p.wait_for_selector(".tv-row .card")
    check(p.locator(".tv-row", has_text="Favoritos").locator("[data-game='%s']" % LONGE["id"]).count() == 1 and listas(p) == [], "favoritar na ficha aparece na fileira Favoritos")
    # Jogos: uma vez so, e com os mesmos dados do PC
    p.evaluate("location.hash = '#/biblioteca'"); p.wait_for_function("document.querySelectorAll('#gal .card').length === 100")
    check(listas(p) == ["api/games?leve=1"], "Jogos baixa a biblioteca uma vez, no formato enxuto %s" % listas(p))
    check(p.evaluate(IGUAL), "os jogos ficam iguais aos da lista normal, campo por campo")
    p.evaluate("PC.focusEl(document.querySelectorAll('#gal .card')[92])"); p.wait_for_timeout(300)
    check(p.locator("#gal .card").count() == 136 and p.evaluate("document.activeElement === document.querySelectorAll('#gal .card')[92]"), "perto do fim entram mais 36 jogos, sem o foco pular")
    p.pedidos.clear()
    for h in ("lobby", "biblioteca", "favoritos", "lobby", "biblioteca"):
        p.evaluate("location.hash = '#/%s'" % h); p.wait_for_selector(".card"); p.wait_for_timeout(350)
    check(listas(p) == [] and not p.evaluate("PC.S.parcial"), "ir e voltar nao baixa de novo %s" % listas(p))
    # mudou no servidor: renomear em outro aparelho e favoritar em outro aparelho
    ADM.call("PATCH", "/api/admin/games/%s" % J[3]["id"], {"title": "000 Renomeado"}); ADM.call("PUT", "/api/games/%s/state" % J[4]["id"], {"favorite": True})
    p.evaluate("location.hash = '#/lobby'"); p.wait_for_function("document.body.innerText.includes('000 Renomeado')")
    check(p.evaluate("PC.S.games.find(g => g.id === '%s').favorite" % J[4]["id"]) and listas(p) == [], "favorito marcado em outro aparelho chega sem baixar a lista")
    p.evaluate("location.hash = '#/biblioteca'"); p.wait_for_function("(document.querySelector('#gal .card') || {}).innerText && document.querySelector('#gal').innerText.includes('000 Renomeado')")
    check(listas(p) == ["api/games?leve=1"], "biblioteca mudou no servidor: Jogos baixa de novo, uma vez")
    # ---- vidro sem desfoque ----
    for h, sel in (("lobby", ".tv-row .card"), ("biblioteca", "#gal .card"), ("ajustes", "#themes"), ("jogo/%s" % FAV["id"], "#sheet.on")):
        p.evaluate("location.hash = '#/%s'" % h); p.wait_for_selector(sel); p.wait_for_timeout(200)
        com = p.evaluate("[...document.querySelectorAll('#app *, #mplayer, #toast')].filter(e => { const s = getComputedStyle(e); return s.backdropFilter && s.backdropFilter !== 'none'; }).map(e => e.className)")
        check(com == [], "%s: nenhum vidro com desfoque na TV %s" % (h, com[:4]))
    cx.close()

    # ---- jogar um jogo e voltar: a lista tambem nao e baixada de novo ----
    cx, p = pagina(br); p.wait_for_selector(".tv-row .card"); p.reload(); p.wait_for_selector(".tv-row .card")
    p.evaluate("location.hash = '#/jogar/%s'" % FAV["id"]); p.wait_for_function("PicoPlayer.on"); p.wait_for_timeout(2500)
    check(p.evaluate("PicoPlayer.game.id") == FAV["id"], "joga direto do Lobby, sem a biblioteca inteira")
    p.evaluate("PicoPlayer.stop(false)"); p.wait_for_selector("#sheet.on", timeout=15000)
    check(listas(p) == [], "sair do jogo volta para a ficha sem baixar a biblioteca")
    cx.close()

    # ---- fundo animado ----
    cx, p = pagina(br); tema(p, "picocluster"); p.reload(); p.wait_for_selector(".tv-row .card"); p.wait_for_timeout(300)
    check(p.evaluate("__stars.state().animando") and p.evaluate("document.querySelector('#stars').width") == 960, "estrelas animadas, desenhadas em 1x")
    a = p.evaluate("__stars.pos()"); p.wait_for_timeout(1000); b = p.evaluate("__stars.pos()"); d = [b[i][1] - a[i][1] for i in range(len(a)) if b[i][1] > a[i][1]]
    check(20 < sum(d) / len(d) < 75, "a 30 por segundo as estrelas andam na mesma velocidade de antes (%.0f px/s)" % (sum(d) / len(d)))
    p.evaluate("location.hash = '#/jogo/%s'" % FAV["id"]); p.wait_for_selector("#sheet.on"); check(not p.evaluate("__stars.state().animando"), "ficha aberta: o fundo espera")
    p.keyboard.press("Escape"); p.wait_for_selector("#sheet", state="detached"); check(p.evaluate("__stars.state().animando"), "fechou a ficha: volta a animar")
    p.evaluate("location.hash = '#/ajustes'"); p.wait_for_selector("[data-dev=fundo]")
    check("Animado enquanto" in p.inner_text("#fundo-info") and p.get_attribute("[data-dev=fundo] [data-v=auto]", "aria-pressed") == "true", "Ajustes > Tela > Fundo animado comeca no Automatico")
    p.click("[data-dev=fundo] [data-v=off]"); check(not p.evaluate("__stars.state().animando") and "Parado nesta TV" in p.inner_text("#fundo-info"), "Parado: para na hora")
    p.screenshot(path=str(SHOTS / "tv-leve-fundo.png"))
    p.reload(); p.wait_for_selector("[data-dev=fundo]"); p.wait_for_timeout(300)
    check(not p.evaluate("__stars.state().animando") and p.evaluate("(() => { const d = document.querySelector('#stars').getContext('2d').getImageData(0, 0, 960, 540).data; return d.some(v => v > 0); })()"), "parado fica guardado, e as estrelas continuam desenhadas")
    p.click("[data-dev=fundo] [data-v=on]"); check(p.evaluate("__stars.state().animando"), "Ligado: anima")
    cx.close()
    # TV que nao acompanha: tela a ~20 por segundo
    cx, p = pagina(br, "(() => { const r = window.requestAnimationFrame.bind(window); let f = 0; window.requestAnimationFrame = c => window.__rapida ? r(c) : (setTimeout(() => r(c), 40), ++f); })();")
    p.wait_for_selector(".tv-row .card"); p.wait_for_timeout(500); check(p.evaluate("__stars.state().animando"), "TV lenta: comeca animado")
    p.wait_for_function("!__stars.state().animando", timeout=20000); q = p.evaluate("PC.fundo.lento()")
    check(q and q["tema"] == "picocluster" and q["q"] < 40, "TV lenta: o fundo para sozinho (%s imagens por segundo)" % (q and q["q"]))
    p.evaluate("location.hash = '#/ajustes'"); p.wait_for_selector("#fundo-info"); check("não acompanhou" in p.inner_text("#fundo-info"), "Ajustes explica por que parou")
    p.reload(); p.wait_for_selector("#fundo-info"); check(not p.evaluate("__stars.state().animando"), "na proxima abertura ja comeca parado")
    p.click("[data-dev=fundo] [data-v=on]"); p.wait_for_timeout(200); check(p.evaluate("__stars.state().animando"), "Ligado vale mesmo na TV lenta"); p.wait_for_timeout(7500)
    check(p.evaluate("__stars.state().animando"), "Ligado: nao para sozinho")
    p.click("[data-dev=fundo] [data-v=auto]"); check(p.evaluate("__stars.state().animando && !PC.fundo.lento()"), "Automatico de novo: mede outra vez")
    cx.close()
    # ---- musica: fabricada em outra linha; nada se mexe sozinho na TV ----
    cx, p = pagina(br); tema(p, "preto"); p.reload(); p.wait_for_selector(".card"); p.keyboard.press("ArrowDown"); p.mouse.click(3, 3)
    p.wait_for_function("PicoMusic.state().game", timeout=20000); p.wait_for_timeout(1200)
    check(p.evaluate("PicoMusic.state().linha") is True, "a musica do menu e fabricada fora da linha da tela")
    check(p.evaluate("document.getAnimations().filter(a => a.playState === 'running').length") == 0, "menu parado com musica: nenhuma animacao rodando")
    cx.close()
    cx, p = pagina(br, "window.Worker = undefined;"); p.wait_for_selector(".card"); p.mouse.click(3, 3); p.wait_for_function("PicoMusic.state().game", timeout=20000)
    check(p.evaluate("PicoMusic.state().dur") > 0 and not p.evaluate("PicoMusic.state().linha"), "sem Web Worker a musica toca do mesmo jeito")
    cx.close()
    # ---- fora da TV nada muda: desfoque, lista normal, uma lista so ao abrir ----
    cx, p = pagina(br, tv=False); p.pedidos.clear(); p.goto(URL + "/#/lobby"); p.reload(); p.wait_for_selector(".hero"); p.wait_for_timeout(500)
    check(listas(p) == ["api/games"], "PC e celular: abrir o app pede a lista uma vez, nao duas %s" % listas(p))
    check("blur" in p.evaluate("getComputedStyle(document.querySelector('.nav')).backdropFilter"), "PC e celular continuam com o vidro desfocado")
    p.evaluate("location.hash = '#/ajustes'"); p.wait_for_selector("#themes"); check(p.locator("[data-dev=fundo]").count() == 0, "a opcao Fundo animado so aparece na TV")
    cx.close()
check(not errors, "sem erros de JavaScript %s" % errors[:3])
terminar()
