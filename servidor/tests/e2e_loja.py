"""Ponta a ponta (Chromium) - Loja da Lexaloffle: Melhores, Novos, Adicionar, busca, atualizacoes, cartucho extra.
Sozinha: python tests/e2e_loja.py [pasta_de_capturas]   |   todas, ao mesmo tempo: python tests/e2e.py"""
import base64 as _b64  # noqa: F401

from e2e_base import *  # noqa: F401,F403

ADM = criar_admin()
criar_usuario(ADM, "ana", "senha123")   # sem a permissao da Loja

with navegador() as (pw, br):
    # ---------- aba Loja: Melhores e Novos, Adicionar, busca, cartucho extra de jogo de varios cartuchos ----------
    for tema, vw in (("preto", (1280, 800)), ("branco", (390, 844)), ("picocluster", (844, 390))):
        cl = br.new_context(viewport={"width": vw[0], "height": vw[1]}, has_touch=vw[0] < 900, is_mobile=vw[0] < 900)
        pl = cl.new_page(); pl.on("pageerror", lambda e: errors.append(str(e))); login(pl, "igor", "segredo1")
        pl.evaluate("fetch('/api/me/prefs',{method:'PUT',headers:{'X-PC':'1','Content-Type':'application/json'},body:JSON.stringify({theme:'%s'})})" % tema)
        pl.goto(URL + "/#/loja"); pl.reload(); pl.wait_for_selector("#loja .store-row .scard")
        check(pl.evaluate("document.documentElement.scrollWidth") <= vw[0], "Loja sem rolagem para o lado (%dx%d)" % vw)
        pl.wait_for_timeout(700)
        pl.screenshot(path=str(SHOTS / ("30-loja-%s-%dx%d.png" % (tema, vw[0], vw[1]))))
        if tema != "preto":
            cl.close(); continue
        check(pl.locator("[data-kind=melhores] .scard").count() == 30 and pl.locator("[data-kind=novos] .scard").count() == 2, "Loja mostra Melhores e Novos na busca vazia")
        check(pl.evaluate("getComputedStyle(document.querySelector('.scard .thumb')).imageRendering") in ("pixelated", "crisp-edges"), "miniaturas da Loja nitidas (checklist)")
        rowm = "document.querySelector('[data-kind=melhores] .row-scroll')"
        check(pl.evaluate(rowm + ".offsetHeight - " + rowm + ".clientHeight") == 0, "fileira sem barra de rolagem")
        check(pl.locator("[data-kind=melhores] .row-nav [data-rn=prev]").is_disabled() and pl.locator("[data-kind=melhores] .row-nav [data-rn=next]").is_enabled(),
              "setas no titulo: anterior apagada no comeco, proximo ativa")
        check(pl.locator("[data-kind=novos] .row-nav").is_hidden(), "fileira que cabe inteira nao mostra setas")
        # 1a visita: a procura de atualizacoes roda e, ao terminar, a Loja redesenha (zera as fileiras): espera ela acabar
        pl.wait_for_selector("[data-kind=upd] [data-updone]", timeout=20000); pl.wait_for_timeout(600)
        pl.click("[data-kind=melhores] [data-rn=next]"); pl.wait_for_timeout(900)
        parada = "() => new Promise(r => { const e = " + rowm + "; let a = -1; const t = () => { if (e.scrollLeft === a) r(a); else { a = e.scrollLeft; setTimeout(t, 250); } }; t(); })"
        sl = pl.evaluate(parada)   # espera a rolagem suave terminar
        check(sl > 500 and pl.locator("[data-kind=melhores] [data-rn=prev]").is_enabled(), "seta Proximos anda uma pagina de cartoes (%s px)" % sl)
        pl.screenshot(path=str(SHOTS / "33-loja-setas.png"))
        pl.click("[data-kind=melhores] [data-rn=prev]")
        try:   # a rolagem e suave: espera ela terminar (ate 4 s) em vez de um tempo fixo
            pl.wait_for_function(rowm + ".scrollLeft < 5", timeout=4000)
        except Exception:
            pass
        check(pl.evaluate(rowm + ".scrollLeft") < 5, "seta Anteriores volta (%s px)" % pl.evaluate(rowm + ".scrollLeft"))
        dm = pl.locator("[data-kind=melhores] .scard", has_text="Driftmania")
        check(dm.locator("[data-game]").count() == 1 and dm.locator("[data-game]").inner_text() == "Ver jogo", "jogo que ja esta na pasta aparece com Ver jogo")
        check(pl.locator("[data-kind=melhores] .scard", has_text="Driftmania DX").locator("[data-install]").inner_text() == "Atualizar", "versao nova aparece com Atualizar")
        n0 = pl.evaluate("fetch('/api/games',{headers:{'X-PC':'1'}}).then(r=>r.json()).then(j=>j.games.length)")
        pl.locator("[data-kind=melhores] .scard", has_text="Lua Nova").locator("[data-install]").click()
        pl.wait_for_selector("[data-kind=melhores] .scard[data-lid='lua_nova-1'] [data-game]", timeout=8000)
        check(pl.evaluate("fetch('/api/games',{headers:{'X-PC':'1'}}).then(r=>r.json()).then(j=>j.games.length)") == n0 + 1, "Adicionar baixa e o jogo entra na biblioteca")
        check("entrou na biblioteca" in pl.inner_text("#toast"), "aviso de jogo adicionado")
        pl.wait_for_timeout(500); pl.screenshot(path=str(SHOTS / "31-loja-adicionado.png"))
        pl.click("[data-kind=melhores] .scard[data-lid='lua_nova-1'] [data-game]"); pl.wait_for_selector("#sheet.on"); pl.wait_for_timeout(400)
        check("Lua Nova" in pl.inner_text("#sheet") and pl.locator("#sheet [data-fav]").count() == 1 and pl.locator("#sheet [data-coreseg]").count() == 1 and pl.locator("#player.on").count() == 0,
              "Ver jogo abre a ficha (emulador, favoritar) e nao o jogo direto")
        pl.keyboard.press("Escape"); pl.wait_for_timeout(500)
        check(pl.evaluate("location.hash") == "#/loja" and pl.locator("#loja .store-row").count() >= 1, "fechar a ficha volta para a Loja")
        pl.click("[data-more=melhores]"); pl.wait_for_function("document.querySelectorAll('[data-kind=melhores] .scard').length === 31")
        check(pl.locator("[data-more=melhores]").count() == 0, "Ver mais traz a pagina 2 e some quando acaba")
        pl.fill("#q", "lua"); pl.wait_for_selector("#loja .store-grid .scard", timeout=6000)
        check(pl.locator("#gal").count() == 0 and "Na Loja" in pl.inner_text("#loja") and pl.locator("#loja .scard", has_text="Lua Nova").count() >= 1, "digitando: procura na Lexaloffle (so a Loja nesta aba)")
        pl.wait_for_timeout(400); pl.screenshot(path=str(SHOTS / "32-loja-busca.png"))
        pl.fill("#q", ""); pl.wait_for_selector("#loja [data-kind=novos]")
        check(pl.locator(".empty").count() == 0, "busca vazia volta para Melhores e Novos")
        pl.wait_for_selector("[data-kind=upd] [data-updone]", timeout=20000)
        check(pl.locator("[data-kind=upd] .scard").count() == 1 and "5 → 6" in pl.inner_text("[data-kind=upd]"), "lista de Atualizacoes mostra Driftmania 5 -> 6")
        check(pl.evaluate("document.documentElement.scrollWidth") <= vw[0], "Loja com Atualizacoes sem rolagem para o lado (%dx%d)" % vw)
        check(pl.evaluate("getComputedStyle(document.querySelector('[data-kind=upd] .thumb')).imageRendering") in ("pixelated", "crisp-edges"), "capa da atualizacao nitida")
        pl.wait_for_timeout(400); pl.screenshot(path=str(SHOTS / "34-loja-atualizacoes.png"))
        pl.reload(); pl.wait_for_selector(".tab[data-go=loja] .tbadge", timeout=8000)
        check(pl.inner_text(".tab[data-go=loja] .tbadge") == "1", "selo na aba Loja com 1 atualizacao pendente")
        pl.wait_for_selector("[data-kind=upd] [data-updone]", timeout=20000)
        gd = pl.evaluate("fetch('/api/store/updates',{headers:{'X-PC':'1'}}).then(r=>r.json()).then(j=>j.items[0].game_id)")
        pl.click("[data-updall]"); pl.wait_for_selector("text=Seus jogos estão na versão mais nova", timeout=10000)
        check("1 jogo atualizado" in pl.inner_text("#toast"), "Atualizar todos atualiza e avisa")
        check(pl.locator(".tab[data-go=loja] .tbadge").count() == 0, "selo some depois de atualizar")
        check(pl.evaluate("fetch('/api/games',{headers:{'X-PC':'1'}}).then(r=>r.json()).then(j=>j.games.filter(g=>g.id==='%s').length)" % gd) == 1, "jogo atualizado continua o mesmo (mesmo id)")
        pl.screenshot(path=str(SHOTS / "35-loja-atualizado.png"))
        # filtro Melhores (top 50 da Lexaloffle) na biblioteca, na ordem do ranking
        pl.goto(URL + "/#/biblioteca"); pl.wait_for_selector("#gal .card")
        for _ in range(30):   # o ranking e buscado em segundo plano
            if pl.evaluate("PC.S.games.filter(g => g.top).length") == 2: break
            pl.wait_for_timeout(500)
        abrir_filtros(pl); mt = pl.inner_text("#fm [data-filt=top]")
        check("Melhores" in mt and pl.inner_text("#fm [data-filt=top] .fm-n") == "2", "filtro Melhores com 2 jogos (%s)" % mt)
        pl.click("#fm [data-filt=top]"); pl.wait_for_selector("#fm", state="detached"); pl.wait_for_timeout(400)
        tt = pl.locator("#gal .card .t").all_inner_texts(); rk = pl.locator("#gal .card .rank").all_inner_texts()
        check(tt == ["Lua Nova", "Driftmania DX"] and rk == ["1º", "2º"], "filtro Melhores: so os do top 50, na ordem do ranking (%s %s)" % (tt, rk))
        pl.wait_for_timeout(300); pl.screenshot(path=str(SHOTS / "36-filtro-melhores.png"))
        pl.click("#gal .card >> nth=0"); pl.wait_for_selector("#sheet.on")
        check("1º entre os Melhores" in pl.inner_text("#sheet"), "tela do jogo mostra a posicao nos Melhores")
        pl.goto(URL + "/#/busca"); pl.wait_for_selector("#loja [data-kind=novos]")   # endereco antigo da aba Busca leva para a Loja
        check(pl.evaluate("location.hash") == "#/loja", "endereco antigo #/busca vira #/loja")
        gid_l = pl.evaluate("fetch('/api/games',{headers:{'X-PC':'1'}}).then(r=>r.json()).then(j=>j.games[0].id)")
        pl.goto(URL + "/#/jogar/" + gid_l); pl.wait_for_selector("#player.on"); pl.wait_for_timeout(1500)
        fr = [f for f in pl.frames if "/frame/" in f.url][0]
        got = fr.evaluate("""() => { var n = new XMLHttpRequest(); n.open('GET', 'https://www.lexaloffle.com/bbs/cpost_lister3.php?nfo=1&version=000206bw&lid=parte_dois', false); n.send();
                             var x = new XMLHttpRequest(); x.open('GET', 'https://www.lexaloffle.com/bbs/get_cart.php?cat=7&play_src=2&lid=parte_dois', false);
                             x.overrideMimeType('text/plain; charset=x-user-defined'); x.send();
                             return [n.status, n.responseText.split('\\n')[0], x.status, x.responseText.length, (window.__pcBbs || []).join()]; }""")
        check(got[0] == 200 and got[1] == "lid:parte_dois" and got[2] == 200 and got[3] > 1000 and got[4] == "nfo:parte_dois,cart:parte_dois",
              "jogo de varios cartuchos: pedidos de versao (nfo) e de cartucho (get_cart) vao ao PicoCluster (%s)" % got)
        got2 = fr.evaluate("() => fetch('/bbs/get_cart.php?cat=7&play_src=0&lid=parte_dois').then(r => r.status)")
        check(got2 == 200, "fetch tambem e desviado (%s)" % got2)
        cl.close()
    cs = br.new_context(viewport={"width": 1280, "height": 800}); ps = cs.new_page(); login(ps, "ana", "senha123")
    ps.goto(URL + "/#/busca"); ps.wait_for_selector("#gal .card")
    check(ps.locator("#loja").count() == 0 and ps.locator(".tab[data-go=loja]").count() == 0 and ps.evaluate("location.hash") == "#/biblioteca",
          "sem a permissao da Loja: nao tem aba Loja e o endereco antigo leva para Jogos")
    check(ps.locator("#tabs .tab").count() == 4, "barra com 4 abas para quem nao e admin nem tem Loja")
    cs.close()
    check(not [e for e in errors if "favicon" not in e], "sem erros de JS no console (%s)" % [e for e in errors][:3])
terminar()
