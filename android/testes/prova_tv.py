"""Prova do app na TV simulada (Android 12 de TV, x86): python3 prova_tv.py [pasta das fotos]. Precisa do servidor de laboratorio (LAB) com
o cartucho guarda.p8 (GUARDA em tv.py) e um jogo de verdade (celeste). A TV simulada e' lenta: aqui se confere o que acontece, nao a velocidade."""
import sys, os, re; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tv import *
FOTOS = sys.argv[1] if len(sys.argv) > 1 else "/tmp/tvfotos"; os.makedirs(FOTOS, exist_ok=True); ruins = []
PAL = [(0, 0, 0), (29, 43, 83), (126, 37, 83), (0, 135, 81), (171, 82, 54), (95, 87, 79), (194, 195, 199), (255, 241, 232), (255, 0, 77), (255, 163, 0), (255, 236, 39), (0, 228, 54), (41, 173, 255), (131, 118, 156), (255, 119, 168), (255, 204, 170)]


def check(ok, t):
    print(("OK   " if ok else "FALHA ") + t, flush=True); ok or ruins.append(t)


def espera(f, seg=40):
    for _ in range(int(seg * 4)):
        if f():
            return True
        time.sleep(.25)
    return False


def cor(im, x, y):
    c = im.getpixel((x, y)); return min(range(16), key=lambda i: sum((a - b) ** 2 for a, b in zip(PAL[i], c)))


def n_da_tela(nome="x"):      # guarda.p8: o fundo tem a cor n % 16; canto do quadrado do jogo (720 px no meio de 1280)
    return cor(tela(FOTOS + "/" + nome + ".png"), 290, 300)


def jogando(p):
    return espera(lambda: contas()["quadros"] > 4 and p.evaluate("PicoPlayer.on && !!PicoPlayer.nat"), 90)


def menu(p):
    tecla("KEYCODE_BACK"); ok = espera(lambda: "'menu'" in eventos(p), 15); p.wait_for_selector("#player .homemenu.on"); p.wait_for_timeout(900); return ok


def fundo_da_foto(p):         # o mesmo ponto, na foto que o menu mostra
    f = [x for x in p.frames if "/frame/core.html" in x.url][0]
    c = f.evaluate("Array.from(document.getElementById('canvas').getContext('2d').getImageData(2, 60, 1, 1).data)"); return min(range(16), key=lambda i: sum((a - b) ** 2 for a, b in zip(PAL[i], c)))


def api(p, m, u):
    return p.evaluate("([m, u]) => fetch(u, {method: m, headers: {'X-PC': '1'}}).then(r => r.json())", [m, u])


print(recomeca())
with sync_playwright() as pw:
    br = pw.chromium.launch(); p = entra(br); erros = []; p.on("pageerror", lambda e: erros.append(str(e)))
    # --- abre, teclas, menu
    gid = p.evaluate("fetch('/api/games').then(r => r.json()).then(j => j.games.find(g => /guarda/i.test(g.title)).id)")
    [p.evaluate("u => fetch(u, {method: 'DELETE', headers: {'X-PC': '1'}}).then(r => r.status)", "/api/games/%s/%s" % (gid, x)) for x in ["states/auto?core=fake08", "states/1?core=fake08", "states/2?core=fake08"]]
    antes = [int(__import__("base64").b64decode(f["b64"])[:4], 16) for f in api(p, "GET", "/api/games/%s/save" % gid).get("files", []) if f["path"].endswith("pc_guarda_1.p8d.txt")]
    abre(p, "guarda"); check(jogando(p), "abre no nativo (%s)" % contas()); time.sleep(3); n0 = n_da_tela("1-jogo")
    check(n0 == (antes or [0])[0] % 16, "o save que estava na conta chega ao jogo (%s = %s)" % (n0, antes))
    im = tela(FOTOS + "/1-jogo.png"); faixa = [cor(im, 280 + 22 + i * 45, 640) for i in range(16)]
    check(faixa == list(range(16)), "as 16 cores certas e no lugar (%s)" % faixa); check(im.getpixel((100, 300)) == (0, 0, 0), "lados pretos, a pagina sumiu")
    for k, nome in [("KEYCODE_DPAD_LEFT", "esquerda"), ("KEYCODE_DPAD_CENTER", "OK"), ("KEYCODE_Z", "Z")]:
        tecla(k); time.sleep(2.5)
    n1 = n_da_tela("2-tres-toques"); check(n1 == (n0 + 3) % 16, "tres toques rapidos do controle remoto chegam, nenhum se perde (%s -> %s)" % (n0, n1))
    check(menu(p), "Voltar abre o menu Home"); check(cor(tela(FOTOS + "/3-menu.png"), 290, 300) != n1 and tela(FOTOS + "/3-menu.png").getpixel((100, 300)) == (136, 68, 0), "a pagina volta para a frente (laranja = pagina de teste)")
    check(fundo_da_foto(p) == n1, "a foto do menu e' o jogo parado"); p.screenshot(path=FOTOS + "/3-pagina.png")
    q = contas()["quadros"]; time.sleep(3); check(contas()["quadros"] == q, "no menu o jogo fica parado")
    # --- savestate: TV -> conta
    p.click("#player [data-pl=squick]"); p.wait_for_selector("#toast.on"); p.wait_for_timeout(500); st = api(p, "GET", "/api/games/%s/states?core=fake08" % gid)["slots"]
    check("1" in st and st["1"]["thumb"].startswith("data:image/png"), "savestate da TV foi para a conta (%s)" % list(st))
    # --- filtros na TV
    p.click("#player [data-pl=pg-filter]"); p.wait_for_selector("#m-filter"); p.wait_for_timeout(400)
    fotos = {}
    for m in p.evaluate("Array.from(document.querySelectorAll('#m-filter [data-v]')).map(b => b.dataset.v)") if not os.environ.get("SEM_FILTROS") else ["none", "crt"]:
        p.click("#m-filter [data-v=%s]" % m); p.wait_for_timeout(300); ponte("anda", True); time.sleep(4); im = tela(FOTOS + "/f-%s.png" % m); c = contas(); ponte("anda", False); eventos()
        fotos[m] = im.crop((280, 0, 1000, 720)).resize((64, 64)); check(not c["filtroRuim"] and len(set(fotos[m].getdata())) > 8, "filtro %s desenha na TV" % m)
    d = lambda a, b: sum(abs(x - y) for q, w in zip(fotos[a].getdata(), fotos[b].getdata()) for x, y in zip(q, w)) / (64 * 64 * 3)
    dif = {m: round(d("none", m), 1) for m in fotos}; check(all(v > .5 for m, v in dif.items() if m != "none"), "cada filtro muda a imagem (%s)" % dif)
    p.click("#m-filter [data-v=none]"); p.wait_for_timeout(300)
    # --- sair: save na conta
    p.click("#player .hm-back"); p.wait_for_timeout(500); p.click("#player [data-pl=exit]"); p.wait_for_selector("#sheet.on")
    sv = api(p, "GET", "/api/games/%s/save" % gid); check(sv["exists"] and any(f["path"].endswith("pc_guarda_1.p8d.txt") for f in sv["files"]), "o save do jogo foi para a conta"); check(contas()["quadros"] == 0, "Sair fecha o emulador")
    # --- TV -> navegador: outro aparelho abre o mesmo save e o mesmo savestate
    cx = br.new_context(viewport={"width": 1000, "height": 640}, service_workers="block"); w = cx.new_page(); w.goto(URL); w.fill("#u", "igor"); w.fill("#p", "segredo1"); w.click("button[type=submit]"); w.wait_for_selector(".nav")
    w.goto(URL + "/#/jogo/" + gid); w.reload(); w.wait_for_selector("#sheet.on [data-core=fake08]"); w.click("#sheet [data-core=fake08]"); w.wait_for_timeout(500); w.click("#sheet [data-play]")
    wf = "document.querySelector('#player iframe').contentWindow"; ok = espera(lambda: w.evaluate("!!(PicoPlayer.on && %s && %s.__pcCore && %s.__pcCore.ready)" % (wf, wf, wf)), 60); check(ok, "computador: o mesmo jogo abre na pagina")
    if w.locator("#player .resume [data-rs=no]").count():
        w.click("#player .resume [data-rs=no]")
    w.wait_for_timeout(1500); check(fundo_da_foto(w) == n1, "computador: o save feito na TV vale (n=%s)" % fundo_da_foto(w))
    w.locator("#player iframe").focus(); w.wait_for_timeout(200); w.keyboard.press("ArrowLeft", delay=120); w.wait_for_timeout(400); w.keyboard.press("ArrowLeft", delay=120); w.wait_for_timeout(600); nw = fundo_da_foto(w); check(nw == (n1 + 2) % 16, "computador: joga mais, no teclado (n=%s)" % nw)
    r = w.evaluate("PicoPlayer.loadState ? PicoPlayer.loadState('1') : null"); w.wait_for_timeout(1500); check(fundo_da_foto(w) == n1, "computador: savestate feito na TV abre (%s)" % fundo_da_foto(w))
    w.keyboard.press("ArrowLeft", delay=120); w.wait_for_timeout(300); [(w.keyboard.press("ArrowRight", delay=120), w.wait_for_timeout(300)) for _ in range(3)]; nw = fundo_da_foto(w)
    w.evaluate("PicoPlayer.saveState('2')"); w.wait_for_timeout(2500); check("2" in api(w, "GET", "/api/games/%s/states?core=fake08" % gid)["slots"], "computador: salva no espaco 2 (n=%s)" % nw); cx.close()
    # --- navegador -> TV
    p.reload(); p.wait_for_selector("#sheet.on [data-play]"); p.wait_for_timeout(800); p.click("#sheet [data-play]"); p.wait_for_selector("#player .resume", timeout=60000); time.sleep(1)
    check(contas()["quadros"] == 0, "Continuar de onde parou?: o jogo espera a resposta"); p.screenshot(path=FOTOS + "/4-continuar.png"); p.keyboard.press("Enter"); check(jogando(p), "Continuar"); time.sleep(3); check(n_da_tela("5-continuou") == n1, "TV: voltou ao ponto em que saiu")
    menu(p); p.click("#player .hm-slot[data-slot='2']"); p.wait_for_timeout(300); p.click("#player [data-pl=sload]"); check(espera(lambda: p.evaluate("!document.querySelector('#player .homemenu.on')"), 30), "TV: carrega o savestate do computador"); time.sleep(4); x = n_da_tela("6-do-pc"); check(x == nw, "TV: esta no ponto salvo no computador (%s = %s)" % (x, nw))
    # --- Home da TV e volta
    tecla("KEYCODE_HOME"); check(espera(lambda: "'saiu'" in eventos(p), 20), "botao Home da TV: o app avisa a pagina"); p.wait_for_timeout(1500); q = contas()["quadros"]; time.sleep(2); check(contas()["quadros"] == q, "fora da frente o jogo nao gasta nada")
    check(p.locator("#player .homemenu.on").count() == 1, "o menu fica aberto para a volta"); adb("shell", "am", "start", "-W", "-n", APP + "/.TesteActivity"); time.sleep(3); q = contas()["quadros"]; p.click("#player .hm-go") 
    check(espera(lambda: contas()["quadros"] > q + 5, 40), "voltar ao app e continuar"); time.sleep(3); check(n_da_tela("7-voltou") == nw, "o jogo esta como estava, com imagem")
    # --- trocar de jogo varias vezes
    menu(p); p.click("#player [data-pl=exit]"); p.wait_for_selector("#sheet.on")
    for t in sys.argv[2:] or ["celeste", "loop", "petal quest"]:
        abre(p, t); espera(lambda: contas()["quadros"] > 4 or p.locator("#player .resume [data-rs=no]").count(), 60)
        if p.locator("#player .resume [data-rs=no]").count():
            p.click("#player .resume [data-rs=no]")
        ok = jogando(p)
        time.sleep(8); im = tela(FOTOS + "/j-%s.png" % re.sub(r"\W", "_", t)); check(ok and len(set(im.crop((280, 0, 1000, 720)).resize((48, 48)).getdata())) > 3, "%s abre e desenha (%s)" % (t, contas())); menu(p); p.click("#player [data-pl=exit]"); p.wait_for_selector("#sheet.on")
    # --- cartucho estragado
    r = ponte("abre", json.dumps({"id": "x", "nome": "ruim.p8.png", "cart": "AAAA"})); check(True, "cartucho estragado: %r, app de pe'" % r); ponte("fecha"); check(json.loads(ponte("info"))["ok"], "o app continua respondendo")
    check(not erros, "sem erro na pagina %s" % erros[:3])
lg = adb("logcat", "-d", "-s", "AndroidRuntime:E", "DEBUG:F", "libc:F"); check("picocluster" not in lg, "nenhuma queda no registro da TV"); "picocluster" in lg and print(lg[-1500:])
print("FALHAS: %d" % len(ruins)); [print(" -", r) for r in ruins]; sys.exit(bool(ruins))
