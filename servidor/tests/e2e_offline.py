"""Ponta a ponta (Chromium) - app instalavel e modo offline: jogos guardados, fila de save e tempo, conflito, vibracao.
Sozinha: python tests/e2e_offline.py [pasta_de_capturas]   |   todas, ao mesmo tempo: python tests/e2e.py"""
import base64 as _b64  # noqa: F401

from e2e_base import *  # noqa: F401,F403

ADM = criar_admin()

with navegador() as (pw, br):
    # o jogo de teste do nucleo, jogado uma vez com internet no FAKE-08: o servidor ja tem um save (contador n=1)
    (carts / "teste_nucleo.p8").write_text(e2e_fixture.core_test_cart()); varrer(ADM)
    c0 = br.new_context(viewport={"width": 1280, "height": 800}); p0 = c0.new_page(); login(p0, "igor", "segredo1")
    p0.goto(URL + "/#/biblioteca"); p0.wait_for_selector(".grid .card"); p0.locator(".card", has_text="Teste Do Nucleo").click(); p0.wait_for_selector("#sheet.on")
    p0.click("[data-coreseg] [data-core=fake08]"); p0.wait_for_timeout(400); p0.click("#sheet [data-play]")
    for _ in range(80):
        f0 = [x for x in p0.frames if "/frame/core.html" in x.url]
        if f0 and f0[0].evaluate("!!(window.__pcCore && window.__pcCore.ready)"):
            break
        p0.wait_for_timeout(250)
    p0.wait_for_timeout(1500); menu_open(p0); p0.click("[data-pl=exit]"); p0.wait_for_timeout(1500); c0.close()
    # ---------- modo offline, passo 2: instalar como app (service worker; localhost conta como https) ----------
    co = br.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True); po = co.new_page(); po.on("pageerror", lambda e: errors.append(str(e)))
    login(po, "igor", "segredo1")
    ok_sw = po.evaluate("() => navigator.serviceWorker.ready.then(r => !!r.active)")
    man = po.evaluate("() => fetch(document.querySelector('link[rel=manifest]').href).then(r => r.json())")
    check(ok_sw and man["display"] == "fullscreen", "app instalavel (em tela cheia): manifesto e service worker ativos (%s, %s)" % (ok_sw, man.get("display")))
    po.wait_for_timeout(800); po.evaluate("() => caches.delete('pc-api-v1')"); co.set_offline(True); po.reload(); po.wait_for_timeout(1500)
    txt = po.inner_text("body")
    check("Sem conexão com o PicoCluster" in txt and "Tailscale" in txt, "sem internet o app abre (casca guardada) e explica o que houve (%s)" % txt[:80])
    po.screenshot(path=str(SHOTS / "50-offline-sem-conexao.png"))
    co.set_offline(False); po.wait_for_timeout(2500)
    check(po.locator(".nav").count() == 1, "quando a conexao volta o app abre sozinho")
    # ---------- modo offline, passo 3: jogos "Disponivel offline" neste aparelho ----------
    def abre_jogo(p, nome):
        p.goto(URL + "/#/biblioteca"); p.wait_for_selector(".grid .card")
        p.locator(".card", has_text=nome).first.click(); p.wait_for_selector("#sheet.on"); p.wait_for_timeout(300)
        return p.evaluate("location.hash.split('/').pop()")
    def guarda(p):
        p.click("#sheet [data-offline]")
        p.wait_for_selector("#sheet [data-offline][aria-pressed=true]", timeout=30000)
    def espera_nucleo(p):
        for _ in range(80):
            fr = [x for x in p.frames if "/frame/core.html" in x.url]
            if fr and fr[0].evaluate("!!(window.__pcCore && (window.__pcCore.ready || window.__pcCore.error))"):
                return fr[0]
            p.wait_for_timeout(250)
        return None
    def api_get(p, path):
        return p.evaluate("u => fetch(u, {headers: {'X-PC': '1'}}).then(r => r.json())", path)
    def cdata_de(sv):
        cd = [f for f in (sv.get("files") or []) if f["path"].endswith("pc_teste_nucleo.p8d.txt")]
        return int(_b64.b64decode(cd[0]["b64"])[:4], 16) if cd else -1
    po.evaluate("() => caches.delete('pc-api-v1')")   # como no celular do Igor: nada da conta guardado ainda (1a abertura apos atualizar)
    gid_n = abre_jogo(po, "Teste Do Nucleo")
    po.click("[data-coreseg] [data-core=fake08]"); po.wait_for_timeout(600)
    ob = po.locator("#sheet .actions [data-offline]")
    check(ob.count() == 1 and ob.inner_text().strip() == "Offline" and ob.get_attribute("aria-pressed") == "false", "tela do jogo: botao Offline junto de Jogar/Favoritar/Baixar")
    check("PICO-8 0.2.5g" in po.inner_text("[data-coreseg]"), "emulador nativo com o nome da versao instalada (PICO-8 0.2.5g)")
    guarda(po)
    check("✓ Offline" in po.inner_text("#sheet [data-offline]"), "botao vira '✓ Offline' depois de guardar")
    po.screenshot(path=str(SHOTS / "51-disponivel-offline.png"))
    gid_c = abre_jogo(po, "Celeste Classic")
    check("PICO-8 oficial, versão 0.2.5g" in po.inner_text("#sheet"), "jogo no nativo: nota diz a versao do PICO-8")
    guarda(po)
    ks = po.evaluate("() => caches.keys()")
    check(("pc-jogo-" + gid_n) in ks and ("pc-jogo-" + gid_c) in ks, "os dois jogos guardados no aparelho (%s)" % ks)
    # bloco novo na VM: os emuladores guardados no aparelho trocam juntos na abertura seguinte com internet
    check(po.evaluate("PicoOffline.refreshCores()") is False, "emuladores guardados iguais aos do servidor: nao baixa de novo")
    po.evaluate("""() => caches.open('pc-nucleos').then(c => Promise.all(['/static/corehost.js', '/static/cores/fake08.js'].map(u =>
        c.put(u, new Response('throw new Error("emulador antigo")', {headers: {'Content-Type': 'text/javascript', 'ETag': '"antigo"'}})))))""")
    po.goto(URL + "/#/biblioteca"); po.reload(); po.wait_for_selector(".grid .card"); po.wait_for_timeout(4000)
    velho = po.evaluate("() => caches.open('pc-nucleos').then(c => c.keys().then(ks => Promise.all(ks.map(k => c.match(k).then(r => r.headers.get('ETag') === '\"antigo\"')))))")
    check(len(velho) == 5 and not any(velho), "emuladores antigos guardados no aparelho sao trocados sozinhos (%s)" % velho)
    n_antes = cdata_de(api_get(po, "/api/games/%s/save" % gid_n))
    seg_antes = [g for g in api_get(po, "/api/games")["games"] if g["id"] == gid_n][0]["seconds"]
    co.set_offline(True); po.goto(URL + "/#/lobby"); po.reload(); po.wait_for_selector(".grid .card", timeout=15000); po.wait_for_timeout(400)
    nomes = po.locator(".grid .card .t").all_inner_texts()
    check(sorted(nomes) == ["Celeste Classic", "Teste Do Nucleo"] and "Neste aparelho" in po.inner_text("#factive"),
          "sem internet o app abre direto nos jogos guardados (%s)" % nomes)
    check(po.locator(".grid .card .obadge").count() == 2, "cartoes com a marca de disponivel offline")
    po.screenshot(path=str(SHOTS / "52-offline-biblioteca.png"))
    po.locator(".card", has_text="Teste Do Nucleo").click(); po.wait_for_selector("#sheet.on"); po.click("#sheet [data-play]")
    fo = espera_nucleo(po)
    check(fo and fo.evaluate("window.__pcCore.ready") and not fo.evaluate("window.__pcCore.error"), "FAKE-08 abre SEM internet")
    po.wait_for_timeout(5000); menu_open(po); po.click("[data-pl=exit]"); po.wait_for_timeout(2500)
    pend = po.evaluate("() => JSON.parse(localStorage.getItem('pc.pendentes.igor') || '{}')")
    check(gid_n in (pend.get("saves") or {}) and (pend.get("play") or {}).get(gid_n, 0) >= 4, "save e tempo de jogo ficam na fila do aparelho (%s)" % {k: list(v) for k, v in pend.items()})
    abre_jogo(po, "Celeste Classic"); po.click("#sheet [data-play]"); po.wait_for_timeout(3500)
    fn = [x for x in po.frames if "/frame/game.html" in x.url]
    stxt = po.inner_text("#player .stage")
    check(fn and "Sem internet" not in stxt and "Nao foi possivel" not in stxt and len(fn[0].content()) > 200, "PICO-8 nativo abre SEM internet (%s)" % stxt[:60])
    menu_open(po); po.click("[data-pl=exit]"); po.wait_for_timeout(1200)
    abre_jogo(po, "Teste Do Nucleo"); po.click("[data-coreseg] [data-core=retro8]"); po.wait_for_timeout(500)
    check("vai abrir no Retro8 neste aparelho" in po.inner_text("#toast") and po.locator("[data-coreseg] [data-core=retro8][aria-pressed=true]").count() == 1,
          "sem internet: troca o emulador de um jogo guardado (%s)" % po.inner_text("#toast")[:60])
    po.click("#sheet [data-play]"); fo2 = espera_nucleo(po)
    check(fo2 and "core=retro8" in fo2.url and fo2.evaluate("window.__pcCore.ready && !window.__pcCore.error"), "...e o jogo abre no emulador novo SEM internet")
    po.wait_for_timeout(1500); menu_open(po); po.click("[data-pl=exit]"); po.wait_for_timeout(1500)
    po.goto(URL + "/#/biblioteca"); po.reload(); po.wait_for_selector(".grid .card", timeout=15000)
    check(abre_jogo(po, "Teste Do Nucleo") and po.locator("[data-coreseg] [data-core=retro8][aria-pressed=true]").count() == 1,
          "a troca feita sem internet continua depois de reabrir o app sem internet")
    outro = [g["id"] for g in api_get(po, "/api/games")["games"] if g["id"] not in (gid_n, gid_c)][0]
    po.goto(URL + "/#/jogar/" + outro); po.wait_for_timeout(1500)
    check("não está guardado neste aparelho" in po.inner_text("#player .stage"), "jogo nao guardado, sem internet: explica o que fazer")
    po.click("#pl-back"); po.wait_for_timeout(800)
    co.set_offline(False)
    try:   # a fila sobe sozinha; com a maquina de teste ocupada pode passar de 4 s: espera ate 15 s
        po.wait_for_function("() => { const q = JSON.parse(localStorage.getItem('pc.pendentes.igor') || '{}'); return !Object.keys(q.saves || {}).length && !Object.keys(q.play || {}).length; }", timeout=15000)
    except Exception:
        pass
    po.wait_for_timeout(500)
    pend = po.evaluate("() => JSON.parse(localStorage.getItem('pc.pendentes.igor') || '{}')")
    n_dep = cdata_de(api_get(po, "/api/games/%s/save" % gid_n))
    seg_dep = [g for g in api_get(po, "/api/games")["games"] if g["id"] == gid_n][0]["seconds"]
    core_srv = [g for g in api_get(po, "/api/games")["games"] if g["id"] == gid_n][0].get("core")
    check(core_srv == "retro8" and not pend.get("state"), "conexao de volta: a troca de emulador vai para a conta (%s)" % core_srv)
    check(not pend.get("saves") and not pend.get("play") and n_dep == n_antes + 2 and seg_dep >= seg_antes + 4,
          "conexao de volta: save e tempo de jogo sobem sozinhos (n %s->%s, %s->%s s, fila %s)" % (n_antes, n_dep, seg_antes, seg_dep, pend))
    # app aberto com internet (jogos ja marcados, nada guardado da conta) -> guarda sozinho; sem internet abre de novo
    # e jogos guardados pela versao anterior (so com o emulador da epoca) sao guardados de novo sozinhos para os 3
    po.evaluate("""() => { const k = 'pc.offline.igor', l = JSON.parse(localStorage.getItem(k)); Object.values(l).forEach(i => delete i.todos);
        localStorage.setItem(k, JSON.stringify(l)); return caches.delete('pc-nucleos'); }""")
    po.evaluate("() => caches.delete('pc-api-v1')"); po.goto(URL + "/#/lobby"); po.reload(); po.wait_for_selector(".nav"); po.wait_for_timeout(5000)
    lst = po.evaluate("() => JSON.parse(localStorage.getItem('pc.offline.igor'))"); ks = po.evaluate("() => caches.keys()")
    check(all(i.get("todos") for i in lst.values()) and "pc-nucleos" in ks, "jogo guardado na versao anterior e guardado de novo para os 3 emuladores (%s)" % ks)
    # conflito: outro aparelho salva enquanto este joga sem internet -> pergunta qual manter
    co.set_offline(True); po.goto(URL + "/#/lobby"); po.reload(); po.wait_for_selector(".grid .card", timeout=15000)
    check(po.evaluate("location.hash") == "#/biblioteca", "app aberto uma vez com internet guarda a conta sozinho; sem internet abre nos jogos guardados")
    abre_jogo(po, "Teste Do Nucleo"); po.click("#sheet [data-play]")
    espera_nucleo(po); po.wait_for_timeout(2000); menu_open(po); po.click("[data-pl=exit]"); po.wait_for_timeout(2000)
    c2 = br.new_context(); p2 = c2.new_page(); login(p2, "igor", "segredo1")
    sv = api_get(p2, "/api/games/%s/save" % gid_n)
    for f in sv["files"]:
        if f["path"].endswith("pc_teste_nucleo.p8d.txt"):
            raw = _b64.b64decode(f["b64"]); f["b64"] = _b64.b64encode(b"00320000" + raw[8:]).decode()
    p2.evaluate("([g, sv]) => fetch('/api/games/' + g + '/save', {method: 'PUT', headers: {'X-PC': '1', 'Content-Type': 'application/json'}, body: JSON.stringify({db: sv.db, files: sv.files, force: true})})", [gid_n, sv])
    c2.close()
    co.set_offline(False)
    try:
        po.wait_for_selector(".modal [data-k=local]", timeout=8000); vis = True
    except Exception:
        vis = False
    check(vis and "Save em conflito" in po.inner_text(".modal"), "conflito: pergunta qual save manter")
    po.screenshot(path=str(SHOTS / "53-offline-conflito.png"))
    if vis:
        po.click(".modal [data-k=local]"); po.wait_for_timeout(1500)
    n_fim = cdata_de(api_get(po, "/api/games/%s/save" % gid_n))
    check(n_fim == n_antes + 3, "conflito: 'Manter o deste aparelho' envia o save do aparelho (n=%s)" % n_fim)
    po.goto(URL + "/#/ajustes"); po.wait_for_selector("[data-haptest]")
    po.evaluate("() => { window.__vib = []; navigator.vibrate = p => (window.__vib.push(p), true); }")
    po.click("[data-dev=hapticMs] [data-v='60']"); po.click("[data-haptest]"); po.wait_for_timeout(200)
    vib = po.evaluate("window.__vib"); res = po.inner_text("#hapt-res")
    check(vib and vib[0] == 60 and isinstance(vib[-1], list) and vib[-1][0] == 60 and "mandou vibrar" in res, "Ajustes: forca da vibracao e botao Testar (%s | %s)" % (vib, res[:50]))
    co.close()
    # app instalado: tela cheia sozinha no 1o toque (o navegador de teste finge estar "instalado" pelo display-mode)
    cfs = br.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)
    cfs.add_init_script("""(() => { const mm = window.matchMedia.bind(window);
        window.matchMedia = q => q === '(display-mode: standalone)' ? Object.assign(mm('(min-width: 0px)'), {}) : mm(q); })();""")
    pfs = cfs.new_page(); login(pfs, "igor", "segredo1")
    fse = lambda: pfs.evaluate("document.fullscreenElement ? document.fullscreenElement.tagName : null")
    check(fse() == "HTML", "app instalado: o toque em Entrar ja deixa em tela cheia (%s)" % fse())
    pfs.evaluate("document.exitFullscreen()"); pfs.wait_for_timeout(300)   # como o gesto de voltar do Android
    check(fse() is None, "saiu da tela cheia (gesto de voltar)")
    pfs.mouse.click(200, 300); pfs.wait_for_timeout(400)
    check(fse() == "HTML", "app instalado: o proximo toque volta para a tela cheia (%s)" % fse())
    pfs.goto(URL + "/#/biblioteca"); pfs.wait_for_selector(".grid .card"); pfs.mouse.click(200, 300); pfs.wait_for_timeout(300)
    pfs.locator(".card", has_text="Celeste Classic").click(); pfs.wait_for_selector("#sheet.on"); pfs.click("#sheet [data-play]"); pfs.wait_for_timeout(2500)
    menu_open(pfs); pfs.click("[data-pl=exit]"); pfs.wait_for_timeout(1200)
    check(fse() == "HTML", "app instalado: sair do jogo continua em tela cheia (%s)" % fse())
    pfs.goto(URL + "/#/ajustes"); pfs.wait_for_selector("[data-chk=autoFull]")
    check(pfs.is_checked("[data-chk=autoFull]") and "primeiro toque" in pfs.inner_text("#page"), "Ajustes: 'Tela cheia no app instalado' ligada por padrao")
    pfs.click("label:has([data-chk=autoFull])"); pfs.evaluate("document.exitFullscreen()"); pfs.wait_for_timeout(300)
    pfs.mouse.click(200, 300); pfs.wait_for_timeout(300)
    check(fse() is None and pfs.evaluate("PicoPlayer.dev.autoFull") is False, "desligada: tocar nao entra em tela cheia")
    pfs.click("label:has([data-chk=autoFull])"); pfs.wait_for_timeout(200); cfs.close()
    cnav = br.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True); pn = cnav.new_page(); login(pn, "igor", "segredo1")
    pn.mouse.click(200, 300); pn.wait_for_timeout(300)
    check(pn.evaluate("document.fullscreenElement") is None, "no navegador (nao instalado) nao entra em tela cheia sozinho")
    cnav.close()
    check(not [e for e in errors if "favicon" not in e], "sem erros de JS no console (%s)" % [e for e in errors][:3])
terminar()
