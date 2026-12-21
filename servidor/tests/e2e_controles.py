"""Ponta a ponta (Chromium) - celular em pe e deitado: botoes na tela, analogico, Start, turbo, vibracao, menu Home.
Sozinha: python tests/e2e_controles.py [pasta_de_capturas]   |   todas, ao mesmo tempo: python tests/e2e.py"""
import base64 as _b64  # noqa: F401

from e2e_base import *  # noqa: F401,F403

ADM = criar_admin()

with navegador() as (pw, br):
    # celular: retrato e paisagem com toque
    for name, vp in (("retrato", {"width": 390, "height": 844}), ("paisagem", {"width": 844, "height": 390})):
        cm = br.new_context(viewport=vp, device_scale_factor=2, has_touch=True, is_mobile=True)
        cm.add_init_script("window.__vib = []; navigator.vibrate = function (ms) { window.__vib.push(ms); return %s; };" % ("true" if name == "retrato" else "false"))
        pm = cm.new_page(); login(pm, "igor", "segredo1")
        pm.goto(URL + "/#/biblioteca"); pm.wait_for_selector(".grid .card"); pm.wait_for_timeout(400)
        if name == "retrato":
            pm.screenshot(path=str(SHOTS / "10-mobile-biblioteca.png"))
        pm.locator(".card", has_text="Celeste Classic").click(); pm.wait_for_selector("#sheet.on"); pm.wait_for_timeout(700)
        if name == "retrato":
            pm.screenshot(path=str(SHOTS / "11-mobile-detalhe.png"))
        pm.click("#sheet [data-play]")
        for _ in range(60):
            f = [x for x in pm.frames if "/frame/game.html" in x.url]
            if f and f[0].evaluate("window.__ready === true"):
                break
            pm.wait_for_timeout(250)
        pm.wait_for_timeout(500)
        check(not pm.evaluate("document.documentElement.classList.contains('nopad')"), "celular (%s): controles aparecem no modo Automatico" % name)
        # toque no direcional (direita) e no botao A
        box = pm.locator(".dpad").bounding_box()
        pm.mouse.move(box["x"] + box["width"] * .9, box["y"] + box["height"] / 2)
        pm.mouse.down(); pm.wait_for_timeout(300)
        b = f[0].evaluate("window.pico8_buttons[0]")
        tilt = pm.evaluate("document.querySelector('.dp-core').style.transform")
        pm.screenshot(path=str(SHOTS / ("12-mobile-jogo-%s.png" % name)))
        pm.mouse.up(); pm.wait_for_timeout(100)
        check(b & 2, "celular (%s): direcional para a direita liga o bit R (valor %s)" % (name, b))
        check("rotateY(11deg)" in tilt and "scale" not in tilt, "celular (%s): D-pad inclina para a direita em vez de afundar inteiro (%s)" % (name, tilt))
        check(pm.evaluate("document.querySelector('.dp-core').style.transform") == "", "celular (%s): D-pad volta reto ao soltar" % name)
        ab = pm.locator(".btnab.A").bounding_box()
        pm.mouse.move(ab["x"] + ab["width"] / 2, ab["y"] + ab["height"] / 2); pm.mouse.down(); pm.wait_for_timeout(200)
        b2 = f[0].evaluate("window.pico8_buttons[0]"); pm.mouse.up(); pm.wait_for_timeout(100)
        check(b2 == 32, "celular (%s): botao da direita = X (bit 32, como no teclado do PICO-8) (valor %s)" % (name, b2))
        bl = pm.locator(".btnab.B").bounding_box()
        check(bl["x"] < ab["x"] and pm.get_attribute(".btnab.A", "aria-label") == "Botão X" and pm.get_attribute(".btnab.B", "aria-label") == "Botão O",
              "celular (%s): X na direita, bolinha na esquerda" % name)
        pm.mouse.move(bl["x"] + bl["width"] / 2, bl["y"] + bl["height"] / 2); pm.mouse.down(); pm.wait_for_timeout(200)
        b3 = f[0].evaluate("window.pico8_buttons[0]"); pm.mouse.up(); pm.wait_for_timeout(100)
        check(b3 == 16, "celular (%s): botao da esquerda = O (bit 16) (valor %s)" % (name, b3))
        pm.evaluate("PicoPlayer.dev.swap = true; PicoPlayer.applyDev()")
        if True:
            pm.mouse.move(ab["x"] + ab["width"] / 2, ab["y"] + ab["height"] / 2); pm.mouse.down(); pm.wait_for_timeout(200)
            b4 = f[0].evaluate("window.pico8_buttons[0]"); pm.mouse.up(); pm.wait_for_timeout(100)
            check(b4 == 16 and pm.get_attribute(".btnab.A", "aria-label") == "Botão O", "celular (%s): Inverter O e X troca (direita = O) (valor %s)" % (name, b4))
        pm.evaluate("PicoPlayer.dev.swap = false; PicoPlayer.applyDev()")
        check(f[0].evaluate("window.pico8_buttons[0]") == 0, "celular (%s): soltar zera os botoes" % name)
        # Start (antes era o "pausar" do canto): botao de verdade perto de A/B, segura o bit 64 enquanto o dedo esta nele
        check(pm.locator("[data-pl=pause]").count() == 0, "celular (%s): nao existe mais o botao de pausa no canto" % name)
        sb = pm.locator(".btnst .st-pill").bounding_box(); bb = pm.locator(".btnab.B").bounding_box()
        def inter(a, b): return not (a["x"] + a["width"] <= b["x"] or b["x"] + b["width"] <= a["x"] or a["y"] + a["height"] <= b["y"] or b["y"] + b["height"] <= a["y"])
        vw = pm.viewport_size
        check(not inter(sb, ab) and not inter(sb, bb) and sb["x"] > vw["width"] / 2 and sb["y"] + sb["height"] <= vw["height"],
              "celular (%s): Start perto de A e B, do lado direito, sem encostar neles (%s)" % (name, sb))
        pm.mouse.move(sb["x"] + sb["width"] / 2, sb["y"] + sb["height"] / 2); pm.mouse.down(); pm.wait_for_timeout(250)
        b3 = f[0].evaluate("window.pico8_buttons[0]"); pressed = pm.evaluate("document.querySelector('.btnst').classList.contains('on')")
        pm.screenshot(path=str(SHOTS / ("18-start-%s.png" % name)))
        pm.mouse.up(); pm.wait_for_timeout(100)
        check(b3 & 64 and pressed, "celular (%s): Start segura o bit 64 (menu do PICO-8) enquanto aperta (valor %s)" % (name, b3))
        check(f[0].evaluate("window.pico8_buttons[0]") == 0, "celular (%s): soltar o Start zera" % name)
        toast = pm.evaluate("document.getElementById('toast').textContent")
        if name == "paisagem":
            check("bloqueada" in toast, "vibracao bloqueada pelo aparelho mostra aviso (%s)" % toast)
        else:
            check("bloqueada" not in toast, "vibracao funcionando nao mostra aviso")
        # turbo: A, B + turbo (4 botoes) e so turbo
        set_dev(pm, [('m-turbo', 'add')]); pm.wait_for_timeout(400)
        vis = [pm.locator(".btnab." + k).is_visible() for k in ("A", "B", "At", "Bt")]
        check(vis == [True, True, True, True], "celular (%s): A, B + turbo mostra 4 botoes (%s)" % (name, vis))
        boxes = [pm.locator(".btnab." + k).bounding_box() for k in ("A", "B", "At", "Bt")] + [pm.locator(".btnst .st-pill").bounding_box()]
        check(not any(inter(boxes[i], boxes[j]) for i in range(5) for j in range(i + 1, 5)) and all(bx["y"] >= 0 for bx in boxes),
              "celular (%s): os 4 botoes e o Start nao se sobrepoem e cabem na tela" % name)
        stage = pm.locator(".stage").bounding_box()
        check(name == "retrato" or not inter(boxes[4], stage), "celular (%s): Start nao fica em cima do jogo" % name)
        pm.screenshot(path=str(SHOTS / ("17-turbo-%s.png" % name)))
        tb = boxes[2]; pm.mouse.move(tb["x"] + tb["width"] / 2, tb["y"] + tb["height"] / 2); pm.mouse.down()
        seen = set()
        for _ in range(24):
            seen.add(f[0].evaluate("window.pico8_buttons[0]")); pm.wait_for_timeout(23)
        pm.mouse.up(); pm.wait_for_timeout(120)
        check(seen == {0, 32} and f[0].evaluate("window.pico8_buttons[0]") == 0, "celular (%s): turbo da direita liga e desliga o X sozinho e solta limpo (%s)" % (name, seen))
        menu_open(pm); menu_page(pm, "ctl"); pm.click("#m-turbo [data-v=only]"); pm.wait_for_timeout(200)
        warn = pm.evaluate("document.getElementById('toast').textContent")
        menu_close(pm); pm.wait_for_timeout(400)
        vis = [pm.locator(".btnab." + k).is_visible() for k in ("A", "B", "At", "Bt")]
        check(vis == [False, False, True, True] and "precis" in warn, "celular (%s): so turbo esconde A/B e avisa sobre precisao (%s, %s)" % (name, vis, warn))
        set_dev(pm, [('m-style', 'translucido'), ('m-turbo', 'add')]); pm.wait_for_timeout(400)
        pm.screenshot(path=str(SHOTS / ("17-turbo-translucido-%s.png" % name)))
        set_dev(pm, [('m-style', 'transparente'), ('m-turbo', 'off')]); pm.wait_for_timeout(300)
        # botao Home abre; X fecha; tocar fora (no escuro) tambem fecha
        pm.click("[data-pl=home]"); pm.wait_for_timeout(600)
        op = pm.evaluate("document.querySelector('.homemenu').classList.contains('on')")
        gm = pm.evaluate("""() => { const m = document.querySelector('.homemenu'), s = document.querySelector('#player .stage').getBoundingClientRect(), r = m.getBoundingClientRect();
            return {mode: m.dataset.mode, rola: m.scrollHeight > m.clientHeight + 1, jogo: [Math.round(s.left), Math.round(s.top), Math.round(s.right), Math.round(s.bottom)],
                    menu: [Math.round(r.left), Math.round(r.top), Math.round(r.right), Math.round(r.bottom)], W: innerWidth, H: innerHeight}; }""")
        if name == "retrato":
            ok = gm["mode"] == "bottom" and gm["jogo"][3] <= gm["menu"][1] and gm["jogo"][1] >= 0 and gm["jogo"][2] - gm["jogo"][0] >= 200
        else:
            ok = gm["mode"] == "side" and gm["jogo"][2] <= gm["menu"][0] and gm["jogo"][0] >= 0
        check(op and ok and not gm["rola"], "celular (%s): menu Home sem rolar e o jogo inteiro a vista (%s)" % (name, gm))
        pm.screenshot(path=str(SHOTS / ("14-mobile-menu-%s.png" % name)))
        pm.click("#player .hm-x"); pm.wait_for_timeout(600)
        cl = pm.evaluate("document.querySelector('.homemenu').classList.contains('on')")
        pm.wait_for_timeout(300)
        st0 = pm.evaluate("getComputedStyle(document.querySelector('#player .stagewrap')).transform")
        if st0.startswith("matrix(") and abs(float(st0[7:].split(",")[0]) - 1) < 0.001:
            st0 = "none"   # fim da animacao (o navegador de teste ocupado pode estar no ultimo quadro dela)
        pm.click("[data-pl=home]"); pm.wait_for_timeout(600); pm.mouse.click(5, 5); pm.wait_for_timeout(600)
        cl2 = pm.evaluate("document.querySelector('.homemenu').classList.contains('on')")
        check(op and not cl and not cl2 and st0 == "none", "celular (%s): X fecha, tocar fora fecha e o jogo volta ao tamanho (%s)" % (name, st0))
        if name == "paisagem":   # Controles deitado: painel continua na lateral direita; A/B vem para perto dele
            menu_open(pm); menu_page(pm, "ctl"); pm.wait_for_timeout(500)
            gl = pm.evaluate("""() => { const m = document.querySelector('.homemenu').getBoundingClientRect(), a = document.querySelector('.abs').getBoundingClientRect(), d = document.querySelector('.dpad').getBoundingClientRect();
                return {mode: document.querySelector('.homemenu').dataset.mode, menuEsq: Math.round(m.left), menuDir: Math.round(m.right), absDir: Math.round(a.right), dpadDir: Math.round(d.right), absEsq: Math.round(a.left), W: innerWidth,
                        rola: document.querySelector('.homemenu').scrollHeight - document.querySelector('.homemenu').clientHeight}; }""")
            check(gl["mode"] == "side" and gl["menuDir"] >= gl["W"] - 30 and gl["absDir"] <= gl["menuEsq"] and gl["dpadDir"] <= gl["absEsq"] and gl["rola"] <= 1,
                  "celular deitado: Controles abre na mesma lateral do menu, com os botoes a vista ao lado (%s)" % gl)
            pm.screenshot(path=str(SHOTS / "14-mobile-menu-controles-deitado.png"))
            menu_back(pm); pm.wait_for_timeout(500)
            back = pm.evaluate("() => [document.querySelector('.homemenu').dataset.mode, Math.round(document.querySelector('.abs').getBoundingClientRect().right), innerWidth]")
            menu_close(pm)
            check(back[0] == "side", "voltar de Controles mantem o menu na lateral (%s)" % back)
        if name == "retrato":   # Controles na tela: o painel vai para cima e os botoes de verdade ficam a vista
            menu_open(pm); menu_page(pm, "ctl")
            pm.wait_for_timeout(300)
            gc = pm.evaluate("""() => { const m = document.querySelector('.homemenu').getBoundingClientRect(), d = document.querySelector('.dpad').getBoundingClientRect(), a = document.querySelector('.abs').getBoundingClientRect();
                return {mode: document.querySelector('.homemenu').dataset.mode, menuTopo: Math.round(m.top), dpadBaixo: Math.round(d.bottom), absBaixo: Math.round(a.bottom), dpadTopo: Math.round(d.top),
                        padOp: getComputedStyle(document.querySelector('#player .pad')).opacity, jogo: getComputedStyle(document.querySelector('#player .stagewrap')).opacity, rola: document.querySelector('.homemenu').scrollHeight - document.querySelector('.homemenu').clientHeight}; }""")
            check(gc["mode"] == "bottom" and gc["dpadBaixo"] <= gc["menuTopo"] and gc["absBaixo"] <= gc["menuTopo"] and gc["dpadTopo"] >= 0 and float(gc["padOp"]) > 0.98 and gc["jogo"] == "0" and gc["rola"] <= 1,
                  "celular: em Controles o menu fica no MESMO lugar (embaixo) e os botoes sobem para cima dele, ao vivo (%s)" % gc)
            pm.screenshot(path=str(SHOTS / "14-mobile-menu-controles.png"))
            pm.fill("#m-scale", "1.3"); pm.dispatch_event("#m-scale", "input"); pm.wait_for_timeout(200)
            big = pm.evaluate("document.querySelector('.dpad').getBoundingClientRect().width")
            pm.fill("#m-scale", "1"); pm.dispatch_event("#m-scale", "input")
            check(big > 180, "celular: Tamanho muda os botoes ao vivo com o menu aberto (%s)" % big)
            menu_page(pm, "filter"); pm.wait_for_timeout(300)
            th = pm.evaluate("[...document.querySelectorAll('#m-filter .hm-fimg')].filter(e => e.style.backgroundImage.includes('url')).length")
            check(th == 9, "celular: Filtro mostra a grade 3x3 com a tela do jogo (%s)" % th)
            pm.screenshot(path=str(SHOTS / "14-mobile-menu-filtro.png"))
            menu_close(pm)
        # vibracao: chamada com 12 ms; se o aparelho bloquear, avisa uma vez
        calls = pm.evaluate("window.__vib")
        check(calls and all(c == 30 for c in calls), "celular (%s): vibracao de 30 ms (forca Media, padrao) ao tocar (%s)" % (name, calls))
        # analogico: troca no menu Home, arrasta o botao
        set_dev(pm, [('m-stick', 'analog')]); pm.wait_for_timeout(400)
        check(pm.locator(".stick").is_visible() and not pm.locator(".dpad").is_visible(), "celular (%s): analogico aparece no lugar do D-pad" % name)
        sb = pm.locator(".stick").bounding_box(); cxs, cys = sb["x"] + sb["width"] / 2, sb["y"] + sb["height"] / 2
        pm.mouse.move(cxs, cys); pm.mouse.down(); pm.mouse.move(cxs + 200, cys, steps=6); pm.wait_for_timeout(150)
        r1 = f[0].evaluate("window.pico8_buttons[0]")
        kb = pm.locator(".st-knob").bounding_box()
        limited = (kb["x"] + kb["width"] / 2 - cxs) <= sb["width"] * 0.49
        pm.mouse.move(cxs - 60, cys - 60, steps=6); pm.wait_for_timeout(150)
        r2 = f[0].evaluate("window.pico8_buttons[0]")
        pm.mouse.move(cxs + 6, cys + 4, steps=3); pm.wait_for_timeout(100)
        r3 = f[0].evaluate("window.pico8_buttons[0]")
        pm.screenshot(path=str(SHOTS / ("16-analogico-%s.png" % name)))
        pm.mouse.up(); pm.wait_for_timeout(450)
        r4 = f[0].evaluate("window.pico8_buttons[0]")
        kb2 = pm.locator(".st-knob").bounding_box()
        centered = abs(kb2["x"] + kb2["width"] / 2 - cxs) < 2 and abs(kb2["y"] + kb2["height"] / 2 - cys) < 2
        check(r1 == 2 and r2 == 5 and r3 == 0 and r4 == 0, "celular (%s): analogico direita=R, diagonal=L+U, centro e soltar=nada (%s %s %s %s)" % (name, r1, r2, r3, r4))
        check(limited and centered, "celular (%s): botao do analogico fica dentro da base e volta ao centro" % name)
        set_dev(pm, [('m-style', 'translucido')]); pm.wait_for_timeout(400)
        pm.screenshot(path=str(SHOTS / ("16-analogico-translucido-%s.png" % name)))
        set_dev(pm, [('m-stick', 'dpad'), ('m-style', 'transparente')]); pm.wait_for_timeout(300)
        # estilo 2
        set_dev(pm, [("m-style", "translucido")]); pm.wait_for_timeout(500)
        pm.screenshot(path=str(SHOTS / ("13-mobile-translucido-%s.png" % name)))
        set_dev(pm, [("m-style", "transparente")])
        menu_open(pm)
        pm.click("[data-pl=exit]"); pm.wait_for_timeout(600)
        cm.close()
    check(not [e for e in errors if "favicon" not in e], "sem erros de JS no console (%s)" % [e for e in errors][:3])
terminar()
