"""Prova do PICO-8 oficial no app, na TV simulada (x86): no lugar do PICO-8 (que e' de ARM e nao vai para ca) roda o oficial/falso8.c, com o mesmo jeito.
Confere o que e' do Android: baixar da VM, abrir um programa de Linux dentro do app, filtro de chamadas, imagem, botoes, parar, fechar, cair.
Antes: falso8 como BIN/0.2.6b/pico8 (+ pico8.dat, ARQ=armhf) e os cartuchos guarda.p8 e cai.p8 no servidor de laboratorio."""
import sys, os, subprocess; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import json, urllib.request
from tv import *
FOTOS = sys.argv[1] if len(sys.argv) > 1 else "/tmp/tvof"; os.makedirs(FOTOS, exist_ok=True); ruins = []
PAL = [(0, 0, 0), (29, 43, 83), (126, 37, 83), (0, 135, 81), (171, 82, 54), (95, 87, 79), (194, 195, 199), (255, 241, 232), (255, 0, 77), (255, 163, 0), (255, 236, 39), (0, 228, 54), (41, 173, 255), (131, 118, 156), (255, 119, 168), (255, 204, 170)]


def check(ok, t):
    print(("OK   " if ok else "FALHA ") + t, flush=True); ok or ruins.append(t)


def espera(f, seg=60):
    for _ in range(int(seg * 4)):
        if f():
            return True
        time.sleep(.25)
    return False


def cor(im, x, y):
    c = im.getpixel((x, y)); return min(range(16), key=lambda i: sum((a - b) ** 2 for a, b in zip(PAL[i], c)))


def filhos():
    return [l.split() for l in adb("shell", "ps", "-A", "-o", "PID,PPID,NAME").splitlines() if "libp8ld" in l or "/pico8" in l]


def cpu(pid):
    f = adb("shell", "run-as", APP, "cat", "/proc/%s/stat" % pid).rsplit(")", 1)[-1].split(); return int(f[11]) + int(f[12]) if len(f) > 12 else -1


o = urllib.request.build_opener(urllib.request.HTTPCookieProcessor()); r = o.open(urllib.request.Request(URL + "/api/login", data=json.dumps({"username": "igor", "password": "segredo1"}).encode(), headers={"X-PC": "1", "Content-Type": "application/json"}))
ck = r.headers["Set-Cookie"].split(";")[0]
PORTA = "tcp:" + URL.rsplit(":", 1)[1]; adb("reverse", PORTA, PORTA)      # a TV simulada fala com o servidor daqui pelo adb
print(recomeca("--es", "url", "http://127.0.0.1:" + PORTA[4:], "--es", "cookie", ck)); adb("shell", "run-as", APP, "rm", "-rf", "files/oficial")
with sync_playwright() as pw:
    br = pw.chromium.launch(); p = entra(br); erros = []; p.on("pageerror", lambda e: erros.append(str(e)))
    ids = p.evaluate("fetch('/api/games').then(r => r.json()).then(j => { var o = {}; j.games.forEach(g => { o[g.title.toLowerCase()] = g.id; }); return o; })"); gid = ids["guarda"]; cai = [v for k, v in ids.items() if k.startswith("cai")][0]
    p.evaluate("([a, b]) => { var j = {}; j[a] = 'nativo'; j[b] = 'nativo'; localStorage.setItem('pc.nat.jogos', JSON.stringify(j)); }", [gid, cai])

    def ficha(g):
        p.goto(URL + "/#/jogo/" + g); p.reload(); p.wait_for_selector("#sheet.on [data-play]"); p.wait_for_timeout(500)

    def conta():
        s = p.evaluate("u => fetch(u).then(r => r.json())", "/api/games/%s/save" % gid); return [int(__import__("base64").b64decode(f["b64"])[:4], 16) for f in s.get("files", []) if f["path"].endswith("pc_guarda_1.p8d.txt")]
    n0 = (conta() or [0])[0]; ficha(gid); check(p.locator("#sheet [data-core=nativo][aria-pressed=true]").inner_text() == "PICO-8 0.2.6b nativo", "ficha: PICO-8 0.2.6b nativo"); p.click("#sheet [data-play]")
    check(espera(lambda: "Baixando" in p.inner_text("#player"), 20), "baixa da VM na 1a vez"); p.screenshot(path=FOTOS + "/1-baixando.png")
    check(espera(lambda: contas()["imagens"] > 5, 120), "abre dentro do Android, com imagem (%s) %s" % (contas(), p.inner_text("#toast")))
    time.sleep(4); im = tela(FOTOS + "/2-jogo.png"); faixa = [cor(im, 280 + 22 + i * 45, 640) for i in range(16)]; check(faixa == list(range(16)), "as 16 cores certas e no lugar (%s)" % faixa); check(cor(im, 290, 150) == n0 % 16, "o save da conta chegou ao programa (%s)" % n0)
    f = filhos(); check(len(f) == 1, "um processo do PICO-8 rodando (%s)" % f)
    for k in ("KEYCODE_DPAD_LEFT", "KEYCODE_DPAD_CENTER", "KEYCODE_Z"):
        tecla(k); time.sleep(2.5)
    n1 = n0 + 3; check(cor(tela(FOTOS + "/3-toques.png"), 290, 150) == n1 % 16, "tres toques do controle remoto chegam ao programa")
    tecla("KEYCODE_BACK"); check(espera(lambda: "'menu'" in eventos(p), 20), "Voltar abre o menu Home"); p.wait_for_selector("#player .homemenu.on"); p.wait_for_timeout(900); p.screenshot(path=FOTOS + "/4-menu.png")
    time.sleep(2); c1, i1 = cpu(f[0][0]), contas()["imagens"]; time.sleep(8); c2, i2 = cpu(f[0][0]), contas()["imagens"]; check(i1 == i2 and 0 <= c2 - c1 < 40, "no menu o programa fica parado (imagens %s=%s, processador %s->%s)" % (i1, i2, c1, c2))
    q = contas()["imagens"]; p.click("#player .hm-go"); check(espera(lambda: contas()["imagens"] > q + 5, 40), "Continuar: anda de novo")
    tecla("KEYCODE_HOME"); check(espera(lambda: "'saiu'" in eventos(p), 20), "Home da TV: para e avisa a pagina"); adb("shell", "am", "start", "-W", "-n", APP + "/.TesteActivity"); time.sleep(3); q = contas()["imagens"]; p.click("#player .hm-go"); check(espera(lambda: contas()["imagens"] > q + 5, 40), "volta ao app e continua")
    time.sleep(2); check(cor(tela(FOTOS + "/5-voltou.png"), 290, 150) == n1 % 16, "com a imagem de antes")
    tecla("KEYCODE_BACK"); espera(lambda: "'menu'" in eventos(p), 20); p.wait_for_timeout(800); p.click("#player [data-pl=exit]"); p.wait_for_selector("#sheet.on"); time.sleep(1)
    check(conta() == [n1], "Sair: o save foi para a conta (%s = %s)" % (conta(), n1)); check(not filhos(), "Sair: nenhum processo sobra %s" % filhos())
    # 2a vez: sem baixar; e o "SHUTDOWN" do menu do PICO-8
    ficha(gid); p.click("#sheet [data-play]"); check(espera(lambda: contas()["imagens"] > 5, 90) and p.evaluate("__log.filter(x => x.indexOf('oficialBaixa') === 0).length") == 0, "2a vez: abre sem baixar"); time.sleep(3)
    tecla("KEYCODE_ENTER"); check(espera(lambda: "'acabou',1000" in eventos(p), 30), "o programa saiu sozinho: o app percebe"); p.wait_for_selector("#sheet.on"); check(not p.evaluate("PicoPlayer.on"), "e volta para a ficha")
    # cai ao abrir
    ficha(cai); p.click("#sheet [data-play]"); check(espera(lambda: "'acabou',262" in eventos(p), 60), "programa que cai ao abrir: o app percebe"); check(espera(lambda: p.evaluate("PicoPlayer.on && !PicoPlayer.nat"), 20), "e o jogo abre pela pagina"); p.screenshot(path=FOTOS + "/6-caiu.png")
    p.reload(); ficha(gid); p.click("#sheet [data-play]"); espera(lambda: contas()["imagens"] > 5, 90); f = filhos(); adb("shell", "am", "force-stop", APP); time.sleep(4); check(f and not filhos(), "app fechado a forca: o programa morre junto (%s -> %s)" % (f, filhos()))
    check(not erros, "sem erro na pagina %s" % erros[:3])
lg = adb("logcat", "-d", "-s", "AndroidRuntime:E", "DEBUG:F", "libc:F"); check("picocluster" not in lg, "nenhuma queda do app no registro da TV"); "picocluster" in lg and print(lg[-1500:])
print("FALHAS: %d" % len(ruins)); [print(" -", r) for r in ruins]; sys.exit(bool(ruins))
