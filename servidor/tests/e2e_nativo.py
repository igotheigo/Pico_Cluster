"""Ponta a ponta (Chromium) - jogo no emulador nativo do app da TV (static/nativo.js), com um app de mentira que roda o FAKE-08 de
verdade (tests/app_falso.js): abre no nativo por padrao, menu Home, save do jogo, save states, filtros, escolha por TV, queda do app.
Sozinha: python tests/e2e_nativo.py [pasta_de_capturas]   |   todas, ao mesmo tempo: python tests/e2e.py"""
import base64 as _b64

from e2e_base import *  # noqa: F401,F403

ADM = criar_admin()
(carts / "quadrado.p8").write_text(e2e_fixture.core_test_cart())
varrer(ADM)
APP = (ROOT / "tests/app_falso.js").read_text()
GID = [g["id"] for g in ADM.call("GET", "/api/games")["games"] if g.get("title", "").lower().startswith("teste do nucleo")][0]
VERM = "(() => { const d = document.getElementById('canvas').getContext('2d').getImageData(0, 0, 128, 128).data; for (let i = 0; i < d.length; i += 4) if (d[i] > 200 && d[i+1] < 60 && d[i+2] < 120) return (i / 4) % 128; return -1; })()"


def quadro(p):
    return [f for f in p.frames if "/frame/core.html" in f.url][0]


def espera(p, js, seg=10):
    for _ in range(int(seg * 10)):
        if p.evaluate(js):
            return True
        p.wait_for_timeout(100)
    return False


def pagina(br, antes=""):
    cx = br.new_context(viewport={"width": 960, "height": 540}, service_workers="block"); cx.add_init_script(APP + "\n" + antes); p = cx.new_page()
    p.on("pageerror", lambda e: errors.append(str(e))); login(p, "igor", "segredo1"); return cx, p


def ficha(p):
    p.goto(URL + "/#/jogo/" + GID); p.reload(); p.wait_for_selector("#sheet.on [data-play]"); espera(p, "__nat.prontos.length >= 4"); p.wait_for_timeout(200)


def joga(p):
    p.click("#sheet [data-play]")


def jogando(p, seg=12):
    return espera(p, "PicoPlayer.on && !__nat.visivel", seg)


with navegador() as (pw, br):
    cx, p = pagina(br); ficha(p)
    b = p.locator("#sheet [data-coreseg] button")
    check(b.first.inner_text() == "FAKE-08 nativo" and b.first.get_attribute("aria-pressed") == "true", "TV com o app 2.0: FAKE-08 nativo e o 1o e ja vem escolhido (%s)" % b.all_inner_texts())
    p.screenshot(path=str(SHOTS / "nat-ficha.png"))
    joga(p)
    check(jogando(p) and p.evaluate("PicoPlayer.nat && PicoPlayer.core") == "fake08", "Jogar abre no emulador nativo e a pagina some")
    T = p.evaluate("__nat.teclas")
    check(T["menu"] == "select_start" and {"k": "n108"} in T["padrao"]["start"] and p.evaluate("__nat.filtro.length") == 0, "o app recebe os mapas de botoes e o filtro da pagina")
    p.evaluate("__nat.bits = 2"); p.wait_for_timeout(900); p.evaluate("__nat.bits = 0")
    p.evaluate("__pcNat('menu'); __nat.visivel = true"); p.evaluate("PicoNativo.anda(false)")
    p.wait_for_selector("#player .homemenu.on"); p.wait_for_timeout(600)
    x1 = quadro(p).evaluate(VERM)
    check(x1 > 70 and p.inner_text("#hm-sub") == "FAKE-08 nativo", "menu Home: a pagina volta com a foto do jogo parado (quadrado em x=%s)" % x1)
    check(p.evaluate("document.activeElement.classList.contains('hm-go')"), "o foco comeca em Continuar")
    p.screenshot(path=str(SHOTS / "nat-menu.png"))
    p.click("#player [data-pl=squick]"); p.wait_for_selector("#toast.on"); p.wait_for_timeout(300)
    st = ADM.call("GET", "/api/games/%s/states?core=fake08" % GID)["slots"]
    check(st.get("1") and st["1"]["thumb"].startswith("data:image/png"), "save state vai para a conta, com miniatura")
    menu_page(p, "filter"); p.click("#m-filter [data-v=crt]"); p.wait_for_timeout(400)
    f = p.evaluate("__nat.filtro"); check(len(f) == 1 and "warp" in f[0][0] and f[0][2] == "t -1", "trocar o filtro no menu manda o mesmo shader para o app")
    for m in ["smooth", "lcd", "gb", "bloom", "xbr", "ntsc", "lines"]:
        p.click("#m-filter [data-v=%s]" % m); p.wait_for_timeout(60)
        f = p.evaluate("__nat.filtro"); ok = f and all(len(x) >= 3 and "void main" in x[0] and len(x[1].split()) == 5 for x in f) and f[-1][1].startswith("0 0")
        if not ok:
            check(False, "filtro %s chega certo ao app: %s" % (m, [x[1:] for x in f]))
    check(True, "os 8 filtros chegam ao app")
    p.click("#m-filter [data-v=none]"); menu_close(p)
    check(jogando(p) and not p.locator("#player .homemenu.on").count(), "Continuar volta ao jogo")
    p.evaluate("__nat.bits = 1"); p.wait_for_timeout(1500); p.evaluate("__nat.bits = 0; PicoNativo.anda(false); __pcNat('menu')"); p.wait_for_timeout(700); x2 = quadro(p).evaluate(VERM)
    p.click("#player .hm-slot[data-slot='1']"); p.click("#player [data-pl=sload]"); jogando(p)
    p.evaluate("PicoNativo.anda(false); __pcNat('menu')"); p.wait_for_timeout(600); x3 = quadro(p).evaluate(VERM)
    check(x2 < x1 - 5 and abs(x3 - x1) <= 1, "carregar o save state volta ao ponto (salvo %s, andou para %s, voltou para %s)" % (x1, x2, x3))
    # sair: guarda o estado automatico e o save do jogo, sem o jogo reaparecer
    p.evaluate("__nat.log = []"); p.click("#player [data-pl=exit]"); p.wait_for_selector("#sheet.on", timeout=15000)
    log = p.evaluate("__nat.log"); check("anda true" not in log and log[-1] == "fecha", "Sair: o jogo nao reaparece e o app fecha o emulador (%s)" % log)
    sv = ADM.call("GET", "/api/games/%s/save" % GID); arq = [f for f in sv["files"] if f["path"].endswith(".p8d.txt")]
    check(sv["exists"] and arq and _b64.b64decode(arq[0]["b64"]).startswith(b"0001"), "o save do jogo (cartdata) foi para a conta (%s)" % [f["path"] for f in sv["files"]])
    # abrir de novo: pergunta ANTES de comecar; save do jogo continua
    espera(p, "__nat.prontos.length >= 1"); joga(p); p.wait_for_selector("#player .resume")
    p.wait_for_timeout(600); check(p.evaluate("__nat.visivel && __nat.log.indexOf('anda true') < 0 && document.activeElement.dataset.rs === 'yes'"), "Continuar de onde parou?: o jogo espera, com o foco em Continuar")
    p.screenshot(path=str(SHOTS / "nat-continuar.png"))
    p.keyboard.press("ArrowRight"); p.wait_for_timeout(200); d = p.evaluate("document.activeElement.dataset.rs"); p.keyboard.press("ArrowLeft"); p.wait_for_timeout(200)
    check(d == "no" and p.evaluate("document.activeElement.dataset.rs") == "yes", "a pergunta se responde com o controle remoto")
    p.keyboard.press("Enter")
    check(jogando(p) and "volta" in p.evaluate("__nat.log") and len(p.evaluate("__nat.arquivos")) >= 1, "Continuar carrega o estado e so entao mostra o jogo; o save do jogo vai junto")
    # foi para a tela inicial da TV: guarda sozinho
    ADM.call("DELETE", "/api/games/%s/states/auto?core=fake08" % GID)
    p.evaluate("PicoNativo.anda(false); __pcNat('saiu')"); p.wait_for_timeout(1500)
    check("auto" in ADM.call("GET", "/api/games/%s/states?core=fake08" % GID)["slots"] and p.locator("#player .homemenu.on").count() == 1, "Home da TV: guarda o estado sozinho e deixa o menu aberto para a volta")
    p.click("#player [data-pl=restart]"); check(jogando(p) and p.locator("#player .resume").count() == 0, "Reiniciar recomeca direto, sem perguntar")
    p.wait_for_timeout(5600); inf = p.evaluate("JSON.parse(localStorage.getItem('pc.tvsom.info'))"); check(inf["modo"] == "nativo" and inf["vel"] > 60, "anota velocidade e som do ultimo jogo (%s)" % inf)
    p.evaluate("__nat.ruim = true; PicoPlayer.dev.filter = 'crt'"); p.wait_for_timeout(5300)
    check(p.evaluate("PicoPlayer.dev.filter") == "none" and p.evaluate("__nat.avisos").__len__() >= 1, "filtro que a TV nao aceita: desliga e avisa por cima do jogo")
    p.evaluate("PicoNativo.anda(false); __pcNat('menu')"); p.wait_for_timeout(400); p.click("#player [data-pl=exit]"); p.wait_for_selector("#sheet.on", timeout=15000)
    # Ajustes
    p.goto(URL + "/#/ajustes"); p.wait_for_selector("[data-natseg]"); tx = p.inner_text("#tvsom-info")
    check("emulador nativo" in tx and "velocidade" in tx, "Ajustes mostra os numeros do ultimo jogo nativo (%s)" % tx[-130:])
    p.locator("[data-natseg=on]").scroll_into_view_if_needed(); p.wait_for_timeout(300); p.screenshot(path=str(SHOTS / "nat-ajustes.png"))
    # escolher outro emulador vale so nesta TV
    ficha(p); p.click("#sheet [data-core=retro8]"); p.wait_for_timeout(500)
    conta = [g for g in ADM.call("GET", "/api/games")["games"] if g["id"] == GID][0]["core"]
    check(p.evaluate("PicoPlayer.nativo.core('%s')" % GID) == "retro8" and conta in ("", "nativo", None), "outro emulador na ficha: vale so nesta TV (conta: %r)" % conta)
    joga(p); check(espera(p, "PicoPlayer.on && !PicoPlayer.nat && document.querySelector('#player iframe').contentWindow.__pcCore && document.querySelector('#player iframe').contentWindow.__pcCore.ready"), "e o jogo abre pela pagina, nesse emulador")
    cx.close()
    # ---------- quando o app nao consegue, e quando ele caiu da ultima vez ----------
    cx, p = pagina(br, "if (window.__nat) __nat.erro = 'teste de falha';"); ficha(p); joga(p)
    check(espera(p, "PicoPlayer.on && !PicoPlayer.nat && document.querySelector('#player iframe').contentWindow.__pcCore && document.querySelector('#player iframe').contentWindow.__pcCore.ready"), "app nao abriu o cartucho: o jogo abre pela pagina, no FAKE-08")
    cx.close()
    cx, p = pagina(br, "if (window.__nat && !sessionStorage.caiu && /jogo/.test(location.hash)) { sessionStorage.caiu = 1; __nat.caiu = '%s'; }" % GID); ficha(p)
    check(espera(p, "PicoPlayer.nativo.core('%s') === 'nativo'" % GID, 5) and "fechou sozinho" in p.inner_text("#toast"), "app que caiu num jogo: esse jogo passa a abrir pela pagina, com aviso")
    cx.close()
    # ---------- PICO-8 oficial (versao de ARM que esta na VM) rodando no app ----------
    d = pbin / "0.2.6b"; d.mkdir(); (d / "pico8").write_bytes(b"ARM" * 5000); (d / "pico8.dat").write_bytes(b"dat" * 90000); (d / "ARQ").write_text("armhf\n")
    cx, p = pagina(br, "if (window.__nat) __nat.temOficial = true;"); ficha(p)
    b = p.locator("#sheet [data-coreseg] button"); tx = b.all_inner_texts()
    check(tx[:2] == ["FAKE-08 nativo", "PICO-8 0.2.6b nativo"] and "PICO-8 0.2.5g" in tx and b.first.get_attribute("aria-pressed") == "true", "ficha: a versao de ARM aparece como nativa; o padrao continua o FAKE-08 (%s)" % tx)
    p.click("#sheet [data-core=nativo]"); p.wait_for_timeout(300)
    check("oficial, direto na TV" in p.inner_text("#sheet") and p.evaluate("PicoPlayer.nativo.core('%s')" % GID) == "nativo", "escolher o PICO-8 nativo: explica que esta em teste e que a TV baixa da VM")
    vaza = p.evaluate("Array.from(document.querySelectorAll('#sheet [data-coreseg] button')).filter(b => b.scrollWidth > b.clientWidth + 1).map(b => b.innerText)"); check(not vaza, "nomes dos emuladores cabem nos botoes %s" % vaza)
    p.screenshot(path=str(SHOTS / "of-ficha.png")); joga(p)
    check(espera(p, "/Baixando o PICO-8 0.2.6b para esta TV .*%/.test(document.querySelector('#player').innerText)", 8), "1a vez: mostra que esta baixando, com a porcentagem"); p.screenshot(path=str(SHOTS / "of-baixando.png"))
    cab = p.evaluate("[document.querySelector('#toast').offsetHeight, document.querySelector('#toast').getBoundingClientRect().top]")
    check(cab[0] < 80 and cab[1] < 60, "o aviso no jogo fica pequeno, em cima (altura %s, topo %s)" % tuple(cab))
    check(jogando(p) and p.evaluate("PicoPlayer.nat && PicoPlayer.core") == "pico8" and p.evaluate("__nat.oficial") == "0.2.6b", "depois de baixar, o jogo abre no oficial")
    ped = p.evaluate("__nat.pedido"); import hashlib as _h
    check([a["nome"] for a in ped["arquivos"]] == ["pico8", "pico8.dat"] and ped["arquivos"][0]["sha256"] == _h.sha256(b"ARM" * 5000).hexdigest(), "o app recebe a lista com tamanho e sha256")
    check(p.locator("#player .resume").count() == 0, "sem savestate: nao pergunta se quer continuar")
    p.wait_for_timeout(5300); inf = p.evaluate("JSON.parse(localStorage.getItem('pc.tvsom.info'))"); check(inf["modo"] == "oficial" and inf["ver"] == "0.2.6b" and inf["fps"] > 10, "anota imagens por segundo e processador (%s)" % inf)
    p.evaluate("PicoNativo.anda(false); __pcNat('menu')"); p.wait_for_selector("#player .homemenu.on"); p.wait_for_timeout(500)
    check(p.inner_text("#hm-sub") == "PICO-8 0.2.6b nativo" and not p.locator("#hm-states").is_visible(), "menu Home: diz qual e, sem a parte de save states"); p.screenshot(path=str(SHOTS / "of-menu.png"))
    p.evaluate("__nat.log = []"); p.click("#player [data-pl=exit]"); p.wait_for_selector("#sheet.on", timeout=15000); log = p.evaluate("__nat.log")
    check(log.index("encerra") < log.index("fecha") and "volta" not in log and ADM.call("GET", "/api/games/%s/save" % GID)["exists"], "Sair: fecha o PICO-8 antes de mandar o save para a conta (%s)" % log)
    espera(p, "__nat.prontos.length >= 1"); p.evaluate("__nat.log = []"); joga(p); check(jogando(p) and not [x for x in p.evaluate("__nat.log") if x.startswith("baixa")], "2a vez: nao baixa de novo")
    p.evaluate("PicoNativo.anda(false); __pcNat('acabou', 1000, true, '')"); p.wait_for_selector("#sheet.on", timeout=15000); check(not p.evaluate("PicoPlayer.on"), "SHUTDOWN no menu do PICO-8: volta para a ficha")
    espera(p, "__nat.prontos.length >= 1"); joga(p); jogando(p); p.evaluate("PicoNativo.anda(false); __pcNat('acabou', 267, true, 'x')"); p.wait_for_selector("#sheet.on", timeout=15000); p.wait_for_timeout(300)
    check("fechou sozinho (código 267)" in p.inner_text("#toast"), "caiu no meio do jogo: volta para a ficha e avisa")
    espera(p, "__nat.prontos.length >= 1"); joga(p); jogando(p); p.evaluate("PicoNativo.anda(false); __pcNat('acabou', 287, false, 'Bad system call')")
    check(espera(p, "PicoPlayer.on && !PicoPlayer.nat && PicoPlayer.core === ''", 10) and any("não abriu (código 287: Bad system call)" in a for a in p.evaluate("__nat.avisos")), "nao abriu nesta TV: o jogo abre pela pagina, e o motivo aparece")
    cx.close()
    cx, p = pagina(br, "if (window.__nat) { __nat.temOficial = true; __nat.erroBaixa = 'só a conta de administrador pode baixar o PICO-8 para esta TV'; }"); ficha(p); p.click("#sheet [data-core=nativo]"); joga(p)
    check(espera(p, "PicoPlayer.on && !PicoPlayer.nat", 10) and any("administrador" in a for a in p.evaluate("__nat.avisos")), "nao deu para baixar: avisa o motivo e abre pela pagina"); cx.close()
    cx, p = pagina(br, "if (window.__nat && !sessionStorage.caiu && /jogo/.test(location.hash)) { sessionStorage.caiu = 1; __nat.caiu = '%s'; } if (window.__nat) { __nat.temOficial = true; localStorage.setItem('pc.nat.jogos', JSON.stringify({'%s': 'nativo'})); }" % (GID, GID)); p.goto(URL + "/#/jogo/" + GID); p.reload(); p.wait_for_selector("#sheet.on [data-play]")
    check(espera(p, "/voltou para o FAKE-08/.test(document.querySelector('#toast').innerText)", 5), "o app caiu com o oficial aberto: o jogo volta para o FAKE-08, com aviso"); cx.close()
    shutil.rmtree(d)
    # ---------- celular com o app 2.0 (sem o emulador) e app 1.3: tudo como antes ----------
    cx, p = pagina(br, "if (window.__nat) __nat.sem = true;"); ficha(p)
    check(p.locator("#sheet [data-coreseg] button").first.inner_text().startswith("PICO-8") and not p.evaluate("PicoPlayer.nativo.ligado()"), "aparelho sem o emulador nativo: ficha e jogos como antes")
    cx.close()

terminar()
