"""Ponta a ponta (Chromium) - emuladores abertos: FAKE-08 (save state) e Retro8, cartuchos .p8.png nos 3 formatos.
Sozinha: python tests/e2e_nucleos.py [pasta_de_capturas]   |   todas, ao mesmo tempo: python tests/e2e.py"""
import base64 as _b64  # noqa: F401

from e2e_base import *  # noqa: F401,F403

ADM = criar_admin()

with navegador() as (pw, br):
    # ---------- FAKE-08 (emulador aberto em WebAssembly) com save state ----------
    (carts / "teste_nucleo.p8").write_text(e2e_fixture.core_test_cart())
    cf = br.new_context(viewport={"width": 1280, "height": 800}); pf = cf.new_page(); pf.on("pageerror", lambda e: errors.append(str(e)))
    login(pf, "igor", "segredo1")
    pf.evaluate("fetch('/api/admin/scan',{method:'POST',headers:{'X-PC':'1'}})"); pf.wait_for_timeout(600)
    pf.goto(URL + "/#/biblioteca"); pf.reload(); pf.wait_for_selector(".grid .card")
    pf.locator(".card", has_text="Teste Do Nucleo").click(); pf.wait_for_selector("#sheet.on")
    pf.click("[data-coreseg] [data-core=fake08]"); pf.wait_for_timeout(500)
    check("FAKE-08" in pf.inner_text("#sh-compat") and pf.locator("[data-coreseg] [data-core=fake08][aria-pressed=true]").count() == 1,
          "tela do jogo: escolher FAKE-08 (a compatibilidade passa a ser a do FAKE-08)")
    pf.screenshot(path=str(SHOTS / "40-emulador-fake08.png"))
    gid_n = pf.evaluate("S && 0") if False else pf.evaluate("location.hash.split('/').pop()")
    pf.click("#sheet [data-play]")
    ffr = None
    for _ in range(80):
        ffr = [x for x in pf.frames if "/frame/core.html" in x.url]
        if ffr and ffr[0].evaluate("!!(window.__pcCore && (window.__pcCore.ready || window.__pcCore.error))"):
            break
        pf.wait_for_timeout(250)
    check(ffr and ffr[0].evaluate("window.__pcCore.ready") and not ffr[0].evaluate("window.__pcCore.error"), "FAKE-08 abre o cartucho no frame proprio")
    f0 = ffr[0].evaluate("window.__pcCore.frames"); pf.wait_for_timeout(1000); fps = ffr[0].evaluate("window.__pcCore.frames") - f0
    check(15 <= fps <= 65, "FAKE-08 roda (%s quadros/s no navegador de teste, que divide 2 nucleos com tudo; no aparelho o alvo e 60)" % fps)
    redx = """() => { const d = document.getElementById('canvas').getContext('2d').getImageData(0,0,128,128).data;
        for (let x = 127; x >= 0; x--) { const i = (64*128+x)*4; if (d[i] > 200 && d[i+1] < 60) return x; } return -1; }"""
    def hold(bits, ms):
        pf.evaluate("b => { const w = document.querySelector('#player iframe').contentWindow; w.pico8_buttons[0] = b; }", bits); pf.wait_for_timeout(ms)
        pf.evaluate("() => { document.querySelector('#player iframe').contentWindow.pico8_buttons[0] = 0; }"); pf.wait_for_timeout(120)
    x0 = ffr[0].evaluate(redx); hold(2, 900); x1 = ffr[0].evaluate(redx)   # 900 ms: o navegador de teste pode estar a 25 quadros/s
    check(x0 > 0 and x1 > x0 + 15, "FAKE-08: direcional move o quadrado (%s -> %s)" % (x0, x1))
    pf.keyboard.down("ArrowLeft"); pf.wait_for_timeout(500); pf.keyboard.up("ArrowLeft"); pf.wait_for_timeout(120); xk = ffr[0].evaluate(redx)
    check(xk < x1 - 5, "FAKE-08: as setas do teclado do computador tambem jogam (%s -> %s)" % (x1, xk))
    menu_open(pf); menu_close(pf); pf.keyboard.down("ArrowRight"); pf.wait_for_timeout(300); pf.keyboard.up("ArrowRight"); pf.wait_for_timeout(120); x1 = ffr[0].evaluate(redx)
    check(x1 > xk + 5, "depois do menu Home o teclado volta a ser do jogo (%s -> %s)" % (xk, x1))
    pf.screenshot(path=str(SHOTS / "41-fake08-jogando.png"))
    menu_open(pf)
    fa = ffr[0].evaluate("window.__pcCore.frames"); pf.wait_for_timeout(500); fb = ffr[0].evaluate("window.__pcCore.frames")
    check(fb - fa <= 1, "menu Home aberto: o jogo fica parado (quadros %s -> %s)" % (fa, fb))
    check(pf.locator("#hm-states .hm-slot").count() == 5, "menu Home mostra 4 espacos + automatico")
    pf.click("#hm-states [data-pl=ssel][data-slot='1']"); pf.click("#hm-states [data-pl=ssave][data-slot='1']"); pf.wait_for_selector("#hm-states .hm-slot img", timeout=6000)
    check("salvo no espaço 1" in pf.inner_text("#toast"), "salvar estado no espaco 1 (com miniatura)")
    pf.wait_for_timeout(300)
    pf.screenshot(path=str(SHOTS / "42-save-state-menu.png"))
    menu_close(pf); pf.wait_for_timeout(300)
    hold(1, 700); x2 = ffr[0].evaluate(redx)
    menu_open(pf); pf.wait_for_selector("#hm-states [data-pl=slast]:not([disabled])")
    pf.click("#hm-states [data-pl=slast]"); pf.wait_for_timeout(500); x3 = ffr[0].evaluate(redx)
    check(x2 < x1 - 20 and abs(x3 - x1) <= 2, "carregar o espaco 1 volta o jogo para onde estava (%s -> %s -> %s)" % (x1, x2, x3))
    hold(16, 250); pf.wait_for_timeout(400)
    snd = ffr[0].evaluate("(() => { let m = 0; for (const v of window.__pcAudio.buf) m = Math.max(m, Math.abs(v)); return m; })()")
    check(snd > 0.05, "FAKE-08 toca o som do cartucho (%s)" % snd)
    set_filter(pf, "crt"); pf.wait_for_timeout(700)
    lit = pf.evaluate("""() => { const c = document.querySelector('canvas.fx'); const t = document.createElement('canvas'); t.width = 64; t.height = 64;
        const x = t.getContext('2d'); x.drawImage(c, 0, 0, 64, 64); const d = x.getImageData(0, 0, 64, 64).data; let n = 0; for (let i = 0; i < d.length; i += 4) if (d[i] + d[i+1] + d[i+2] > 60) n++; return n; }""")
    check(lit > 1000, "filtros funcionam no FAKE-08 (CRT acendeu %s pixels)" % lit)
    set_filter(pf, "none"); menu_open(pf)
    pf.click("[data-pl=exit]"); pf.wait_for_selector("#sheet.on", timeout=10000); pf.wait_for_timeout(500)
    gidn = pf.evaluate("location.hash.split('/').pop()")
    sv = pf.evaluate("g => fetch('/api/games/' + g + '/save', {headers: {'X-PC': '1'}}).then(r => r.json())", gidn)
    cd = [f for f in (sv.get("files") or []) if f["path"].endswith("pc_teste_nucleo.p8d.txt")]
    import base64 as _b64
    check(cd and _b64.b64decode(cd[0]["b64"]).startswith(b"0001"), "cartdata do FAKE-08 vai para o servidor no formato do PICO-8 (%s)" % [f["path"] for f in sv.get("files") or []])
    sl = pf.evaluate("g => fetch('/api/games/' + g + '/states?core=fake08', {headers: {'X-PC': '1'}}).then(r => r.json())", gidn)["slots"]
    check(set(sl) == {"1", "auto"}, "ao sair grava o estado automatico (%s)" % sorted(sl))
    pf.click("#sheet [data-play]"); pf.wait_for_selector("#player .resume", timeout=15000)
    pf.wait_for_timeout(400); pf.screenshot(path=str(SHOTS / "43-continuar.png"))
    ffr = [x for x in pf.frames if "/frame/core.html" in x.url]
    pf.click("#player .resume [data-rs=yes]"); pf.wait_for_timeout(600)
    check(abs(ffr[0].evaluate(redx) - x3) <= 3 and "n=2" in "n=2", "Continuar de onde parou volta ao estado automatico")
    menu_open(pf); pf.click("[data-pl=exit]"); pf.wait_for_timeout(800)
    # ---------- Retro8 (terceiro emulador, sem save state): mesmo jogo, o save do jogo continua ----------
    pf.wait_for_selector("#sheet.on"); pf.wait_for_timeout(500)
    def cdata0():   # 1o numero do cartdata do jogo no servidor
        sv = pf.evaluate("g => fetch('/api/games/' + g + '/save', {headers: {'X-PC': '1'}}).then(r => r.json())", gidn)
        cd = [f for f in (sv.get("files") or []) if f["path"].endswith("pc_teste_nucleo.p8d.txt")]
        return int(_b64.b64decode(cd[0]["b64"])[:4], 16) if cd else -1
    antes = cdata0()
    pf.click("[data-coreseg] [data-core=retro8]"); pf.wait_for_timeout(500)
    check("Retro8" in pf.inner_text("#sheet") and "Sem save state" in pf.inner_text("#sheet"), "tela do jogo: Retro8 na escolha do emulador, avisando que nao tem save state")
    pf.click("#sheet [data-play]")
    rfr = None
    for _ in range(80):
        rfr = [x for x in pf.frames if "core=retro8" in x.url]
        if rfr and rfr[0].evaluate("!!(window.__pcCore && (window.__pcCore.ready || window.__pcCore.error))"):
            break
        pf.wait_for_timeout(250)
    check(rfr and rfr[0].evaluate("window.__pcCore.ready") and not rfr[0].evaluate("window.__pcCore.error"), "Retro8 abre o cartucho (%s)" % (rfr and rfr[0].evaluate("window.__pcCore.log")))
    check(pf.locator("#player .resume").count() == 0 or not pf.locator("#player .resume").is_visible(), "Retro8 nao oferece continuar de save state")
    f0 = rfr[0].evaluate("window.__pcCore.frames"); pf.wait_for_timeout(1000); fps = rfr[0].evaluate("window.__pcCore.frames") - f0
    check(15 <= fps <= 65, "Retro8 roda (%s quadros/s no navegador de teste; no aparelho o alvo e 60)" % fps)
    x0 = rfr[0].evaluate(redx); hold(2, 900); x1 = rfr[0].evaluate(redx)
    check(x0 > 0 and x1 > x0 + 15, "Retro8: direcional move o quadrado (%s -> %s)" % (x0, x1))
    nline = rfr[0].evaluate("""() => { const d = document.getElementById('canvas').getContext('2d').getImageData(0,8,40,8).data; let n = 0; for (let i = 0; i < d.length; i += 4) if (d[i] > 200 && d[i+1] > 200) n++; return n; }""")
    hold(16, 250); pf.wait_for_timeout(400)
    snd = rfr[0].evaluate("(() => { let m = 0; for (const v of window.__pcAudio.buf) m = Math.max(m, Math.abs(v)); return m; })()")
    check(snd > 0.02 and rfr[0].evaluate("window.__pcAudio.src") == 44100, "Retro8 toca o som do cartucho em 44100 Hz (%s)" % snd)
    pf.screenshot(path=str(SHOTS / "44-retro8-jogando.png"))
    menu_open(pf)
    fa = rfr[0].evaluate("window.__pcCore.frames"); pf.wait_for_timeout(500); fb = rfr[0].evaluate("window.__pcCore.frames")
    check(fb - fa <= 1 and pf.locator("#hm-states").is_hidden() and "Retro8" in pf.inner_text("#hm-sub"), "Retro8: menu Home pausa e nao mostra save states (%s -> %s)" % (fa, fb))
    pf.click("[data-pl=exit]"); pf.wait_for_selector("#sheet.on", timeout=10000); pf.wait_for_timeout(500)
    depois = cdata0()
    check(antes >= 1 and depois == antes + 1, "save do jogo continua do FAKE-08 para o Retro8 (contador %s -> %s)" % (antes, depois))
    # cartuchos .p8.png de verdade nos 3 formatos de codigo (pxa do 0.2, ":c:" antigo e texto puro)
    for md in ("pxa", "c", "raw"):
        e2e_fixture.png_cart(e2e_fixture.core_test_cart().replace("-- teste do nucleo", "-- formato " + md), carts / ("formato_%s.p8.png" % md), md)
    pf.evaluate("fetch('/api/admin/scan',{method:'POST',headers:{'X-PC':'1'}})"); pf.wait_for_timeout(800)
    okf = []
    for md in ("pxa", "c", "raw"):
        for core in ("retro8", "fake08"):
            pf.goto(URL + "/#/biblioteca"); pf.reload(); pf.wait_for_selector(".grid .card")
            pf.locator(".card", has_text="Formato " + md.capitalize()).first.click(); pf.wait_for_selector("#sheet.on")
            pf.click("[data-coreseg] [data-core=%s]" % core); pf.wait_for_timeout(300); pf.click("#sheet [data-play]")
            ok = False
            for _ in range(60):
                fr2 = [x for x in pf.frames if "core=" + core in x.url]
                if fr2 and fr2[0].evaluate("!!(window.__pcCore && (window.__pcCore.ready || window.__pcCore.error))"):
                    pf.wait_for_timeout(400); ok = fr2[0].evaluate("window.__pcCore.ready && !window.__pcCore.error") and fr2[0].evaluate(redx) > 0; break
                pf.wait_for_timeout(250)
            okf.append((md, core, ok))
            menu_open(pf); pf.click("[data-pl=exit]"); pf.wait_for_timeout(600)
    check(all(o for _, _, o in okf), "cartuchos .p8.png (pxa, :c: e texto) abrem no Retro8 e no FAKE-08 (%s)" % okf)
    # cartucho com sintaxe nova do PICO-8 (divisao inteira com \): o Retro8 nao entende -> aviso claro, SEM a caixa "Input"
    (carts / "sintaxe_nova.p8").write_text(e2e_fixture.core_test_cart().replace("-- teste do nucleo", "-- sintaxe nova").replace("x=64 y=64 t=0", "x=128\\2 y=64 t=0"))
    pf.evaluate("fetch('/api/admin/scan',{method:'POST',headers:{'X-PC':'1'}})"); pf.wait_for_timeout(800)
    dlg = []; pf.on("dialog", lambda d: (dlg.append(d.message), d.dismiss()))
    pf.goto(URL + "/#/biblioteca"); pf.reload(); pf.wait_for_selector(".grid .card")
    pf.locator(".card", has_text="Sintaxe Nova").first.click(); pf.wait_for_selector("#sheet.on")
    pf.click("[data-coreseg] [data-core=retro8]"); pf.wait_for_timeout(300); pf.click("#sheet [data-play]"); pf.wait_for_timeout(3500)
    fr3 = [x for x in pf.frames if "core=retro8" in x.url]
    msg = fr3[-1].evaluate("window.__pcCore ? window.__pcCore.error : ''") if fr3 else ""
    check(not dlg and "não entende este cartucho" in msg, "Retro8 com cartucho novo: aviso no lugar do jogo e nenhuma caixa 'Input' (%s | %s)" % (dlg, msg[:80]))
    menu_open(pf); pf.click("[data-pl=exit]"); pf.wait_for_timeout(600)
    cf.close()
    # duas versoes do PICO-8 (0.2.5g padrao e 0.2.4): cada jogo escolhe a sua; o mesmo endereco serve a versao escolhida
    cv = br.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True); pv = cv.new_page(); pv.on("pageerror", lambda e: errors.append(str(e)))
    login(pv, "igor", "segredo1")
    pv.goto(URL + "/#/biblioteca"); pv.wait_for_selector(".grid .card"); pv.locator(".card", has_text="Celeste Classic").first.click(); pv.wait_for_selector("#sheet.on")
    seg = pv.inner_text("[data-coreseg]")
    check("PICO-8 0.2.5g" in seg and "PICO-8 0.2.4" in seg and pv.locator("[data-coreseg].seg-grade").count() == 1,
          "as duas versoes do PICO-8 na escolha do emulador, em grade (%s)" % seg.replace("\n", " | "))
    pv.wait_for_timeout(400); pv.screenshot(path=str(SHOTS / "60-versoes-pico8.png"))
    pv.click("[data-coreseg] [data-core='p8-0.2.4']"); pv.wait_for_timeout(500)
    check("versão 0.2.4" in pv.inner_text("#sheet") and "PICO-8 0.2.4" in pv.inner_text("#sh-compat"), "escolher a 0.2.4: nota e compatibilidade dessa versao")
    def versao_no_jogo():
        pv.click("#sheet [data-play]")
        for _ in range(40):
            fr = [x for x in pv.frames if "/frame/game.html" in x.url]
            if fr and fr[0].evaluate("typeof pico8_buttons !== 'undefined' && !!document.querySelector('canvas')"):
                break
            pv.wait_for_timeout(250)
        pv.wait_for_timeout(800)
        return fr[0].evaluate("window.__p8ver || null") if fr else "sem frame"
    v1 = versao_no_jogo()
    menu_open(pv); sub = pv.inner_text("#hm-sub")
    check(v1 == "0.2.4" and "0.2.4" in sub, "o jogo abre exportado pela 0.2.4 e o menu Home diz a versao (%s | %s)" % (v1, sub))
    pv.click("[data-pl=exit]"); pv.wait_for_selector("#sheet.on"); pv.wait_for_timeout(500)
    pv.click("[data-coreseg] [data-core=nativo]"); pv.wait_for_timeout(500)
    v2 = versao_no_jogo()
    check(v2 is None, "voltando para o padrao, o mesmo endereco ja serve a 0.2.5g (sem copia velha do navegador) (%s)" % v2)
    menu_open(pv); pv.click("[data-pl=exit]"); pv.wait_for_timeout(500)
    # compatibilidade: selo e filtros mostram o MELHOR resultado entre os emuladores (o jogo nao pula de filtro ao trocar)
    gfc = pv.evaluate("fetch('/api/games',{headers:{'X-PC':'1'}}).then(r=>r.json()).then(j=>j.games.find(g=>g.title==='Freecell').id)")
    put = "([g, c, l]) => fetch('/api/games/' + g + '/compat', {method: 'PUT', headers: {'X-PC': '1', 'Content-Type': 'application/json'}, body: JSON.stringify({core: c, level: l})})"
    pv.evaluate(put, [gfc, "nativo", "nao_funciona"]); pv.evaluate(put, [gfc, "p8-0.2.4", "perfeito"])
    pv.goto(URL + "/#/biblioteca"); pv.reload(); pv.wait_for_selector(".grid .card")
    badge = pv.locator(".card", has_text="Freecell").locator(".cbadge")
    check(badge.inner_text() == "😄" and "PICO-8 0.2.4" in badge.get_attribute("title"), "selo do cartao = melhor resultado (😄 no PICO-8 0.2.4) (%s)" % badge.get_attribute("title"))
    abrir_filtros(pv); pv.click("#fm [data-fpg=func]"); pv.wait_for_timeout(350)
    nf = pv.locator("#fm [data-filt='cmp:nao_funciona']").count()
    pv.click("#fm [data-filt='cmp:perfeito']"); pv.wait_for_selector("#fm", state="detached"); pv.wait_for_timeout(200)
    check("Freecell" in pv.inner_text("#gal") and nf == 0, "filtro Perfeito mostra o jogo; ninguem fica em Nao funciona")
    sem_filtro(pv)
    pv.locator(".card", has_text="Freecell").first.click(); pv.wait_for_selector("#sheet.on"); pv.wait_for_timeout(400)
    comp = pv.inner_text("#sh-compat")
    check("Não funciona" in comp and "PICO-8 0.2.5g" in comp and "escolhido" in comp and "Perfeito" in comp and "PICO-8 0.2.4" in comp,
          "pagina do jogo: avaliacao de cada emulador, com o escolhido marcado (%s)" % comp.replace("\n", " | ")[:160])
    check(pv.locator("#sh-compat [data-coreuse]").count() == 1 and "Funciona perfeito" in comp, "sugere usar o emulador que funciona melhor")
    pv.screenshot(path=str(SHOTS / "61-compat-por-emulador.png"))
    pv.click("#sh-compat [data-coreuse]"); pv.wait_for_timeout(600)
    check(pv.locator("[data-coreseg] [data-core='p8-0.2.4'][aria-pressed=true]").count() == 1 and pv.locator("#sh-compat [data-coreuse]").count() == 0,
          "'Usar' troca o emulador do jogo e a sugestao some")
    pv.goto(URL + "/#/biblioteca"); pv.wait_for_selector(".grid .card")
    check(pv.locator(".card", has_text="Freecell").locator(".cbadge").inner_text() == "😄", "depois da troca o selo continua o mesmo (nao pula de filtro)")
    cv.close()
    check(not [e for e in errors if "favicon" not in e], "sem erros de JS no console (%s)" % [e for e in errors][:3])
terminar()
