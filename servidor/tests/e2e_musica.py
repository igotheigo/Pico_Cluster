"""Ponta a ponta (Chromium) - musica dos cartuchos (pedidos do Igor, 20/12/2026): todas as musicas de cada cartucho, sorteio que
evita as recentes, repetir 1x/2x/3x/5x/sem parar e troca sozinha, pilula centralizada (no celular no topo), nome comprido
passando dentro da pilula, tocar na pilula abre o jogo.
Sozinha: python tests/e2e_musica.py [pasta_de_capturas]   |   todas, ao mesmo tempo: python tests/e2e.py"""
from e2e_base import *  # noqa: F401,F403

LONGO = "Uma Aventura Muito Longa Pelas Cavernas Esquecidas do Reino"
for i in range(3):   # 3 cartuchos com 2 musicas cada (loop de 8,5 s e loop de 12,7 s)
    (carts / ("duas%d.p8" % i)).write_text("pico-8 cartridge\nversion 42\n__lua__\n-- duas musicas %d\n-- by teste\n__sfx__\n00100000" % i + "1e350" * 32 +
                                           "\n__music__\n01 00414243\n02 00414243\n00 41424344\n01 00414243\n00 00414243\n02 00414243\n")
ADM = criar_admin(); varrer(ADM)
musicais = [g for g in ADM.call("GET", "/api/games")["games"] if "musica" in g["tags"]]
check(len(musicais) >= 4, "cartuchos com musica na biblioteca (%d)" % len(musicais))
for g in musicais:   # nomes compridos para testar o letreiro
    if g["title"].startswith("Duas Musicas"):
        ADM.call("PATCH", "/api/admin/games/" + g["id"], {"title": LONGO + " " + g["title"][-1], "author": "Autora Com Nome Grande"})


def estado(p):
    return p.evaluate("PicoMusic.state()")


def comeca(p):
    p.mouse.click(5, 300); p.wait_for_function("PicoMusic.state().game", timeout=10000); p.wait_for_timeout(600)


with navegador() as (pw, br):
    # ---------- celular em pe: pilula no topo, centralizada, sem cobrir o titulo ----------
    for tema in ("preto", "branco", "1996", "picocluster"):
        cl = br.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)
        p = cl.new_page(); p.on("pageerror", lambda e: errors.append(str(e))); login(p, "igor", "segredo1")
        p.evaluate("fetch('/api/me/prefs',{method:'PUT',headers:{'X-PC':'1','Content-Type':'application/json'},body:JSON.stringify({theme:'%s', music_repeat: 2})})" % tema)
        p.goto(URL + "/#/biblioteca"); p.reload(); p.wait_for_selector("#gal .card"); comeca(p)
        bx = p.locator("#mplayer").bounding_box(); h1 = p.locator("#page h1").bounding_box()
        check(bx["y"] < 40 and abs(bx["x"] + bx["width"] / 2 - 195) < 2, "celular: pilula no topo e no centro (%s: %s)" % (tema, bx))
        check(bx["width"] <= 331, "pilula nao cresce com nome comprido (%.0f px)" % bx["width"])
        check(h1["y"] >= bx["y"] + bx["height"] + 4, "titulo da tela nao fica embaixo da pilula (%s)" % tema)
        p.screenshot(path=str(SHOTS / ("80-musica-celular-%s.png" % tema)))
        p.locator("#mplayer").screenshot(path=str(SHOTS / ("81-pilula-%s.png" % tema)))
        p.goto(URL + "/#/ajustes"); p.wait_for_selector("#mrep"); p.locator("#mrep").scroll_into_view_if_needed(); p.wait_for_timeout(300)
        check(p.evaluate("document.documentElement.scrollWidth") <= 390 and p.locator("#mrep").bounding_box()["x"] + p.locator("#mrep").bounding_box()["width"] <= 391,
              "Ajustes > Repetir cada musica cabe no celular (%s)" % tema)
        p.screenshot(path=str(SHOTS / ("84-ajustes-musica-celular-%s.png" % tema)))
        cl.close()

    # ---------- PC: pilula embaixo, no centro; letreiro; tocar abre o jogo; repeticao e troca sozinha ----------
    cl = br.new_context(viewport={"width": 1280, "height": 800})
    p = cl.new_page(); p.on("pageerror", lambda e: errors.append(str(e))); login(p, "igor", "segredo1")
    p.evaluate("fetch('/api/me/prefs',{method:'PUT',headers:{'X-PC':'1','Content-Type':'application/json'},body:JSON.stringify({theme:'preto', music_repeat: 2})})")
    p.goto(URL + "/#/biblioteca"); p.reload(); p.wait_for_selector("#gal .card"); comeca(p)
    bx = p.locator("#mplayer").bounding_box()
    check(bx["y"] + bx["height"] > 700 and abs(bx["x"] + bx["width"] / 2 - 640) < 2, "PC: pilula embaixo e no centro (%s)" % bx)
    for _ in range(12):   # ate tocar um dos cartuchos de nome comprido
        if estado(p)["game"]["title"].startswith(LONGO): break
        p.click("[data-mp=next]"); p.wait_for_timeout(700)
    st = estado(p)
    check(st["game"]["title"].startswith(LONGO), "tocando um cartucho de nome comprido")
    sc = p.evaluate("[document.querySelector('.mp-t').classList.contains('scroll'), getComputedStyle(document.querySelector('.mp-t .mp-in')).animationName]")
    check(sc == [True, "mpscroll"], "nome comprido passa dentro da pilula (%s)" % sc)
    x1 = p.evaluate("new DOMMatrix(getComputedStyle(document.querySelector('.mp-in')).transform).m41"); x2 = x1
    for _ in range(16):
        p.wait_for_timeout(500); x2 = p.evaluate("new DOMMatrix(getComputedStyle(document.querySelector('.mp-in')).transform).m41")
        if x2 < x1 - 5: break
    check(x2 < x1 - 5, "o nome anda (%.0f -> %.0f px)" % (x1, x2))
    p.locator("#mplayer").screenshot(path=str(SHOTS / "82-pilula-letreiro.png"))
    p.evaluate("document.documentElement.classList.add('rm')"); p.wait_for_timeout(200)
    check(p.evaluate("getComputedStyle(document.querySelector('.mp-t .mp-in')).animationName") == "none" and
          p.evaluate("getComputedStyle(document.querySelector('.mp-t')).textOverflow") == "ellipsis", "Reduzir movimento: nome parado, com reticencias")
    p.evaluate("document.documentElement.classList.remove('rm')")
    # tocar na pilula abre a ficha do jogo
    p.click("[data-mp=open]"); p.wait_for_selector("#sheet.on", timeout=5000); p.wait_for_timeout(400)
    check(st["game"]["title"] in p.inner_text("#sheet") and p.evaluate("location.hash") == "#/jogo/" + st["game"]["id"], "tocar na pilula abre o cartucho da musica")
    p.keyboard.press("Escape"); p.wait_for_timeout(500)
    # todas as musicas do cartucho: tocou um dos 2 comecos (0 ou 3)
    check(st["song"] in (0, 3), "toca uma das musicas do cartucho (padrao %s)" % st["song"])
    # repeticao: 2x = a volta toda + mais uma volta do trecho que repete
    loopLen = None
    st = estado(p)
    check(st["loop"] and st["repeat"] == 2 and st["target"] > st["dur"], "2x: toca mais que uma passada (%.1f s de %.1f s)" % (st["target"], st["dur"]))
    p.goto(URL + "/#/ajustes"); p.wait_for_selector("#mrep")
    check(p.locator("#mrep [data-mrep]").count() == 5 and p.get_attribute("#mrep [data-mrep='2']", "aria-pressed") == "true", "Ajustes > Musica: 1x 2x 3x 5x Sem parar (2x marcado)")
    p.locator("#mrep").locator("xpath=ancestor::section").screenshot(path=str(SHOTS / "83-ajustes-musica.png"))
    p.click("#mrep [data-mrep='1']"); p.wait_for_timeout(500)
    st = estado(p)
    check(st["repeat"] == 1 and abs(st["target"] - st["dur"]) < 0.05, "1x: troca depois de uma passada (%.1f s)" % st["target"])
    check(ADM.call("GET", "/api/admin/users") and p.evaluate("fetch('/api/me/prefs').then(r => r.json()).then(j => j.music_repeat)") == 1, "escolha guardada na conta")
    p.click("#mrep [data-mrep='0']"); p.wait_for_timeout(300)
    check(p.evaluate("PicoMusic.state().target === Infinity"), "Sem parar: nao troca sozinha")
    p.click("#mrep [data-mrep='1']"); p.wait_for_timeout(300)
    antes = estado(p); ka = "%s:%s" % (antes["game"]["id"], antes["song"])
    p.evaluate("PicoMusic._pular()"); p.wait_for_timeout(3500)
    depois = estado(p); kd = "%s:%s" % (depois["game"]["id"], depois["song"])
    check(kd != ka and depois["played"] < 3.5, "chegou no fim da volta: troca sozinha para outra musica (%s -> %s)" % (ka, kd))
    # sorteio: nao repete a mesma musica em seguida; as primeiras sao todas diferentes
    vistas = [kd]
    for _ in range(4):
        p.click("[data-mp=next]"); p.wait_for_timeout(900)
        s2 = estado(p); vistas.append("%s:%s" % (s2["game"]["id"], s2["song"]))
    check(all(vistas[i] != vistas[i + 1] for i in range(len(vistas) - 1)), "nunca a mesma musica duas vezes seguidas (%s)" % vistas)
    check(len(set(vistas[:4])) == 4, "as 4 primeiras musicas sao todas diferentes (%s)" % vistas[:4])
    hs = estado(p)["hist"]
    check(len(hs) >= 4 and p.evaluate("JSON.parse(localStorage.getItem('pc.musicHist'))") == hs, "historico guardado no aparelho (%d)" % len(hs))
    cl.close()

check(not errors, "sem erros de JavaScript %s" % errors[:3])
terminar()
