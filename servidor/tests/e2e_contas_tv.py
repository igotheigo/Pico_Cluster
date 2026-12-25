"""Ponta a ponta (Chromium) - curador, Modo TV (so com o controle), toque como mouse e teclado virtual, iPhone.
Sozinha: python tests/e2e_contas_tv.py [pasta_de_capturas]   |   todas, ao mesmo tempo: python tests/e2e.py"""
import base64 as _b64  # noqa: F401

from e2e_base import *  # noqa: F401,F403

ADM = criar_admin()

with navegador() as (pw, br):
    ctx = br.new_context(viewport={"width": 1280, "height": 800}, device_scale_factor=1)
    page = ctx.new_page(); page.on("pageerror", lambda e: errors.append(str(e)))
    login(page, "igor", "segredo1")
    # ---- Curador: admin cria, curador avalia, nao ve Admin ----
    page.goto(URL + "/#/admin"); page.wait_for_selector("#newu")
    page.fill("#nu", "cura"); page.fill("#np", "senha123"); page.click("label:has(#nc)"); page.click("#newu button[type=submit]")
    page.wait_for_selector(".pill:has-text('curador')", timeout=5000)
    check(page.locator("[data-ucur]").count() >= 1, "admin ve Tornar/Remover curador")
    page.screenshot(path=str(SHOTS / "21-admin-curador.png"))
    cc = br.new_context(viewport={"width": 1280, "height": 800}); pc = cc.new_page(); login(pc, "cura", "senha123")
    check(pc.locator("[data-go=admin]").count() == 0, "curador nao ve a aba Admin")
    pc.goto(URL + "/#/biblioteca"); pc.wait_for_selector(".grid .card"); pc.locator(".card", has_text="Pico Hero").click(); pc.wait_for_selector("#sheet.on")
    check(pc.locator("[data-rename]").count() == 0, "curador nao ve Renomear")
    pc.click("[data-compat=perfeito]"); pc.wait_for_timeout(500)
    check("😄" in pc.inner_text("#sh-compat") and "avaliado por cura" in pc.inner_text("#sh-compat"), "curador avalia 😄 Perfeito")
    cc.close()
    # ---- Modo TV: controle de mentira (Gamepad padrao W3C) ----
    ct = br.new_context(viewport={"width": 1280, "height": 720})
    ct.add_init_script("""window.__gp = {b: Array(17).fill(false), ax: [0, 0, 0, 0]};
        Navigator.prototype.getGamepads = function () { var s = (window.top && window.top.__gp) || window.__gp;
          var mk = function (st, i, id, map) { return {id: id, index: i, connected: true, mapping: map, axes: st.ax.slice(),
                   buttons: st.b.map(function (p) { return {pressed: p, touched: p, value: p ? 1 : 0}; })}; };
          var s2 = (window.top && window.top.__gp2) || window.__gp2, out = [mk(s, 0, 'controle de teste', 'standard')];
          if (s2) out.push(mk(s2, 1, 'Controle Torto (Vendor: 0001)', ''));
          return out; };""")
    pt = ct.new_page(); pt.on("pageerror", lambda e: errors.append(str(e)))
    login(pt, "igor", "segredo1")
    pt.goto(URL + "/#/biblioteca"); pt.wait_for_selector(".grid .card"); pt.wait_for_timeout(300)
    pt.evaluate("window.__nav.start()")
    def press(*ks, hold=170):
        # segura ate o Modo TV ler o controle (ele le a cada quadro): espera 2 quadros com o botao apertado e 2 depois de
        # soltar, alem do tempo minimo. Com as 8 partes rodando juntas um quadro passava de 170 ms e o toque se perdia.
        pt.evaluate("""async ([ks, hold]) => {
            const q = () => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
            ks.forEach(k => window.__gp.b[k] = true); await q(); await new Promise(r => setTimeout(r, hold)); await q();
            ks.forEach(k => window.__gp.b[k] = false); await q(); await new Promise(r => setTimeout(r, 60)); }""", [list(ks), hold])
    act = lambda: pt.evaluate("(document.activeElement.dataset.game || document.activeElement.dataset.go || document.activeElement.textContent || '').trim().slice(0, 30)")
    press(13); a0 = act()
    press(15); a1 = act()
    check(a0 != "" and a1 != a0 and pt.evaluate("document.documentElement.classList.contains('padnav')"), "Modo TV: direcional move o foco (%s -> %s)" % (a0, a1))
    pt.screenshot(path=str(SHOTS / "19-modo-tv-foco.png"))
    while not pt.evaluate("!!document.activeElement.closest('.card')"):
        press(13)
    press(0); pt.wait_for_timeout(500)
    check(pt.locator("#sheet.on").count() == 1, "Modo TV: A abre o jogo focado")
    press(13); press(13); f_in = pt.evaluate("!!document.activeElement.closest('#sheet')")
    check(f_in, "Modo TV: com o detalhe aberto o foco fica dentro dele")
    def espera(js, ms=5000):   # com as 8 partes rodando juntas a maquina fica lenta: espera a condicao em vez de um tempo fixo
        try:
            pt.wait_for_function(js, timeout=ms); return True
        except Exception:
            return False
    press(1); espera("!document.querySelector('#sheet')")
    check(pt.locator("#sheet").count() == 0, "Modo TV: B fecha o detalhe")
    press(5); espera("document.querySelector('#tabs [aria-current=page]').dataset.go === 'loja'")
    check(pt.evaluate("document.querySelector('#tabs [aria-current=page]').dataset.go") == "loja", "Modo TV: RB vai para a proxima aba")
    press(4); espera("document.querySelector('#tabs [aria-current=page]').dataset.go === 'biblioteca'")
    pt.wait_for_selector("#page .card"); pt.wait_for_timeout(300)
    pt.evaluate("document.querySelector('#page .card').focus()"); press(1); espera("document.activeElement.matches('#tabs [aria-current=page]')", 3000)
    check(pt.evaluate("document.activeElement.matches('#tabs [aria-current=page]')"), "Modo TV: B sem nada aberto leva o foco para a aba atual")
    press(13); espera("!document.activeElement.closest('.nav')", 3000)
    check(pt.evaluate("!!document.activeElement.closest('.card')"), "Modo TV: descendo das abas volta para o jogo onde estava")
    check(pt.evaluate("document.querySelector('#tabs [aria-current=page]').dataset.go") == "biblioteca", "Modo TV: LB volta uma aba")
    # menu de filtros so com o controle: A abre, o foco fica dentro, A entra no grupo, B volta um nivel e depois fecha
    pt.wait_for_selector("[data-fopen]"); pt.evaluate("document.querySelector('[data-fopen]').focus()"); press(0); pt.wait_for_selector("#fm.on"); pt.wait_for_timeout(400)
    check(pt.evaluate("!!document.activeElement.closest('#fm')"), "Modo TV: A abre os Filtros com o foco dentro do menu")
    for _ in range(8):
        if pt.evaluate("document.activeElement.dataset.fpg === 'tipo'"): break
        press(13)
    press(0); pt.wait_for_timeout(450)
    check(pt.locator("#fm [data-fback]").count() == 1 and pt.evaluate("!!document.activeElement.closest('#fm .fm-list')"), "Modo TV: A entra em Tipo de jogo")
    press(1); pt.wait_for_timeout(450)
    check(pt.locator("#fm [data-fpg=tipo]").count() == 1, "Modo TV: B volta para a tela principal dos Filtros")
    press(1); pt.wait_for_timeout(600)
    check(pt.locator("#fm").count() == 0 and pt.evaluate("document.activeElement.matches('[data-fopen]')"), "Modo TV: B de novo fecha e o foco volta ao botao Filtros")
    pt.mouse.move(10, 10); pt.mouse.move(60, 60); pt.wait_for_timeout(100)
    check(not pt.evaluate("document.documentElement.classList.contains('padnav')"), "Modo TV: destaque some ao usar o mouse")
    # no jogo: Select + Start abre o menu, o jogo nao recebe o controle, B fecha
    pt.locator(".card", has_text="Celeste Classic").click(); pt.wait_for_selector("#sheet.on")
    pt.evaluate("window.__gp.b[6] = true")   # gatilho que a TV box le como apertado parado (Igor: "turbo infinito")
    pt.click("#sheet [data-play]")
    frt = None
    for _ in range(60):
        frt = [x for x in pt.frames if "/frame/game.html" in x.url]
        if frt and frt[0].evaluate("window.__ready === true"):
            break
        pt.wait_for_timeout(250)
    vistos = set()
    for _ in range(10):
        vistos.add(frt[0].evaluate("window.pico8_buttons[0]")); pt.wait_for_timeout(30)
    check(vistos == {0}, "botao ja apertado quando o jogo abre nao vira turbo infinito (%s)" % vistos)
    pt.evaluate("window.__gp.b[6] = false"); pt.wait_for_timeout(150)
    hold_read = lambda ks, slot=0: (pt.evaluate("ks => ks.forEach(k => window.__gp.b[k] = true)", list(ks)), pt.wait_for_timeout(160),
                                    frt[0].evaluate("window.pico8_buttons[%d]" % slot), pt.evaluate("ks => ks.forEach(k => window.__gp.b[k] = false)", list(ks)),
                                    pt.wait_for_timeout(120))[2]
    v = hold_read([13, 0])
    check(pt.locator("#player .homemenu.on").count() == 0 and v == 8 | 16 and frt[0].evaluate("window.pico8_buttons[0]") == 0,
          "Modo TV: no jogo, direcional e A vao para o jogo pelo PicoCluster (baixo+O = %s) e soltar zera" % v)
    check(frt[0].evaluate("navigator.getGamepads().length") == 0, "o jogo nao le o controle sozinho (quem le e o PicoCluster, com o mapa de botoes)")
    check(hold_read([9]) == 64, "Start do controle = Start do PICO-8 (bit 64)")
    nk = lambda c, d: pt.evaluate("([c, d]) => window.__pcNKey(c, d, 'BUTTON')", [c, d])
    nk(108, 1); pt.wait_for_timeout(160); vn = frt[0].evaluate("window.pico8_buttons[0]"); nk(108, 0); pt.wait_for_timeout(160)
    check(vn == 64 and frt[0].evaluate("window.pico8_buttons[0]") == 0, "Start que so chega pelo app Android (KEYCODE 108) = Start do PICO-8 (%s)" % vn)
    nk(109, 1); nk(108, 1); pt.wait_for_timeout(250); nk(108, 0); nk(109, 0); pt.wait_for_timeout(400)
    check(pt.locator("#player .homemenu.on").count() == 1, "Select+Start que chegam pelo app Android abrem o menu Home")
    press(1); pt.wait_for_timeout(400)
    pt.evaluate("window.__gp.b[6] = true"); seen = set()
    for _ in range(16):
        seen.add(frt[0].evaluate("window.pico8_buttons[0]")); pt.wait_for_timeout(23)
    pt.evaluate("window.__gp.b[6] = false"); pt.wait_for_timeout(120)
    check(seen == {0, 16} and frt[0].evaluate("window.pico8_buttons[0]") == 0, "LT do controle = turbo O (liga e desliga sozinho) (%s)" % seen)
    pt.evaluate("ks => ks.forEach(k => window.__gp.b[k] = true)", [8, 9]); pt.wait_for_timeout(60)
    combo = frt[0].evaluate("window.pico8_buttons[0]"); pt.wait_for_timeout(110)
    pt.evaluate("ks => ks.forEach(k => window.__gp.b[k] = false)", [8, 9]); pt.wait_for_timeout(400)
    opened = pt.locator("#player .homemenu.on").count() == 1
    check(pt.evaluate("document.activeElement && document.activeElement.classList.contains('hm-go')"), "Modo TV: ao abrir o menu o foco comeca em Continuar")
    check(combo & 64 == 0, "Select+Start (atalho do menu) nao pausa o jogo junto (%s)" % combo)
    pt.evaluate("window.__gp.ax[1] = 1"); pt.wait_for_timeout(160)        # analogico para baixo: no menu so move o foco
    blocked = frt[0].evaluate("window.pico8_buttons[0]") == 0 and pt.locator("#player .homemenu.on").count() == 1
    pt.evaluate("window.__gp.ax[1] = 0"); pt.wait_for_timeout(120)
    pt.screenshot(path=str(SHOTS / "19-modo-tv-menu.png"))
    press(13); in_menu = pt.evaluate("!!document.activeElement.closest('.homemenu')")
    check(opened and blocked and in_menu, "Modo TV: Select+Start abre o menu, jogo nao recebe o controle, foco no menu (%s %s %s)" % (opened, blocked, in_menu))
    press(1); pt.wait_for_timeout(400)
    check(pt.locator("#player .homemenu.on").count() == 0 and hold_read([0]) == 16, "Modo TV: B fecha o menu e devolve o controle ao jogo")
    # 2 jogadores: o 2o controle escreve em pico8_buttons[1]; da para trocar no menu Home
    pt.evaluate("window.__gp2 = {b: Array(17).fill(false), ax: [0, 0, 0, 0]}"); pt.wait_for_timeout(200)
    pt.evaluate("window.__gp2.ax[0] = 1"); pt.wait_for_timeout(160)
    two = frt[0].evaluate("[window.pico8_buttons[0], window.pico8_buttons[1]]")
    pt.evaluate("window.__gp2.ax[0] = 0"); pt.wait_for_timeout(150)
    check(two == [0, 2], "2 jogadores: analogico do 2o controle para a direita = jogador 2 (%s)" % two)
    pt.evaluate("PicoPlayer.dev.menuKey = 'select_start'"); press(8, 9, hold=150); pt.wait_for_timeout(400)
    pt.click("[data-pl=pg-players]"); pt.wait_for_timeout(400)
    pl_txt = pt.inner_text("#hm-body")
    check("J1" in pl_txt and "J2" in pl_txt and "Controle Torto" in pl_txt, "menu Home mostra os jogadores (%s)" % pl_txt.replace("\n", " "))
    pt.screenshot(path=str(SHOTS / "37-menu-jogadores.png"))
    pt.click("[data-pl=swapplayers]"); pt.wait_for_timeout(200); press(1); pt.wait_for_timeout(300)
    check(pt.locator("#player .homemenu.on").count() == 1 and pt.locator("#player .hm-main").is_visible(), "Modo TV: B numa tela de dentro volta para o menu principal")
    press(1); pt.wait_for_timeout(400)
    pt.evaluate("window.__gp2.ax[0] = 1"); pt.wait_for_timeout(160)
    two = frt[0].evaluate("[window.pico8_buttons[0], window.pico8_buttons[1]]")
    pt.evaluate("window.__gp2.ax[0] = 0"); pt.wait_for_timeout(150)
    check(two == [2, 0], "Trocar jogadores: o 2o controle vira o jogador 1 (%s)" % two)
    pt.evaluate("PicoPlayer.dev.swapPlayers = false")
    pt.evaluate("PicoPlayer.dev.menuKey = 'home'"); press(16); pt.wait_for_timeout(400)
    check(pt.locator("#player .homemenu.on").count() == 1, "Modo TV: atalho configuravel (botao Home do controle)")
    press(16); pt.wait_for_timeout(300)
    pt.evaluate("PicoPlayer.dev.menuKey = 'hold_select'"); pt.evaluate("window.__gp.b[8] = true"); pt.wait_for_timeout(1100); pt.evaluate("window.__gp.b[8] = false"); pt.wait_for_timeout(300)
    check(pt.locator("#player .homemenu.on").count() == 1, "Modo TV: atalho configuravel (segurar Select)")
    # remapear: o "Controle Torto" tem O e X trocados (O no botao 2, X no botao 0). Configura em Ajustes com o assistente.
    menu_back(pt); pt.click("[data-pl=exit]"); pt.wait_for_timeout(800)
    pt.goto(URL + "/#/ajustes"); pt.wait_for_selector("#padlist [data-padcfg]")
    check(pt.locator("#padlist [data-padcfg]").count() == 2, "Ajustes lista os 2 controles")
    pt.click("[data-padcfg='1']"); pt.wait_for_selector("#padwiz"); pt.wait_for_timeout(700)
    check(pt.locator("#padwiz .box").is_visible() and "Cima" in pt.inner_text("#padwiz"), "assistente abre pedindo Cima")
    pt.screenshot(path=str(SHOTS / "38-configurar-botoes.png"))
    def press2(k):   # aperta ate o assistente passar para o proximo passo e solta (ate 3 tentativas: o navegador de teste pode pular quadros)
        before = pt.inner_text("#padwiz .pw-name")
        for _try in range(3):
            pt.evaluate("k => window.__gp2.b[k] = true", k)
            moved = False
            for _ in range(40):
                pt.wait_for_timeout(25)
                if not pt.locator("#padwiz").count() or pt.inner_text("#padwiz .pw-name") != before:
                    moved = True; break
            pt.evaluate("k => window.__gp2.b[k] = false", k); pt.wait_for_timeout(300)   # o assistente precisa VER tudo solto antes do proximo
            if moved:
                return
    for k in (12, 13, 14, 15, 2, 0):        # cima, baixo, esquerda, direita, O (no 2), X (no 0)
        press2(k)
    pt.click("#pw-skip"); pt.wait_for_timeout(80); pt.click("#pw-skip"); pt.wait_for_timeout(80)   # turbos: padrao
    def pressN(c):   # botao que so chega pelo app Android
        pt.wait_for_timeout(200)   # o passo anterior (Pular) termina de trocar antes de ler o nome
        before = pt.inner_text("#padwiz .pw-name")
        pt.evaluate("c => window.__pcNKey(c, 1, 'BUTTON')", c)
        volta = pt.evaluate("c => c === 4 ? window.__pcBack() : null", c)   # o Voltar do Android vem junto quando e o BACK
        for _ in range(60):
            pt.wait_for_timeout(25)
            if not pt.locator("#padwiz").count() or pt.inner_text("#padwiz .pw-name") != before:
                break
        pt.wait_for_timeout(60)
        pt.evaluate("c => window.__pcNKey(c, 0, 'BUTTON')", c); pt.wait_for_timeout(300)
        return volta
    pressN(108)                              # Start pelo app (KEYCODE_BUTTON_START)
    volta = pressN(4)                        # Select que o controle manda como Voltar
    check(volta is True and pt.locator("#padwiz").count() == 1, "Voltar vindo do controle durante o assistente vira botao (nao fecha)")
    for _ in range(3):
        pt.click("#pw-skip"); pt.wait_for_timeout(150)
    pt.wait_for_timeout(300)
    try:   # o assistente fecha e grava depois do ultimo passo: espera gravar
        pt.wait_for_function("!document.querySelector('#padwiz') && !!localStorage.getItem('pc.padmaps')", timeout=4000)
    except Exception:
        print("passo do assistente:", pt.inner_text("#padwiz .pw-name") if pt.locator("#padwiz").count() else "fechado")
    saved = pt.evaluate("JSON.parse(localStorage.getItem('pc.padmaps') || '{}')['Controle Torto (Vendor: 0001)'] || {}")
    check(pt.locator("#padwiz").count() == 0 and saved and saved["o"] == [{"b": 2}] and saved["x"] == [{"b": 0}] and saved["start"] == [{"k": "n108"}] and saved["select"] == [{"k": "n4"}],
          "assistente salva o mapa deste controle neste aparelho (%s)" % saved)
    check("Voltar ao padrão" in pt.inner_text("#padlist"), "controle configurado aparece com Voltar ao padrao")
    pt.screenshot(path=str(SHOTS / "38-controles-fisicos.png"))
    st2 = pt.evaluate("(() => { window.__gp2.b[2] = true; const g = navigator.getGamepads()[1]; const r = PicoPads.read(g); window.__gp2.b[2] = false; return [r.o, r.x]; })()")
    st1 = pt.evaluate("(() => { window.__gp.b[2] = true; const g = navigator.getGamepads()[0]; const r = PicoPads.read(g); window.__gp.b[2] = false; return [r.o, r.x]; })()")
    check(st2 == [True, False] and st1 == [False, True], "botao 2 vira O no controle configurado e continua X no outro (%s %s)" % (st2, st1))
    pt.click("[data-padtest='0']"); pt.wait_for_selector("#padtest")
    pt.evaluate("window.__gp.b[9] = true"); pt.wait_for_timeout(200)
    acesos = pt.evaluate("[...document.querySelectorAll('#padtest .pt-b.on')].map(e => e.firstChild.textContent)")
    pt.screenshot(path=str(SHOTS / "39-testar-controle.png"))
    pt.evaluate("window.__gp.b[9] = false"); pt.wait_for_timeout(150)
    check(acesos == ["Start"] and pt.locator("#padtest .pt-b").count() >= 17, "Testar controle acende o botao apertado (%s)" % acesos)
    press(1); pt.wait_for_timeout(200)
    check(pt.locator("#padtest").count() == 1, "Testar controle: apertar B e teste, nao fecha")
    pt.click("#pt-close"); pt.wait_for_timeout(400)
    check(pt.locator("#padtest").count() == 0 and not pt.evaluate("window.__padWizard"), "Testar controle fecha em Fechar")
    pt.click("[data-padreset='1']"); pt.wait_for_timeout(200)
    check(pt.evaluate("JSON.parse(localStorage.getItem('pc.padmaps') || '{}')['Controle Torto (Vendor: 0001)']") is None, "Voltar ao padrao apaga o mapa")
    ct.close()
    # ---- toque como mouse e teclado virtual (celular) ----
    cmz = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, has_touch=True, is_mobile=True)
    pz = cmz.new_page(); pz.on("pageerror", lambda e: errors.append(str(e))); login(pz, "igor", "segredo1")
    pz.goto(URL + "/#/biblioteca"); pz.wait_for_selector(".grid .card"); pz.locator(".card", has_text="Mouse Paint").click(); pz.wait_for_selector("#sheet.on"); pz.click("#sheet [data-play]")
    fz = None
    for _ in range(60):
        fz = [x for x in pz.frames if "/frame/game.html" in x.url]
        if fz and fz[0].evaluate("window.__ready === true"):
            break
        pz.wait_for_timeout(250)
    check(pz.evaluate("document.getElementById('player').classList.contains('mousemode')"), "jogo com tag Mouse liga o toque como mouse sozinho no celular")
    lb = pz.locator(".mouse-layer").bounding_box()
    pz.mouse.move(lb["x"] + lb["width"] / 2, lb["y"] + lb["height"] / 2); pz.mouse.down(); pz.wait_for_timeout(80)
    m1 = fz[0].evaluate("pico8_mouse.slice()")
    pz.mouse.move(lb["x"] + lb["width"] * 0.25, lb["y"] + lb["height"] * 0.75, steps=4); pz.wait_for_timeout(80)
    m2 = fz[0].evaluate("pico8_mouse.slice()")
    pz.mouse.up(); pz.wait_for_timeout(80)
    m3 = fz[0].evaluate("pico8_mouse.slice()")
    check(m1 == [64, 64, 1] and m2 == [32, 96, 1] and m3[2] == 0, "toque vira mouse: centro=[64,64,clique], arrastar segura, soltar solta (%s %s %s)" % (m1, m2, m3))
    cdp = cmz.new_cdp_session(pz)   # toque de verdade (pointerType touch) para o "segurar"
    pt0 = [{"x": lb["x"] + 10, "y": lb["y"] + 10}]
    cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": pt0}); pz.wait_for_timeout(700)
    m4 = fz[0].evaluate("pico8_mouse.slice()")
    cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []}); pz.wait_for_timeout(60)
    check(m4[2] == 2, "segurar o dedo parado vira clique direito (%s)" % m4)
    menu_open(pz)
    check(pz.locator("[data-pl=mouse][aria-pressed=true]").count() == 1 and pz.locator("[data-pl=kb]").count() == 1, "jogo de mouse: menu Home mostra os atalhos Mouse (ligado) e Teclado")
    pz.click("[data-pl=mouse]"); pz.wait_for_timeout(200)
    check(not pz.locator(".mouse-layer").is_visible(), "desligar no menu tira a camada de mouse")
    pz.click("[data-pl=kb]"); pz.wait_for_timeout(300)
    check(pz.evaluate("document.activeElement.classList.contains('kb-input')") and pz.locator(".kb-close").is_visible(), "Abrir teclado foca o campo e mostra Fechar teclado")
    pz.keyboard.type("aZ1"); pz.keyboard.press("Enter"); pz.wait_for_timeout(200)
    keys = fz[0].evaluate("window.__keys.slice()")
    want = ["keypress:a:97:97", "keypress:Z:90:90", "keypress:1:49:49", "keydown:Enter:13:0"]
    check(all(k in keys for k in want) and "keydown:a:65:0" in keys, "teclas chegam ao jogo (keydown/keypress/keyup) (%s)" % keys[:8])
    pz.screenshot(path=str(SHOTS / "22-teclado.png"))
    pz.click(".kb-close"); pz.wait_for_timeout(200)
    check(not pz.evaluate("document.activeElement.classList.contains('kb-input')"), "Fechar teclado tira o foco")
    cmz.close()
    ci = br.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True,
                        user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 18_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.2 Mobile/15E148 Safari/604.1")
    ci.add_init_script("Object.defineProperty(Navigator.prototype, 'vibrate', {value: undefined}); window.__sw = 0; document.addEventListener('click', function (e) { if (e.target.matches && e.target.matches('input[switch]')) window.__sw++; }, true);")
    pi = ci.new_page(); login(pi, "igor", "segredo1")
    pi.goto(URL + "/#/biblioteca"); pi.wait_for_selector(".grid .card"); pi.locator(".card", has_text="Celeste Classic").click(); pi.wait_for_selector("#sheet.on"); pi.click("#sheet [data-play]")
    pi.wait_for_selector("#player.on"); pi.wait_for_timeout(1500)
    bb = pi.locator(".btnab.A").bounding_box(); pi.mouse.move(bb["x"] + 20, bb["y"] + 20); pi.mouse.down(); pi.wait_for_timeout(100); pi.mouse.up()
    check(pi.evaluate("window.__sw") >= 1 and "vibra" not in pi.evaluate("document.getElementById('toast').textContent"), "iPhone: toque haptico pelo interruptor do iOS (%s)" % pi.evaluate("window.__sw"))
    ci.close()
    # ---------- app Android (WebView): o botao Voltar e o endereco do servidor em Ajustes ----------
    ca = br.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)
    ca.add_init_script("window.__trocou = 0; window.PicoApp = {endereco: function () { return 'https://teste.ts.net:10443/'; }, versao: function () { return '1.0'; }, salvar: function () {}, trocar: function () { window.__trocou++; }, insets: function () { return '34.5,0,0,0'; }};")
    pa = ca.new_page(); pa.on("pageerror", lambda e: errors.append(str(e))); login(pa, "igor", "segredo1")
    pa.goto(URL + "/#/biblioteca"); pa.wait_for_selector(".grid .card")
    voltar = lambda: pa.evaluate("window.__pcBack()")
    check(pa.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--safe-t').trim()") == "34.5px", "app Android: furo da camera vira --safe-t (o topo da tela e usado sem nada embaixo do furo)")
    pa.evaluate("__pcInsets(0, 20, 0, 0)")
    check(pa.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--safe-r').trim()") == "20px", "app Android: celular deitado atualiza o lado do furo")
    pa.click("[data-fopen]"); pa.wait_for_selector("#fm.on"); pa.wait_for_timeout(300); pa.click("#fm [data-fpg=col]"); pa.wait_for_timeout(300)
    check(voltar() is True and pa.locator("#fm [data-fpg]").count() >= 1, "app Android: Voltar no menu Filtros volta um nivel")
    check(voltar() is True, "app Android: Voltar de novo fecha os Filtros"); pa.wait_for_selector("#fm", state="detached")
    pa.locator(".card").first.click(); pa.wait_for_selector("#sheet.on"); pa.wait_for_timeout(400)
    check(voltar() is True, "app Android: Voltar fecha a ficha do jogo"); pa.wait_for_timeout(600)
    check(pa.locator("#sheet.on").count() == 0 and pa.evaluate("location.hash") == "#/biblioteca", "app Android: depois de fechar a ficha fica em Jogos")
    check(voltar() is True and pa.evaluate("location.hash") == "#/lobby", "app Android: Voltar em outra aba vai para o Lobby")
    pa.wait_for_timeout(300)
    check(voltar() is False, "app Android: Voltar no Lobby sem nada aberto = o app vai para o fundo")
    pa.goto(URL + "/#/ajustes"); pa.wait_for_selector("[data-appserver]")
    av = pa.inner_text("#appver")
    check("1.0" in av and "versão nova (1.3)" in av and "/app.apk" in av, "Ajustes avisa que tem app Android novo (%s)" % av.replace("\n", " "))
    check("teste.ts.net" in pa.inner_text("#page"), "app Android: Ajustes mostra o endereco do servidor")
    pa.click("[data-appserver]")
    check(pa.evaluate("window.__trocou") == 1, "app Android: Trocar abre a tela do endereco")
    pa.locator("[data-appserver]").locator("xpath=ancestor::section").screenshot(path=str(SHOTS / "60-app-android-ajustes.png"))
    pa.goto(URL + "/#/biblioteca"); pa.wait_for_selector(".grid .card"); pa.locator(".card", has_text="Celeste Classic").click(); pa.wait_for_selector("#sheet.on"); pa.click("#sheet [data-play]")
    pa.wait_for_selector("#player.on"); pa.wait_for_timeout(1500)
    check(voltar() is True and pa.evaluate("PC.hmOpen()"), "app Android: Voltar no jogo abre o menu Home (nao sai do jogo)")
    pa.wait_for_timeout(400)
    check(voltar() is True and not pa.evaluate("PC.hmOpen()") and pa.evaluate("PicoPlayer.on"), "app Android: Voltar de novo fecha o menu e volta ao jogo")
    ca.close()

    # ---------- TV box (app Android na Mi Box S): controle remoto = setas + OK; Voltar pelo app ----------
    # (aqui com o layout da TV DESLIGADO em Ajustes: confere o motor de foco no visual do PC; o layout da TV vem depois)
    STUB_TV = "window.PicoApp = {endereco: function () { return 'http://100.80.17.50:8097/'; }, versao: function () { return '1.3'; }, salvar: function () {}, trocar: function () {}, insets: function () { return '0,0,0,0'; }, tv: function () { return true; }};"
    cv = br.new_context(viewport={"width": 960, "height": 540})
    cv.add_init_script(STUB_TV + "localStorage.setItem('pc.dev', JSON.stringify({tvui: 'off'}));")
    pv = cv.new_page(); pv.on("pageerror", lambda e: errors.append(str(e))); login(pv, "igor", "segredo1")
    pv.goto(URL + "/#/biblioteca"); pv.wait_for_selector(".grid .card"); pv.wait_for_timeout(300)
    foco = lambda: pv.evaluate("(document.activeElement.dataset.game ? 'card:' + document.activeElement.dataset.game : document.activeElement.dataset.go ? 'tab:' + document.activeElement.dataset.go : document.activeElement.id || document.activeElement.className || document.activeElement.tagName)")
    pv.keyboard.press("ArrowDown"); pv.wait_for_timeout(250)
    f1 = foco()
    check(f1.startswith("card:") and pv.evaluate("document.documentElement.classList.contains('padnav')"), "TV: seta do remoto foca o 1o jogo com o destaque do Modo TV (%s)" % f1)
    pv.keyboard.press("ArrowRight"); pv.wait_for_timeout(250); f2 = foco()
    check(f2.startswith("card:") and f2 != f1, "TV: seta para o lado vai para o proximo jogo")
    pv.screenshot(path=str(SHOTS / "61-tv-remoto-foco.png"))
    # regras novas do foco (Igor: "a selecao fica pulando entre os menus de cima e as outras opcoes")
    seta = lambda k: (pv.keyboard.press(k), pv.wait_for_timeout(180))
    rect = lambda: pv.evaluate("(() => { const r = document.activeElement.getBoundingClientRect(); return [r.left, r.top + scrollY, r.width, r.height]; })()")
    zona = lambda: pv.evaluate("document.activeElement.closest('.nav') ? 'abas' : document.activeElement.closest('#mplayer') ? 'musica' : 'pagina'")
    pv.evaluate("document.documentElement.classList.add('rm')")   # rolagem instantanea: medir sem animacao no meio
    g0 = foco(); y0 = pv.evaluate("document.activeElement.getBoundingClientRect().top + scrollY")
    for _ in range(12):
        seta("ArrowRight")
    check(zona() == "pagina" and foco().startswith("card:") and abs(pv.evaluate("document.activeElement.getBoundingClientRect().top + scrollY") - y0) < 5,
          "TV: direita ate o fim da fileira para no ultimo jogo (nao pula para as abas)")
    for _ in range(12):
        seta("ArrowLeft")
    check(foco().startswith("card:") and pv.evaluate("(() => { const L = document.activeElement.getBoundingClientRect().left; return [...document.querySelectorAll('#page .card')].every(c => c.getBoundingClientRect().left >= L - 1); })()"),
          "TV: esquerda ate o comeco para no 1o jogo da fileira")
    seta("ArrowRight"); seta("ArrowRight"); c2 = rect(); f2 = foco()
    seta("ArrowDown"); c3 = rect()
    check(foco().startswith("card:") and c3[1] > c2[1] + 20 and abs((c3[0] + c3[2] / 2) - (c2[0] + c2[2] / 2)) < c2[2] / 2, "TV: para baixo vai para o jogo da mesma coluna na fileira de baixo")
    seta("ArrowUp"); check(foco() == f2, "TV: para cima volta para o mesmo jogo")
    seta("ArrowUp"); z1, f_bar = zona(), foco()
    check(z1 == "pagina" and not f_bar.startswith("card:"), "TV: acima dos jogos vem a barra da pagina (busca/Filtros), nao as abas (%s)" % f_bar)
    seta("ArrowUp")
    check(foco() == "tab:biblioteca", "TV: so do topo da pagina sobe para as abas, na aba atual (%s)" % foco())
    seta("ArrowRight"); seta("ArrowLeft")
    check(foco() == "tab:biblioteca", "TV: esquerda/direita andam so entre as abas")
    seta("ArrowDown")
    check(foco() == f_bar, "TV: descendo das abas volta para onde estava na pagina (%s)" % foco())
    nav_b = pv.evaluate("document.querySelector('.nav').getBoundingClientRect().bottom")
    for _ in range(6):
        seta("ArrowDown")
        if foco().startswith("card:"):
            check(pv.evaluate("document.activeElement.getBoundingClientRect().top") >= nav_b - 1, "TV: jogo escolhido nunca fica atras das abas")
    if pv.locator("#mplayer:not([hidden])").count():
        for _ in range(6):
            seta("ArrowDown")
        check(zona() == "musica", "TV: do fim da pagina, para baixo chega na pilula da musica")
        seta("ArrowUp"); check(zona() == "pagina" and foco().startswith("card:"), "TV: da pilula, para cima volta para os jogos")
    pv.goto(URL + "/#/lobby"); pv.wait_for_selector("#page .card"); pv.wait_for_timeout(400)
    pv.evaluate("document.activeElement && document.activeElement.blur()")
    pegou_seta = False
    for k in ["ArrowDown"] * 3 + ["ArrowRight"] * 4 + ["ArrowDown"] * 3 + ["ArrowUp"] * 6:
        seta(k); pegou_seta = pegou_seta or pv.evaluate("document.activeElement.matches('.rn')")
    check(not pegou_seta, "TV: as setinhas das fileiras do Lobby ficam fora do caminho do controle")
    pv.goto(URL + "/#/biblioteca"); pv.wait_for_selector(".grid .card"); pv.wait_for_timeout(300)
    pv.evaluate("document.activeElement && document.activeElement.blur()"); seta("ArrowDown")
    pv.keyboard.press("Enter"); pv.wait_for_selector("#sheet.on"); pv.wait_for_timeout(400)
    check(pv.locator("#sheet.on").count() == 1, "TV: OK abre o jogo focado")
    pv.keyboard.press("ArrowDown"); pv.wait_for_timeout(250)
    check(pv.evaluate("!!document.activeElement.closest('#sheet')"), "TV: com a ficha aberta o foco fica dentro dela")
    pv.screenshot(path=str(SHOTS / "62-tv-ficha.png"))
    check(pv.evaluate("window.__pcBack()") is True, "TV: Voltar do remoto fecha a ficha"); pv.wait_for_timeout(600)
    for _ in range(8):
        if foco().startswith("tab:"): break
        pv.keyboard.press("ArrowUp"); pv.wait_for_timeout(200)
    check(foco().startswith("tab:"), "TV: subindo chega na barra de abas (%s)" % foco())
    pv.keyboard.press("ArrowRight"); pv.wait_for_timeout(200); alvo = foco()
    pv.keyboard.press("Enter"); pv.wait_for_timeout(600)
    check(alvo.startswith("tab:") and pv.evaluate("location.hash") == "#/" + alvo[4:], "TV: OK na aba abre a aba (%s)" % alvo)
    pv.goto(URL + "/#/biblioteca"); pv.wait_for_selector(".grid .card"); pv.wait_for_timeout(300)
    pv.focus("#q"); pv.keyboard.type("cel"); pv.keyboard.press("ArrowLeft"); pv.wait_for_timeout(150)
    check(foco() == "q" and pv.evaluate("document.activeElement.selectionStart") == 2, "TV: no campo de busca as setas andam no texto")
    pv.keyboard.press("ArrowDown"); pv.wait_for_timeout(250)
    check(foco() != "q", "TV: seta para baixo sai do campo de busca")
    pv.fill("#q", "")
    pv.evaluate("document.querySelector('[data-fopen]').focus()"); pv.keyboard.press("Enter"); pv.wait_for_selector("#fm.on"); pv.wait_for_timeout(400)
    pv.keyboard.press("ArrowDown"); pv.wait_for_timeout(200)
    check(pv.evaluate("!!document.activeElement.closest('#fm')"), "TV: Filtros abre com OK e o foco anda dentro do menu")
    pv.evaluate("window.__pcBack()"); pv.wait_for_selector("#fm", state="detached")
    # som no TV box: o jogo cria o AudioContext com folga maior (latencyHint 'playback') - antes craquelava na Mi Box S
    pv.goto(URL + "/#/biblioteca"); pv.wait_for_selector(".grid .card"); pv.locator(".card", has_text="Dank Tomb").click(); pv.wait_for_selector("#sheet.on"); pv.click("#sheet [data-play]")
    pv.wait_for_selector("#player.on"); pv.wait_for_timeout(1500)
    fr = [f for f in pv.frames if f != pv.main_frame][0]
    lv = fr.evaluate("[location.search.includes('&w=1'), window.__pcWasm, window.__leve || false, window.__ready]")
    check(lv == [True, "ok", True, True], "TV: o jogo abre no modo leve (WebAssembly) e carrega (%s)" % lv)
    au = fr.evaluate("(() => { const c = new AudioContext(); const r = [window.__pcAudioTV || 0, c instanceof AudioContext, typeof c.createGain]; c.close(); return r; })()")
    check(au == [1, True, "function"], "TV: o jogo abre o som com folga maior e o AudioContext continua normal (%s)" % au)
    # som em fila (somfila.js): o jeito do PICO-8 oficial (ScriptProcessor de 1 canal que le data.length) toca de verdade
    fila = fr.evaluate("""async () => { const API = window.AudioContext, c = new API(), n = c.createScriptProcessor(1024, 1, 1), lens = [];
        let k = 0; n.onaudioprocess = function (e) { k++; const d = e.outputBuffer.getChannelData(0); lens.push(d.length); for (let j = 0; j < d.length; j++) d[j] = 0.5; };
        const an = c.createAnalyser(); an.fftSize = 2048; an.connect(c.destination); n.connect(an);
        await c.resume(); await new Promise(r => setTimeout(r, 900));
        const t = new Float32Array(2048); an.getFloatTimeDomainData(t); let mx = 0; for (const v of t) mx = Math.max(mx, v);
        const r = { fila: window.__pcAudioFila || 0, real: n instanceof ScriptProcessorNode, k: k, lens: [...new Set(lens)], som: Math.round(mx * 100) / 100,
          pedacos: window.PicoSomFila.info.pedacos, faltas: window.PicoSomFila.info.faltas, estado: c.state };
        n.disconnect(); c.close(); return r; }""")
    check(fila["fila"] == 1 and not fila["real"] and fila["lens"] == [1024] and fila["k"] >= 20 and fila["som"] == 0.5 and fila["pedacos"] > 5,
          "TV: som do PICO-8 vai em fila (pedacos prontos com hora marcada) e chega na saida (%s)" % fila)
    # a fila com um relogio de mentira: pedacos colados, buraco aumenta a folga (e guarda), pausa nao perde nem repete nada
    fl = fr.evaluate("""async () => { const st = [], esp = ms => new Promise(r => setTimeout(r, ms)), antes = window.PicoSomFila.info.faltas;
        const c = { state: 'running', sampleRate: 48000, currentTime: 1, baseLatency: 0, createBuffer: (k, l, sr) => new AudioBuffer({ numberOfChannels: k, length: l, sampleRate: sr }),
          createBufferSource: () => ({ connect() {}, start(t) { st.push(t); } }) };
        const n = window.PicoSomFila.fila(c, 1024, 1); n.onaudioprocess = e => e.outputBuffer.getChannelData(0).fill(0.5); n.connect({}); await esp(150);
        const colado = a => a.every((t, i) => !i || Math.abs(t - a[i - 1] - 1024 / 48000) < 1e-6);
        const r = { ini: st.length, fim: st[st.length - 1] + 1024 / 48000, colado: colado(st) };
        c.currentTime = 1.15; await esp(120); r.segue = colado(st) && st.length > r.ini;
        c.state = 'suspended'; const p0 = st.length; await esp(120); r.pausa = st.length === p0; c.state = 'running'; await esp(120); r.volta = colado(st);
        c.currentTime = 9; await esp(120); r.faltas = window.PicoSomFila.info.faltas - antes; r.folga = parent.localStorage.getItem('pc.tvsom.folga2');
        r.depois = st[st.length - 1] > 9.2; n.disconnect(); parent.localStorage.removeItem('pc.tvsom.folga2'); return r; }""")
    check(fl["colado"] and fl["segue"] and fl["fim"] >= 1.2 and fl["pausa"] and fl["volta"], "TV: fila do som com 200 ms prontos, pedacos colados, e a pausa nao perde nem repete som (%s)" % fl)
    check(fl["faltas"] == 1 and fl["folga"] == "0.26" and fl["depois"], "TV: faltou som, a folga aumenta e fica guardada neste aparelho (%s)" % fl)
    pv.wait_for_timeout(2200)
    inf = pv.evaluate("JSON.parse(localStorage.getItem('pc.tvsom.info') || 'null')")
    check(inf is not None and inf["leve"] is True and "faltas" in inf and inf["folga"] >= 200, "TV: o jogo guarda como foi o som (faltas e folga) neste aparelho (%s)" % inf)
    pv.evaluate("window.__pcBack()"); pv.wait_for_selector("#player .homemenu.on"); pv.wait_for_timeout(400); pv.click("[data-pl=exit]"); pv.wait_for_selector("#sheet.on")
    pv.evaluate("window.__pcBack()"); pv.wait_for_selector("#sheet", state="detached"); pv.wait_for_timeout(200)
    pv.goto(URL + "/#/ajustes"); pv.wait_for_selector("#tvsom")
    tx = pv.inner_text("#tvsom-info")
    check("Último jogo" in tx and pv.get_attribute("[data-tvsom=fila]", "aria-pressed") == "true", "Ajustes (TV): Som dos jogos em Fila e como foi o ultimo jogo (%s)" % tx)
    pv.locator("#tvsom").locator("xpath=ancestor::section").screenshot(path=str(SHOTS / "61-som-dos-jogos-tv.png"))
    pv.click("[data-tvsom=normal]"); pv.wait_for_timeout(200)
    check(pv.evaluate("localStorage.getItem('pc.tvsom')") == "normal", "Ajustes (TV): Som Normal fica salvo neste aparelho")
    pv.goto(URL + "/#/biblioteca"); pv.wait_for_selector(".grid .card"); pv.locator(".card", has_text="Dank Tomb").click(); pv.wait_for_selector("#sheet.on"); pv.click("#sheet [data-play]")
    pv.wait_for_selector("#player.on"); pv.wait_for_timeout(1500)
    fr3 = [f for f in pv.frames if f != pv.main_frame][0]
    nm = fr3.evaluate("(() => { const c = new AudioContext(), n = c.createScriptProcessor(1024, 1, 1), r = [n instanceof ScriptProcessorNode, window.__pcAudioTV || 0]; c.close(); return r; })()")
    check(nm == [True, 1], "TV com som Normal: o ScriptProcessor e o de verdade, com a folga na saida (%s)" % nm)
    pv.evaluate("window.__pcBack()"); pv.wait_for_selector("#player .homemenu.on"); pv.wait_for_timeout(400); pv.click("[data-pl=exit]"); pv.wait_for_selector("#sheet.on")
    pv.evaluate("window.__pcBack()"); pv.wait_for_selector("#sheet", state="detached"); pv.wait_for_timeout(200)
    # navegador da TV que recusa o WebAssembly deste jogo: abre sozinho pelo modo normal e nao tenta de novo
    pv.add_init_script("if (location.search.includes('w=1')) { WebAssembly.instantiate = WebAssembly.instantiateStreaming = () => Promise.reject(new Error('recusado')); }")
    pv.locator(".card", has_text="Driftmania").click(); pv.wait_for_selector("#sheet.on"); pv.click("#sheet [data-play]")
    ok_n = False
    for _ in range(60):
        f4 = [f for f in pv.frames if "/frame/game.html" in f.url]
        if f4 and "w=1" not in f4[0].url and f4[0].evaluate("window.__ready === true"):
            ok_n = True; break
        pv.wait_for_timeout(250)
    errors[:] = [e for e in errors if e != "recusado"]   # so o erro que este teste provoca de proposito
    desl = pv.evaluate("JSON.parse(localStorage.getItem('pc.tvwasm.off') || '[]').length")
    check(ok_n and desl == 1, "TV: jogo que nao abre no modo leve volta sozinho para o normal, e isso fica lembrado (%s, %s)" % (ok_n, desl))
    cv.close()

    # ---------- Layout da TV (estilo Apple TV): liga sozinho no app da TV (pedido do Igor 25/12) ----------
    ctv = br.new_context(viewport={"width": 960, "height": 540}); ctv.add_init_script(STUB_TV)
    pt2 = ctv.new_page(); pt2.on("pageerror", lambda e: errors.append(str(e))); login(pt2, "igor", "segredo1")
    pt2.evaluate("fetch('/api/games/' + (window.PC.S.games.find(g => g.title === 'Dank Tomb') || {}).id + '/state', {method: 'PUT', headers: {'X-PC': '1', 'Content-Type': 'application/json'}, body: JSON.stringify({favorite: true})})")
    pt2.evaluate("document.documentElement.classList.add('rm')")
    t2 = lambda k: (pt2.keyboard.press(k), pt2.wait_for_timeout(200))
    f2 = lambda: pt2.evaluate("(() => { const e = document.activeElement; return e.dataset.game ? 'card:' + e.dataset.game : e.dataset.go ? 'tab:' + e.dataset.go : e.dataset.play ? 'jogar' : e.id || e.className || e.tagName; })()")
    fora = lambda: pt2.evaluate("document.documentElement.classList.contains('tv-abas-fora')")
    pt2.goto(URL + "/#/biblioteca"); pt2.wait_for_selector("#gal .grid .card"); pt2.wait_for_timeout(500)
    abas = pt2.evaluate("[...document.querySelectorAll('#tabs .tab')].map(t => t.dataset.go)")
    check(pt2.evaluate("document.documentElement.classList.contains('tv')") and f2() == "tab:biblioteca" and abas == ["lobby", "biblioteca", "favoritos", "loja", "ajustes"],
          "Layout TV: liga sozinho no app da TV, abas Lobby/Jogos/Favoritos/Loja/Ajustes (sem Admin) e comeca na aba atual (%s %s)" % (f2(), abas))
    cols = pt2.evaluate("getComputedStyle(document.querySelector('#gal .grid')).gridTemplateColumns.split(' ').length")
    vidro = pt2.evaluate("getComputedStyle(document.querySelector('#gal .card')).backdropFilter")
    check(cols == 6 and vidro in ("none", ""), "Layout TV: grade de 6 capas por linha, sem vidro em cada capa (pesa na TV box) (%s, %s)" % (cols, vidro))
    check(not pt2.locator("[data-upload]").count(), "Layout TV: sem Adicionar cartuchos (fica no PC e no celular)")
    t2("ArrowDown")
    check(pt2.evaluate("!!document.activeElement.closest('#page .toolbar')"), "Layout TV: abaixo das abas vem a barra da pagina (busca, Filtros) (%s)" % f2())
    t2("ArrowDown"); c_a = f2()
    check(c_a.startswith("card:") and fora(), "Layout TV: o foco entra nos jogos e as abas saem de cena (%s)" % c_a)
    t2("ArrowRight"); c_b = f2()
    try:
        pt2.wait_for_function("new DOMMatrix(getComputedStyle(document.activeElement).transform).a > 1.05", timeout=2000)
    except Exception:
        pass
    esc = pt2.evaluate("(() => { const m = new DOMMatrix(getComputedStyle(document.activeElement).transform); return m.a; })()")
    check(c_b.startswith("card:") and c_b != c_a and esc > 1.05, "Layout TV: o jogo escolhido cresce, como no Apple TV (escala %.2f)" % esc)
    pt2.screenshot(path=str(SHOTS / "63-tv-layout-jogos.png"))
    t2("ArrowUp"); t2("ArrowUp")
    check(f2() == "tab:biblioteca" and not fora(), "Layout TV: subindo ate o topo, as abas voltam (%s)" % f2())
    if pt2.locator("#mplayer:not([hidden])").count():
        for _ in range(6):
            t2("ArrowRight")
        check(pt2.evaluate("!!document.activeElement.closest('#mplayer')"), "Layout TV: a pilula da musica fica na fileira das abas (direita da ultima aba)")
        t2("ArrowLeft")
    # ficha em tela cheia: so Jogar, Favoritar, Status, Emulador e Colecoes; ao fechar, o foco volta para o mesmo jogo
    pt2.goto(URL + "/#/biblioteca"); pt2.wait_for_selector("#gal .grid .card"); pt2.wait_for_timeout(400)
    t2("ArrowDown"); t2("ArrowDown"); t2("ArrowDown"); t2("ArrowRight"); gsel = f2()
    pt2.keyboard.press("Enter"); pt2.wait_for_selector("#sheet.tvs.on"); pt2.wait_for_timeout(500)
    tela = pt2.evaluate("(() => { const r = document.querySelector('#sheet').getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height)]; })()")
    check(f2() == "jogar" and tela == [960, 540], "Layout TV: a ficha abre em tela cheia com o foco no Jogar (%s %s)" % (f2(), tela))
    tem = pt2.evaluate("['[data-statusseg]', '[data-coreseg]', '#sh-cols', '[data-fav]', 'a[href$=\"/download\"]', '[data-offline]', '#notes', '[data-rename]', '[data-backups]'].map(q => !!document.querySelector('#sheet ' + q))")
    check(tem == [True] * 4 + [False] * 5, "Layout TV: ficha com Jogar, Favoritar, Status, Emulador e Colecoes; sem Baixar, Offline, Anotacoes, Renomear e backups (%s)" % tem)
    pt2.screenshot(path=str(SHOTS / "64-tv-layout-ficha.png"))
    t2("ArrowDown"); t2("ArrowDown")
    check(pt2.evaluate("!!document.activeElement.closest('#sheet')"), "Layout TV: na ficha o foco fica dentro dela")
    check(pt2.evaluate("window.__pcBack()") is True, "Layout TV: Voltar fecha a ficha"); pt2.wait_for_timeout(900)
    check(f2() == gsel, "Layout TV: fechando a ficha, o foco volta para o mesmo jogo (%s / %s)" % (f2(), gsel))
    # Lobby em fileiras: Escolha do dia, Favoritos, Todos de A a Z
    pt2.goto(URL + "/#/lobby"); pt2.wait_for_selector("#page .tv-row .card"); pt2.wait_for_timeout(500)
    fil = pt2.evaluate("[...document.querySelectorAll('#page .tv-row h2')].map(h => h.textContent)")
    check("Favoritos" in fil and "Todos de A a Z" in fil and pt2.locator("#page .tv-hero [data-play]").count() == 1 and not pt2.locator("#page .page-head").count(),
          "Layout TV: Lobby com a Escolha do dia e fileiras (Favoritos, Todos de A a Z) (%s)" % fil)
    t2("ArrowDown"); check(f2() == "jogar", "Layout TV: no Lobby, abaixo das abas vem o Jogar da Escolha do dia (%s)" % f2())
    t2("ArrowDown"); check(f2().startswith("card:"), "Layout TV: depois vem a 1a fileira de jogos")
    pt2.screenshot(path=str(SHOTS / "65-tv-layout-lobby.png"))
    # Admin fica so no PC e no celular; Ajustes > Tela > Layout da TV liga/desliga neste aparelho
    pt2.goto(URL + "/#/admin"); pt2.wait_for_timeout(500)
    check(pt2.evaluate("location.hash") == "#/lobby", "Layout TV: Admin nao abre na TV (volta ao Lobby)")
    pt2.goto(URL + "/#/ajustes"); pt2.wait_for_selector("[data-dev=tvui]")
    pt2.click("[data-dev=tvui] [data-v=off]"); pt2.wait_for_timeout(400)
    check(not pt2.evaluate("document.documentElement.classList.contains('tv')") and pt2.locator("#tabs [data-go=admin]").count() == 1
          and pt2.evaluate("JSON.parse(localStorage.getItem('pc.dev')).tvui") == "off", "Ajustes: Layout da TV Desligado volta o visual do PC (com Admin), salvo neste aparelho")
    pt2.click("[data-dev=tvui] [data-v=auto]"); pt2.wait_for_timeout(400)
    check(pt2.evaluate("document.documentElement.classList.contains('tv')") and pt2.evaluate("document.activeElement.matches('[data-dev=tvui] [data-v=auto]')"),
          "Ajustes: Layout da TV Automatico liga de novo na TV e o foco fica na opcao")
    # busca: na ponta do texto a seta sai do campo (antes o remoto ficava preso na busca)
    pt2.goto(URL + "/#/biblioteca"); pt2.wait_for_selector("#gal .grid .card"); pt2.wait_for_timeout(300)
    pt2.focus("#q"); pt2.keyboard.type("ce"); t2("ArrowLeft")
    check(f2() == "q", "Layout TV: no meio do texto a seta anda o cursor")
    t2("ArrowRight"); t2("ArrowRight")
    check(f2() != "q" and pt2.evaluate("document.activeElement.matches('[data-fopen]')"), "Layout TV: no fim do texto, a seta para a direita vai para Filtros (%s)" % f2())
    pt2.fill("#q", "")
    ctv.close()
    # PC ligado na TV: o layout da TV ligado em Ajustes, as setas do teclado navegam como na TV
    cpt = br.new_context(viewport={"width": 1280, "height": 720}); pp3 = cpt.new_page(); pp3.on("pageerror", lambda e: errors.append(str(e))); login(pp3, "igor", "segredo1")
    pp3.goto(URL + "/#/ajustes"); pp3.wait_for_selector("[data-dev=tvui]")
    check(not pp3.evaluate("document.documentElement.classList.contains('tv')"), "PC: o layout da TV comeca desligado (Automatico fora da TV)")
    pp3.click("[data-dev=tvui] [data-v=on]"); pp3.wait_for_timeout(400)
    pp3.goto(URL + "/#/biblioteca"); pp3.wait_for_selector("#gal .grid .card"); pp3.wait_for_timeout(400)
    pp3.keyboard.press("ArrowDown"); pp3.wait_for_timeout(200); pp3.keyboard.press("ArrowDown"); pp3.wait_for_timeout(200)
    raiz = pp3.evaluate("parseFloat(getComputedStyle(document.documentElement).fontSize)")
    check(pp3.evaluate("document.documentElement.classList.contains('tv') && !!document.activeElement.closest('#gal .card')") and raiz > 20,
          "PC com o layout da TV ligado: as setas navegam como na TV e tudo cresce com a tela (fonte %.1f px)" % raiz)
    cpt.close()
    # fora do app (navegador do PC): as setas continuam rolando a pagina, sem foco de TV
    cp2 = br.new_context(viewport={"width": 1280, "height": 800}); pp = cp2.new_page(); login(pp, "igor", "segredo1")
    pp.goto(URL + "/#/biblioteca"); pp.wait_for_selector(".grid .card"); pp.keyboard.press("ArrowDown"); pp.wait_for_timeout(200)
    check(not pp.evaluate("document.documentElement.classList.contains('padnav')"), "PC no navegador: setas nao viram controle de TV")
    pp.locator(".card", has_text="Dank Tomb").click(); pp.wait_for_selector("#sheet.on"); pp.click("#sheet [data-play]"); pp.wait_for_selector("#player.on"); pp.wait_for_timeout(1500)
    fr2 = [f for f in pp.frames if f != pp.main_frame][0]
    check(fr2.evaluate("[location.search.includes('w=1'), typeof window.__pcWasm]") == [False, "undefined"], "PC no navegador: continua na exportacao normal")
    check(fr2.evaluate("[window.__pcAudioTV || 0, window.__pcAudioFila || 0, !!window.PicoSomFila]") == [0, 0, True], "PC no navegador: o som do jogo nao muda")
    check(fr2.evaluate("(() => { const c = new AudioContext(), n = c.createScriptProcessor(1024, 0, 2), r = n.bufferSize; c.close(); return r; })()") == 1024,
          "PC no navegador: o ScriptProcessor continua do tamanho pedido")
    cp2.close()
    check(not [e for e in errors if "favicon" not in e], "sem erros de JS no console (%s)" % [e for e in errors][:3])
terminar()
