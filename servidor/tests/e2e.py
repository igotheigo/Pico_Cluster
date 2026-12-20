"""Ponta a ponta com Chromium: cadastro, login, biblioteca, jogo, controles, sync de saves entre 'aparelhos'.
Uso: python tests/e2e.py [pasta_de_capturas]"""
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e2e_fixture  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SHOTS = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.mkdtemp())
SHOTS.mkdir(parents=True, exist_ok=True)
base = Path(tempfile.mkdtemp())
carts, pbin = e2e_fixture.build(base)
(pbin / "VERSAO.txt").write_text("0.2.5g\n")   # o instalador grava a versao tirada do nome do zip
PORT = 8791
BBS_PORT = e2e_fixture.fake_bbs(base / "bbs")      # "Lexaloffle" de mentira para a Loja (listas, miniaturas, cartuchos)
env = dict(os.environ, PICO_BBS_SITE="http://127.0.0.1:%d" % BBS_PORT, PICO_BBS_CARTS="http://127.0.0.1:%d/carts" % BBS_PORT, PICO_DATA=str(base / "data"), PICO_CARTS=str(carts), PICO_BIN=str(pbin), PORT=str(PORT), PYTHONPATH=str(ROOT),
           PICO_WATCH="1", PICO_WATCH_INTERVAL="0.5")
srv = subprocess.Popen([sys.executable, str(ROOT / "app.py")], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
URL = "http://127.0.0.1:%d" % PORT
for _ in range(60):
    try:
        urllib.request.urlopen(URL + "/healthz", timeout=1)
        break
    except Exception:
        time.sleep(.25)
fails = []


def check(cond, msg):
    print(("OK   " if cond else "FALHA"), msg)
    if not cond:
        fails.append(msg)


def menu_open(p):
    p.click("#player .hbtn[data-pl=home]"); p.wait_for_selector("#player .homemenu.on"); p.wait_for_timeout(450)


def menu_back(p):
    if p.locator("#player .hm-back").is_visible():
        p.click("#player .hm-back"); p.wait_for_timeout(300)


def menu_close(p):
    menu_back(p); p.click("#player .hm-go"); p.wait_for_timeout(150)


def menu_page(p, pg):
    menu_back(p); p.click("#player [data-pl=pg-%s]" % pg); p.wait_for_timeout(350)


def set_filter(p, v):
    menu_open(p); menu_page(p, "filter"); p.click("#m-filter [data-v=%s]" % v); menu_close(p)


def set_dev(p, pairs):
    menu_open(p); menu_page(p, "ctl")
    for i, v in pairs:
        p.click("#%s [data-v=%s]" % (i, v))
    menu_close(p)


def login(page, u, p):
    page.goto(URL)
    page.fill("#u", u)
    page.fill("#p", p)
    page.click("button[type=submit]")
    page.wait_for_selector(".nav")


try:
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        errors = []
        ctx = br.new_context(viewport={"width": 1280, "height": 800}, device_scale_factor=1)
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.goto(URL)
        page.wait_for_selector("#auth")
        page.screenshot(path=str(SHOTS / "01-primeiro-acesso.png"))
        check("administradora" in page.inner_text("#auth"), "primeiro acesso mostra criacao do administrador")
        page.fill("#u", "igor"); page.fill("#p", "segredo1"); page.fill("#p2", "segredo1")
        page.click("button[type=submit]")
        page.wait_for_selector(".nav")
        check(True, "administrador criado e logado")
        page.wait_for_selector(".hero")
        page.wait_for_timeout(500)
        page.screenshot(path=str(SHOTS / "02-lobby-preto.png"))
        page.click("[data-go=biblioteca]")
        page.wait_for_selector(".grid .card")
        check(page.locator(".grid .card").count() == 11, "biblioteca lista os 11 cartuchos")
        check(page.locator("[data-upload]").count() == 1, "admin ve o botao Adicionar cartuchos")
        st = page.locator(".card", has_text="Star Harvest")
        check(st.count() == 1 and "Nova Team" in st.inner_text(), "titulo e autor lidos de dentro do cartucho (84521.p8 -> Star Harvest / Nova Team)")
        check(page.evaluate("getComputedStyle(document.querySelector('.cover')).imageRendering") in ("pixelated", "crisp-edges"), "capas com image-rendering nitido (checklist)")
        page.wait_for_timeout(400)
        page.screenshot(path=str(SHOTS / "03-biblioteca-M.png"))
        page.locator(".card", has_text="Star Harvest").click(); page.wait_for_selector("#sheet.on"); page.wait_for_timeout(600)
        check("por Nova Team" in page.inner_text("#sheet"), "tela do jogo mostra o autor")
        page.screenshot(path=str(SHOTS / "04b-detalhe-autor.png"))
        page.click("[data-rename]"); page.fill("#ren-t", "Star Harvest DX"); page.fill("#ren-a", "Nova Team & Amigos"); page.wait_for_timeout(200)
        page.screenshot(path=str(SHOTS / "04c-renomear.png"))
        page.click("#ren button[type=submit]"); page.wait_for_timeout(500)
        check("Star Harvest DX" in page.inner_text("#sheet") and "definido pelo admin" in page.inner_text("#sheet").lower(), "admin renomeia na tela do jogo")
        check(page.locator(".grid .card", has_text="Star Harvest DX").count() == 1, "cartao da biblioteca atualiza na hora")
        page.click("[data-rename]"); page.click("[data-renauto]"); page.wait_for_timeout(500)
        check("Star Harvest DX" not in page.inner_text("#sheet") and "por Nova Team" in page.inner_text("#sheet"), "usar nome automatico volta ao do cartucho")
        page.keyboard.press("Escape"); page.wait_for_timeout(500)
        for sz in "PG":
            page.click("[data-size=%s]" % sz); page.wait_for_timeout(250)
            page.screenshot(path=str(SHOTS / ("03-biblioteca-%s.png" % sz)))
        page.click("[data-size=M]")
        # musica dos cartuchos: sintetizador (frequencia certa) e mini-player
        hz = page.evaluate("""() => { const n = []; for (let i = 0; i < 32; i++) n.push([33, 3, 7, 0, 0]);
            const sfx = []; for (let i = 0; i < 64; i++) sfx.push({speed: 32, ls: 0, le: 0, notes: i === 0 ? n : n.map(x => [0, 0, 0, 0, 0])});
            const music = []; for (let i = 0; i < 64; i++) music.push({flags: i === 0 ? 4 : 0, ch: i === 0 ? [0, -1, -1, -1] : [-1, -1, -1, -1]});
            const r = PicoMusic.render({sfx, music}, 0); let z = 0; const d = r.data;
            for (let i = 4001; i < 26051; i++) if ((d[i - 1] < 0) !== (d[i] < 0)) z++;
            return {hz: z / 2 / (22050 / 22050), len: d.length, loop: r.loopStart}; }""")
        check(abs(hz["hz"] - 440) < 15 and hz["len"] == 32 * 32 * 183 and hz["loop"] == -1, "sintetizador: nota 33 = 440 Hz, duracao certa, sem loop (%s)" % hz)
        page.mouse.click(5, 300); page.wait_for_timeout(1500)
        ms = page.evaluate("PicoMusic.state()")
        check(ms["started"] and ms["game"] and ms["game"]["title"] == "Cancao Teste" and ms["loop"] and ms["dur"] > 1 and page.locator("#mplayer").is_visible(),
              "mini-player toca a musica do cartucho apos o 1o toque, em loop (%s)" % ms)
        check("Cancao Teste" in page.inner_text("#mplayer"), "mini-player mostra o nome do jogo")
        page.screenshot(path=str(SHOTS / "24-mini-player.png"))
        page.click("[data-mp=mute]"); page.wait_for_timeout(700)
        ms2 = page.evaluate("PicoMusic.state()")
        check(ms2["muted"] and ms2["gain"] < 0.02 and page.evaluate("localStorage.getItem('pc.musicMuted')") == "1", "botao silenciar abaixa a musica e lembra no aparelho (%s)" % ms2)
        page.click("[data-mp=mute]"); page.wait_for_timeout(300)
        page.click("[data-mp=next]"); page.wait_for_timeout(800)
        check(page.evaluate("PicoMusic.state().game.title") == "Cancao Teste", "proxima com uma so musica repete a mesma")
        check("musica" not in page.inner_text("#chips").lower(), "tag interna de musica nao aparece nos filtros")
        # tags automaticas e colecoes
        chips = page.inner_text("#chips")
        check("Save" in chips and "2 jogadores" in chips and "Mouse" in chips, "filtros de tags aparecem para as tags existentes (%s)" % chips.replace("\n", " "))
        page.click("[data-filt='tag:save']"); page.wait_for_timeout(200)
        check(page.locator(".grid .card").count() == 1 and "Star Harvest" in page.inner_text("#gal"), "filtro Save mostra so os jogos com save")
        page.click("[data-filt='tag:save']"); page.wait_for_timeout(200)
        check(page.locator(".grid .card").count() == 11, "tocar de novo no filtro limpa")
        page.locator(".card", has_text="Dank Tomb").click(); page.wait_for_selector("#sheet.on"); page.wait_for_timeout(400)
        page.click("[data-newcollfor]"); page.fill("#ask", "Sofa com a galera"); page.click(".modal button[type=submit]"); page.wait_for_timeout(500)
        check("✓ Sofa com a galera" in page.inner_text("#sh-cols"), "criar colecao na tela do jogo ja inclui o jogo")
        page.locator(".card", has_text="Dank Tomb")
        page.keyboard.press("Escape"); page.wait_for_timeout(500)
        page.locator(".card", has_text="Star Harvest").click(); page.wait_for_selector("#sheet.on"); page.wait_for_timeout(400)
        check("Save" in page.inner_text("#sheet") and "2 jogadores" in page.inner_text("#sheet"), "tela do jogo mostra as tags automaticas")
        page.click("[data-coltoggle]"); page.wait_for_timeout(400)
        page.screenshot(path=str(SHOTS / "20-colecoes-detalhe.png"))
        page.keyboard.press("Escape"); page.wait_for_timeout(500)
        page.goto(URL + "/#/biblioteca"); page.wait_for_selector(".grid .card"); page.wait_for_timeout(300)
        page.locator("[data-filt^='col:']").click(); page.wait_for_timeout(300)
        names = page.inner_text("#gal")
        check(page.locator(".grid .card").count() == 2 and "Dank Tomb" in names and "Star Harvest" in names, "filtro da colecao mostra os jogos dela")
        page.screenshot(path=str(SHOTS / "20-colecoes-filtro.png"))
        page.locator("[data-filt^='col:']").click(); page.wait_for_timeout(200)
        # compatibilidade: admin avalia
        page.locator(".card", has_text="Freecell").click(); page.wait_for_selector("#sheet.on"); page.wait_for_timeout(400)
        check("🤔" in page.inner_text("#sh-compat") and "Não testado" in page.inner_text("#sh-compat"), "jogo sem avaliacao mostra 🤔 Nao testado")
        page.fill("#compat-note", "audio estala na fase 2"); page.click("[data-compat=falhas]"); page.wait_for_timeout(500)
        txt = page.inner_text("#sh-compat")
        check("😕" in txt and "Funciona com falhas" in txt and "audio estala" in txt and "avaliado por igor" in txt, "admin avalia com observacao (%s)" % txt.replace("\n", " | "))
        page.screenshot(path=str(SHOTS / "21-compat-detalhe.png"))
        page.keyboard.press("Escape"); page.wait_for_timeout(500)
        check(page.locator(".card", has_text="Freecell").locator(".cbadge").inner_text() == "😕", "cartao ganha o selo 😕")
        page.click("[data-filt='cmp:falhas']"); page.wait_for_timeout(200)
        check(page.locator(".grid .card").count() == 1, "filtro de compatibilidade funciona")
        page.screenshot(path=str(SHOTS / "21-compat-filtro.png"))
        page.click("[data-filt='cmp:falhas']"); page.wait_for_timeout(200)
        # adicionar cartuchos (admin): envia um .p8 novo e um repetido
        up_dir = base / "envio"; up_dir.mkdir(exist_ok=True)
        (up_dir / "lunar_lander.p8").write_text("pico-8 cartridge // http://www.pico-8.com\nversion 42\n__lua__\n-- lunar lander\n-- by igor\n")
        import shutil as _sh; _sh.copy(carts / "dank_tomb.p8.png", up_dir / "copia_dank.p8.png")
        page.click("[data-upload]"); page.wait_for_selector("#drop")
        page.screenshot(path=str(SHOTS / "18-adicionar.png"))
        page.set_input_files("#upf", [str(up_dir / "lunar_lander.p8"), str(up_dir / "copia_dank.p8.png")])
        page.wait_for_selector("#upr .list", timeout=10000); page.wait_for_timeout(300)
        res = page.inner_text("#upr")
        page.screenshot(path=str(SHOTS / "18-adicionar-resultado.png"))
        check("Lunar Lander" in res and "adicionado" in res and "já estava" in res, "admin envia cartucho pelo navegador; repetido e avisado (%s)" % res.replace("\n", " | "))
        check((carts / "lunar_lander.p8").is_file(), "cartucho enviado foi gravado na pasta de cartuchos")
        page.click("[data-upclose]"); page.wait_for_selector(".grid .card:has-text('Lunar Lander')", timeout=5000)
        check(True, "biblioteca mostra o cartucho enviado ao fechar")
        # vigia da pasta: arquivo copiado direto na pasta aparece sozinho
        (carts / "space_jump.p8").write_text("pico-8 cartridge\n__lua__\n-- space jump\n")
        found = False
        for _ in range(30):
            if any(g["title"] == "Space Jump" for g in page.evaluate("fetch('/api/games').then(r => r.json())")["games"]):
                found = True; break
            page.wait_for_timeout(200)
        check(found, "arquivo colocado direto na pasta aparece sozinho (vigia)")
        # busca
        page.click("[data-go=busca]"); page.wait_for_selector("h1:has-text('Busca')"); page.fill("#q", "dank"); page.wait_for_timeout(300)
        check(page.locator(".grid .card").count() == 1, "busca filtra por nome")
        page.fill("#q", "nova team"); page.wait_for_timeout(300)
        check(page.locator(".grid .card").count() == 1, "busca acha pelo autor")
        # detalhe
        page.click("[data-go=biblioteca]"); page.wait_for_selector(".grid .card")
        page.locator(".card", has_text="Celeste Classic").click()
        page.wait_for_selector("#sheet.on"); page.wait_for_timeout(700)
        page.screenshot(path=str(SHOTS / "04-detalhe.png"))
        page.click("[data-fav]"); page.wait_for_timeout(300)
        check("Favorito" in page.inner_text("#sheet"), "favoritar funciona")
        page.click("[data-status=jogando]")
        page.fill("#notes", "fase 3, senha 1234"); page.wait_for_timeout(900)
        # jogar (primeira vez exporta)
        page.click("#sheet [data-play]")
        page.wait_for_function("window.__ready === undefined || true")
        fr = None
        for _ in range(60):
            fr = [f for f in page.frames if "/frame/game.html" in f.url]
            if fr and fr[0].evaluate("window.__ready === true"):
                break
            page.wait_for_timeout(250)
        check(bool(fr) and fr[0].evaluate("window.__ready === true"), "jogo exportado e carregado no iframe")
        c1 = fr[0].evaluate("window.__counter")
        check(c1 == 1, "primeira abertura: contador do save = 1 (veio %s)" % c1)
        page.screenshot(path=str(SHOTS / "05-jogo-desktop.png"))
        geo = fr[0].evaluate("""() => { const c = document.getElementById('canvas').getBoundingClientRect();
            const d = document.documentElement; return {sw: d.scrollWidth, sh: d.scrollHeight, w: innerWidth, h: innerHeight,
            cw: c.width, ch: c.height, menu: getComputedStyle(document.getElementById('p8_menu_buttons')).visibility,
            bg: getComputedStyle(document.body).backgroundColor}; }""")
        check(geo["sw"] <= geo["w"] and geo["sh"] <= geo["h"], "jogo sem barra de rolagem (%s)" % geo)
        check(abs(geo["cw"] - min(geo["w"], geo["h"])) < 2, "tela do jogo ocupa todo o quadro (%s)" % geo)
        check(geo["menu"] == "hidden" and geo["bg"] == "rgb(0, 0, 0)", "moldura e botoes do PICO-8 escondidos (%s)" % geo)
        check(page.evaluate("document.documentElement.classList.contains('nopad')"), "no desktop (sem toque) controles somem no modo Automatico")
        page.wait_for_timeout(450)
        pst = page.evaluate("PicoMusic.state()")
        check(not page.locator("#mplayer").is_visible() and (pst["ctx"] in ("suspended", None) or pst["gain"] < 0.02), "musica pausa durante o jogo (%s)" % pst)
        page.wait_for_timeout(600)
        mode = page.evaluate("PicoPlayer.awakeMode()")
        check(mode in ("wakelock", "video"), "tela acesa ligada durante o jogo (modo: %s)" % mode)
        # filtros de imagem: CRT e Suave (WebGL por cima do jogo)
        read_fx = """() => { const c = document.querySelector('canvas.fx'); const t = document.createElement('canvas'); t.width = 128; t.height = 128;
            const x = t.getContext('2d'); x.imageSmoothingEnabled = false; x.drawImage(c, 0, 0, 128, 128); const d = x.getImageData(0, 0, 128, 128).data;
            let lit = 0, white = 0; for (let i = 0; i < d.length; i += 4) { const s = d[i] + d[i+1] + d[i+2]; if (s > 30) lit++; if (s > 600) white++; }
            const corner = d[0] + d[1] + d[2]; return {lit, white, corner, w: c.width, vis: getComputedStyle(c).display}; }"""
        set_filter(page, "crt"); page.wait_for_timeout(700)
        crt = page.evaluate(read_fx)
        check(crt["vis"] == "block" and crt["lit"] > 4000 and crt["corner"] < 20, "filtro CRT desenha por cima do jogo, com cantos curvos escuros (%s)" % crt)
        page.screenshot(path=str(SHOTS / "23-filtro-crt.png"))
        fr[0].evaluate("""() => { window.__freeze = true; const c = document.getElementById('canvas').getContext('2d');
            c.fillStyle = '#000'; c.fillRect(0, 0, 128, 128); c.fillStyle = '#fff'; for (let i = 20; i < 100; i++) c.fillRect(i, i, 1, 1); }""")
        set_filter(page, "smooth"); page.wait_for_timeout(700)
        sm = page.evaluate("""() => { const c = document.querySelector('canvas.fx'); const t = document.createElement('canvas'); t.width = 512; t.height = 512;
            const x = t.getContext('2d'); x.drawImage(c, 0, 0); const d = x.getImageData(0, 0, 512, 512).data; let white = 0;
            for (let i = 0; i < d.length; i += 4) if (d[i] > 200) white++; return {white, w: c.width}; }""")
        check(sm["w"] == 512 and sm["white"] > 80 * 16 * 1.3, "filtro Suave (Scale4x) arredonda a diagonal: mais pixels que a ampliacao simples (%s vs %d)" % (sm, 80 * 16))
        page.screenshot(path=str(SHOTS / "23-filtro-suave.png"))
        # Game Boy verde: as 16 cores do PICO-8 em faixas -> cada faixa vira o tom certo; 8 tons diferentes no total
        fr[0].evaluate("""() => { const c = document.getElementById('canvas').getContext('2d');
            ['#000000','#1d2b53','#7e2553','#008751','#ab5236','#5f574f','#c2c3c7','#fff1e8','#ff004d','#ffa300','#ffec27','#00e436','#29adff','#83769c','#ff77a8','#ffccaa']
              .forEach((h, i) => { c.fillStyle = h; c.fillRect(i * 8, 0, 8, 128); }); }""")
        set_filter(page, "gb"); page.wait_for_timeout(700)
        gb = page.evaluate("""() => { const c = document.querySelector('canvas.fx'), W = c.width, t = document.createElement('canvas'); t.width = W; t.height = W;
            const x = t.getContext('2d'); x.drawImage(c, 0, 0); const cell = W / 128, out = [];
            for (let i = 0; i < 16; i++) { const d = x.getImageData(Math.floor((i * 8 + 4.5) * cell), Math.floor(64.5 * cell), 1, 1).data; out.push([d[0], d[1], d[2]]); }
            const tones = PicoFilters.gbTones(), GB = PicoFilters.GB.map(h => [0, 2, 4].map(k => parseInt(h.substr(k, 2), 16)));
            const ok = out.every((px, i) => px.every((v, k) => Math.abs(v - GB[tones[i]][k]) <= 3));
            return {ok, distintos: new Set(out.map(String)).size, out}; }""")
        check(gb["ok"] and gb["distintos"] == 8, "filtro Game Boy: cada cor do PICO-8 vira o tom de verde certo, 8 tons (%s)" % {k: gb[k] for k in ("ok", "distintos")})
        page.screenshot(path=str(SHOTS / "23-filtro-gameboy.png"))
        # LCD: grade fina entre os pixels e rastro quando algo se mexe
        fr[0].evaluate("""() => { const c = document.getElementById('canvas').getContext('2d'); c.fillStyle = '#000'; c.fillRect(0, 0, 128, 128);
            c.fillStyle = '#fff'; c.fillRect(8, 40, 40, 40); }""")
        set_filter(page, "lcd"); page.wait_for_timeout(700)
        lcd = page.evaluate("""() => { const c = document.querySelector('canvas.fx'), W = c.width, t = document.createElement('canvas'); t.width = W; t.height = W;
            const x = t.getContext('2d'); x.drawImage(c, 0, 0); const cell = W / 128;
            const mid = x.getImageData(Math.floor(20.5 * cell), Math.floor(60.5 * cell), 1, 1).data[0], edge = x.getImageData(Math.floor(20 * cell), Math.floor(60.5 * cell), 1, 1).data[0];
            const far = x.getImageData(Math.floor(100.5 * cell), Math.floor(10.5 * cell), 1, 1).data;
            return {mid, edge, cell, preto: far[0] + far[1] + far[2]}; }""")
        check(lcd["mid"] > 200 and lcd["edge"] < lcd["mid"] * 0.75, "filtro LCD: grade escura entre os pixels (%s)" % lcd)
        check(lcd["preto"] == 0, "filtro LCD: o preto continua preto (%s)" % lcd["preto"])
        page.screenshot(path=str(SHOTS / "23-filtro-lcd.png"))
        ghost = page.evaluate("""() => new Promise(res => {
            const g = document.querySelector('iframe').contentDocument.getElementById('canvas').getContext('2d');
            g.fillStyle = '#000'; g.fillRect(0, 0, 128, 128); g.fillStyle = '#fff'; g.fillRect(80, 40, 40, 40);   // o quadrado "pulou" para a direita
            const c = document.querySelector('canvas.fx'), cell = c.width / 128, t = document.createElement('canvas'); t.width = c.width; t.height = c.width;
            const x = t.getContext('2d'), seen = []; let n = 0;
            (function tick() { x.drawImage(c, 0, 0); seen.push(x.getImageData(Math.floor(20.5 * cell), Math.floor(60.5 * cell), 1, 1).data[0]);
              if (++n < 14) requestAnimationFrame(tick); else res(seen); })(); })""")
        check(any(25 < v < 200 for v in ghost) and ghost[-1] < 8, "filtro LCD: rastro que some sozinho (%s)" % ghost)
        page.screenshot(path=str(SHOTS / "23-filtro-lcd-rastro.png"))
        # Brilho: quadrado branco no preto -> em volta dele fica um halo; longe continua preto; o quadrado continua nitido
        set_filter(page, "bloom"); page.wait_for_timeout(700)
        px_at = """(pts) => { const c = document.querySelector('canvas.fx'), W = c.width, t = document.createElement('canvas'); t.width = W; t.height = W;
            const x = t.getContext('2d'); x.drawImage(c, 0, 0); const cell = W / 128;
            return pts.map(p => { const d = x.getImageData(Math.floor(p[0] * cell), Math.floor(p[1] * cell), 1, 1).data; return d[0] + d[1] + d[2]; }); }"""
        bl = page.evaluate(px_at, [[100, 60], [76, 60], [72, 60], [10, 10]])   # dentro, 3 px fora, 7 px fora, longe
        check(bl[0] > 740 and bl[1] > 60 and bl[1] > bl[2] and bl[3] < 15, "filtro Brilho: halo em volta do que e claro, que diminui com a distancia (%s)" % bl)
        page.screenshot(path=str(SHOTS / "23-filtro-brilho.png"))
        # So linhas: tela branca -> linhas escuras entre as linhas do PICO-8, mas SEM cantos escuros nem curvatura (diferente do CRT)
        fr[0].evaluate("() => { const c = document.getElementById('canvas').getContext('2d'); c.fillStyle = '#fff'; c.fillRect(0, 0, 128, 128); }")
        set_filter(page, "lines"); page.wait_for_timeout(700)
        ln = page.evaluate(px_at, [[64.5, 64.5], [64.5, 64.02], [0.5, 0.5], [127.5, 127.5]])
        check(ln[0] > 700 and ln[1] < ln[0] * 0.75 and ln[2] > 700 and ln[3] > 700, "filtro So linhas: linhas escuras, cantos claros sem curvatura (%s)" % ln)
        page.screenshot(path=str(SHOTS / "23-filtro-linhas.png"))
        # Suave HD (xBR): circulo e diagonais em pixel art -> bordas arredondadas e com transicao macia; areas lisas continuam lisas
        fr[0].evaluate("""() => { const c = document.getElementById('canvas').getContext('2d'); c.fillStyle = '#1d2b53'; c.fillRect(0, 0, 128, 128);
            const px = (x, y, col) => { c.fillStyle = col; c.fillRect(x, y, 1, 1); };
            for (let y = -20; y <= 20; y++) for (let x = -20; x <= 20; x++) if (x * x + y * y <= 400) px(40 + x, 40 + y, '#ff004d');
            for (let i = 0; i < 40; i++) { px(70 + i, 100 - i, '#ffec27'); px(70 + i, 120 - Math.floor(i / 2), '#00e436'); px(10 + Math.floor(i / 2), 80 + i, '#29adff'); }
            c.fillStyle = '#fff1e8'; c.fillRect(80, 10, 30, 20); }""")
        set_filter(page, "xbr"); page.wait_for_timeout(800)
        xb = page.evaluate("""() => { const c = document.querySelector('canvas.fx'), W = c.width, t = document.createElement('canvas'); t.width = W; t.height = W;
            const x = t.getContext('2d'); x.drawImage(c, 0, 0); const d = x.getImageData(0, 0, W, W).data, cell = W / 128;
            const at = (px, py) => { const i = (Math.floor(py * cell) * W + Math.floor(px * cell)) * 4; return [d[i], d[i + 1], d[i + 2]]; };
            // canto do circulo: pixel do contorno em degrau que o xBR deve arredondar (mistura vermelho com o azul do fundo)
            let blend = 0; for (let i = 0; i < d.length; i += 4) { const r = d[i], b = d[i + 2]; if (r > 40 && r < 215 && b > 30 && d[i + 1] < 80) blend++; }
            return {blend, w: W, centro: at(40.5, 40.5), fundo: at(5.5, 5.5), branco: at(95.5, 20.5), bordaReta: at(80.2, 20.5)}; }""")
        check(xb["blend"] > 200 and xb["centro"] == [255, 0, 77] and xb["fundo"] == [29, 43, 83] and xb["branco"] == [255, 241, 232] and xb["bordaReta"] == [255, 241, 232],
              "filtro Suave HD (xBR): arredonda o circulo com transicao macia e nao borra areas lisas nem bordas retas (%s)" % xb)
        page.screenshot(path=str(SHOTS / "23-filtro-suave-hd.png"))
        set_filter(page, "smooth"); page.wait_for_timeout(800)
        page.screenshot(path=str(SHOTS / "23-filtro-suave-comparar.png"))
        # TV antiga (NTSC): a cor escorre para os lados, chuvisco que muda a cada quadro, cantos escuros
        set_filter(page, "ntsc"); page.wait_for_timeout(800)
        grab = """() => { const c = document.querySelector('canvas.fx'), W = c.width, t = document.createElement('canvas'); t.width = W; t.height = W;
            const x = t.getContext('2d'); x.drawImage(c, 0, 0); const d = x.getImageData(0, 0, W, W).data, cell = W / 128;
            const at = (px, py) => { const i = (Math.floor(py * cell) * W + Math.floor(px * cell)) * 4; return [d[i], d[i + 1], d[i + 2]]; };
            let sum = 0; for (let i = 0; i < d.length; i += 4 * 97) sum += d[i]; return {fora: at(61.5, 40.5), dentro: at(40.5, 40.5), canto: at(0.3, 0.3), sum}; }"""
        n1 = page.evaluate(grab); page.wait_for_timeout(120); n2 = page.evaluate(grab)
        check(n1["fora"][0] > 60 and n1["canto"][0] + n1["canto"][1] + n1["canto"][2] < 30 and n1["sum"] != n2["sum"],
              "filtro TV antiga: vermelho escorre para fora do circulo, cantos escuros e chuvisco mexendo (%s / %s)" % (n1, n2["sum"]))
        page.screenshot(path=str(SHOTS / "23-filtro-tv-antiga.png"))
        fr[0].evaluate("window.__freeze = false")
        set_filter(page, "none"); page.wait_for_timeout(300)
        check(page.evaluate("getComputedStyle(document.querySelector('canvas.fx')).display") == "none", "filtro Nenhum tira a camada")
        # sair -> salva no servidor
        menu_open(page)
        page.screenshot(path=str(SHOTS / "06-menu-home.png"))
        geo = page.evaluate("""() => { const m = document.querySelector('.homemenu'), s = document.querySelector('#player .stage').getBoundingClientRect(), r = m.getBoundingClientRect();
            return {mode: m.dataset.mode, rola: m.scrollHeight > m.clientHeight + 1, jogoDir: Math.round(s.right), menuEsq: Math.round(r.left), tiles: document.querySelectorAll('#hm-tiles .hm-tile').length,
                    states: !document.getElementById('hm-states').hidden}; }""")
        check(geo["mode"] == "side" and not geo["rola"] and geo["jogoDir"] <= geo["menuEsq"] and geo["tiles"] == 3 and not geo["states"],
              "menu Home deitado: 2 colunas a direita, sem rolar, jogo inteiro a esquerda; nativo sem save state (%s)" % geo)
        page.click("[data-pl=exit]"); page.wait_for_selector("#sheet.on", timeout=8000)
        check(page.evaluate("PicoPlayer.awakeMode() === '' && document.querySelector('video.awake') === null"), "ao sair do jogo a tela volta a poder apagar")
        page.wait_for_timeout(600)
        check(page.evaluate("PicoMusic.state().ctx") == "running" and page.locator("#mplayer").is_visible(), "musica volta ao sair do jogo")
        # outro "aparelho": contexto novo, mesmo usuario -> contador continua no 2
        ctx2 = br.new_context(viewport={"width": 1280, "height": 800})
        ctx2.add_init_script("Object.defineProperty(Navigator.prototype, 'wakeLock', {get: function () { return undefined; }})")  # como em http
        p2 = ctx2.new_page()
        login(p2, "igor", "segredo1")
        p2.goto(URL + "/#/biblioteca"); p2.wait_for_selector(".grid .card")
        p2.locator(".card", has_text="Celeste Classic").click(); p2.wait_for_selector("#sheet.on")
        p2.click("#sheet [data-play]")
        fr2 = None
        for _ in range(60):
            fr2 = [f for f in p2.frames if "/frame/game.html" in f.url]
            if fr2 and fr2[0].evaluate("window.__ready === true"):
                break
            p2.wait_for_timeout(250)
        c2 = fr2[0].evaluate("window.__counter")
        p2.wait_for_timeout(600)
        vinfo = p2.evaluate("(() => { const v = document.querySelector('video.awake'); return {mode: PicoPlayer.awakeMode(), tocando: !!v && !v.paused, mudo: !!v && v.muted}; })()")
        check(vinfo == {"mode": "video", "tocando": True, "mudo": True}, "sem Wake Lock (http): video mudo mantem a tela acesa (%s)" % vinfo)
        menu_open(p2); p2.click("[data-pl=awake]"); p2.wait_for_timeout(300)
        check(p2.evaluate("PicoPlayer.awakeMode() === '' && document.querySelector('video.awake') === null"), "desligar 'Tela sempre acesa' no menu solta a tela na hora")
        p2.click("[data-pl=awake]"); p2.wait_for_timeout(500)
        check(p2.evaluate("PicoPlayer.awakeMode()") == "video", "religar no menu volta a segurar a tela")
        check(p2.locator("[data-pl=awake][aria-pressed=true]").count() == 1 and "Ligada" in p2.inner_text("[data-pl=awake]"), "atalho Tela acesa mostra Ligada")
        menu_close(p2)
        check(c2 == 2, "save sincronizado entre aparelhos: contador continuou em 2 (veio %s)" % c2)
        p2.close(); ctx2.close()
        # admin cria usuario; saves separados
        page.goto(URL + "/#/admin"); page.wait_for_selector("#newu"); page.wait_for_timeout(300)
        page.screenshot(path=str(SHOTS / "07-admin.png"))
        page.fill("#nu", "ana"); page.fill("#np", "senha123"); page.click("#newu button[type=submit]")
        page.wait_for_selector("text=ana", timeout=5000)
        ctx3 = br.new_context(viewport={"width": 1280, "height": 800})
        p3 = ctx3.new_page(); login(p3, "ana", "senha123")
        p3.goto(URL + "/#/biblioteca"); p3.wait_for_selector(".grid .card")
        p3.locator(".card", has_text="Celeste Classic").click(); p3.wait_for_selector("#sheet.on")
        check(p3.locator("[data-rename]").count() == 0, "usuario comum nao ve o botao Renomear")
        check(p3.locator("[data-upload]").count() == 0, "usuario comum nao ve Adicionar cartuchos")
        check(p3.locator("[data-compat]").count() == 0 and "compatibilidade" in p3.inner_text("#sheet").lower(), "usuario comum ve a compatibilidade mas nao avalia")
        p3.click("#sheet [data-play]")
        fr3 = None
        for _ in range(60):
            fr3 = [f for f in p3.frames if "/frame/game.html" in f.url]
            if fr3 and fr3[0].evaluate("window.__ready === true"):
                break
            p3.wait_for_timeout(250)
        c3 = fr3[0].evaluate("window.__counter")
        check(c3 == 1, "outro usuario comeca do zero: contador = 1 (veio %s)" % c3)
        p3.close(); ctx3.close()
        # temas
        page.goto(URL + "/#/ajustes"); page.wait_for_selector("#themes")
        check("Sofa com a galera" in page.inner_text("#page") and "2 jogo(s)" in page.inner_text("#page"), "Ajustes lista as colecoes")
        page.click("label:has(#mus)"); page.wait_for_timeout(500)
        check(not page.locator("#mplayer").is_visible(), "desligar a musica em Ajustes esconde o mini-player")
        page.click("label:has(#mus)"); page.wait_for_timeout(300)
        page.click("[data-colren]"); page.fill("#ask", "Sofa"); page.click(".modal button[type=submit]"); page.wait_for_timeout(500)
        check("Sofa" in page.inner_text("#page") and "galera" not in page.inner_text("#page"), "renomear colecao")
        page.click("[data-coldel]"); page.click("#cf-ok"); page.wait_for_timeout(500)
        check("Nenhuma coleção ainda" in page.inner_text("#page"), "apagar colecao (com confirmacao)")
        for t in ("branco", "picocluster", "candy", "sun", "aurora", "1996", "preto"):
            page.click("[data-pick='%s']" % t); page.wait_for_timeout(700)
            check(page.evaluate("document.documentElement.dataset.theme") == t, "tema %s aplicado" % t)
            page.screenshot(path=str(SHOTS / ("08-ajustes-%s.png" % t)))
        for t in ("branco", "picocluster", "candy", "sun", "aurora", "1996"):
            page.click("[data-pick='%s']" % t); page.wait_for_timeout(600)
            page.goto(URL + "/#/biblioteca"); page.wait_for_selector(".grid .card"); page.wait_for_timeout(500)
            page.screenshot(path=str(SHOTS / ("09-biblioteca-%s.png" % t)))
            page.goto(URL + "/#/ajustes"); page.wait_for_selector("#themes")
        page.click("[data-pick=picocluster]"); page.wait_for_timeout(800)
        lit = """() => { const c = document.getElementById('stars'); const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
            let n = 0; for (let i = 3; i < d.length; i += 4) if (d[i] > 60) n++; return n; }"""
        st1 = page.evaluate("window.__stars.state()"); n1 = page.evaluate(lit)
        check(st1["animando"] and 22 <= st1["estrelas"] <= 55 and n1 > 300, "tema PicoCluster: poucas estrelas, visiveis e animando (%s, %d px acesos)" % (st1, n1))
        mv = page.evaluate("""() => new Promise(r => { const a = window.__stars.pos(); setTimeout(() => { const b = window.__stars.pos();
            r(a.filter((p, i) => Math.hypot(b[i][0] - p[0], b[i][1] - p[1]) > 15).length / a.length); }, 1000); })""")
        check(mv == 1, "TODAS as estrelas andaram mais de 15 px em 1 s (fracao: %s)" % mv)
        check(page.evaluate("getComputedStyle(document.getElementById('stars')).opacity") == "1", "canvas das estrelas visivel")
        page.emulate_media(reduced_motion="reduce"); page.wait_for_timeout(400)
        page.goto(URL + "/#/biblioteca"); page.wait_for_selector(".grid .card"); page.wait_for_timeout(600)
        st2 = page.evaluate("window.__stars.state()"); a = page.evaluate(lit); page.wait_for_timeout(500); b = page.evaluate(lit)
        check(st2["animando"], "reduzir movimento do WINDOWS nao para as estrelas (pedido do Igor) (%s)" % st2)
        page.emulate_media(reduced_motion="no-preference")
        page.goto(URL + "/#/ajustes"); page.wait_for_selector("#rm"); page.click("label:has(#rm)"); page.wait_for_timeout(500)
        st3 = page.evaluate("window.__stars.state()"); a = page.evaluate(lit); page.wait_for_timeout(500); b = page.evaluate(lit)
        check((not st3["animando"]) and a > 300 and a == b, "ajuste 'Reduzir movimento' do PicoCluster: estrelas paradas mas visiveis (%s, %d/%d)" % (st3, a, b))
        page.screenshot(path=str(SHOTS / "15-estrelas-paradas.png"))
        page.click("label:has(#rm)"); page.wait_for_timeout(300)
        page.goto(URL + "/#/ajustes"); page.wait_for_selector("#themes")
        # temas Candy e Sun: cena animada no #scene, para no jogo/aba oculta, parada (mas visivel) com Reduzir movimento
        litS = lit.replace("'stars'", "'scene'")
        for t in ("candy", "sun"):
            page.click("[data-pick=%s]" % t); page.wait_for_timeout(900)
            st = page.evaluate("window.__scene.state()"); n = page.evaluate(litS)
            check(st["tema"] == t and st["animando"] and st["itens"] >= 6 and n > 2000, "tema %s: cena desenhada e animando (%s, %d px)" % (t, st, n))
            check(page.evaluate("getComputedStyle(document.getElementById('stars')).opacity") == "0", "tema %s nao mostra as estrelas" % t)
            mvS = page.evaluate("""() => new Promise(r => { const a = window.__scene.pos(); setTimeout(() => { const b = window.__scene.pos();
                r(a.filter((p, i) => Math.hypot(b[i][0] - p[0], b[i][1] - p[1]) > 4).length / a.length); }, 1000); })""")
            check(mvS == 1, "tema %s: tudo se move (%s)" % (t, mvS))
        # Aurora: faixas de luz e ondas pretas correndo na horizontal (sem emenda); 1996: cinza com relevo, sem vidro
        page.click("[data-pick=aurora]"); page.wait_for_timeout(900)
        st = page.evaluate("window.__scene.state()"); n = page.evaluate(litS)
        check(st["tema"] == "aurora" and st["animando"] and n > 20000, "tema Aurora: cena desenhada e animando (%s, %d px)" % (st, n))
        mvA = page.evaluate("""() => new Promise(r => { const a = window.__scene.pos(); setTimeout(() => { const b = window.__scene.pos();
            r(a.map((p, i) => ((b[i][0] - p[0]) + p[2]) % p[2])); }, 1000); })""")
        check(all(4 < d < 200 for d in mvA) and mvA[1] > mvA[0], "tema Aurora: luz e ondas andam na horizontal, ondas mais rapidas (%s px/s)" % mvA)
        seam = page.evaluate("""() => { window.__scene.seek(300.5); const c = document.getElementById('scene'), x = c.getContext('2d'), W = c.width, H = c.height, d = x.getImageData(0, Math.round(H * .3), W, 1).data;
            let worst = 0; for (let i = 2; i < W - 2; i++) { const v = k => d[k * 4] + d[k * 4 + 1] + d[k * 4 + 2];
              worst = Math.max(worst, Math.abs(2 * v(i) - v(i - 2) - v(i + 2))); } return worst; }""")
        check(seam < 60, "tema Aurora: sem linha de emenda na luz (maior salto %s)" % seam)
        page.screenshot(path=str(SHOTS / "16-aurora.png"))
        page.click("[data-pick='1996']"); page.wait_for_timeout(500)
        w95 = page.evaluate("() => { const g = getComputedStyle(document.querySelector('.glass')); return [g.backgroundColor, g.backdropFilter, getComputedStyle(document.body).backgroundColor, window.__scene.state().animando]; }")
        check(w95[0] == "rgb(192, 192, 192)" and w95[1] in ("none", "") and w95[2] == "rgb(0, 128, 128)" and not w95[3], "tema 1996: cinza com relevo, sem vidro, fundo verde-azulado e nada animando (%s)" % w95)
        page.screenshot(path=str(SHOTS / "17-1996.png"))
        page.click("[data-pick=sun]"); page.wait_for_timeout(900)
        sun = page.evaluate("window.__scene.state().sol")
        cross = page.evaluate("""() => { const s = window.__scene.state().sol; return window.__scene.pos().filter(c => c[1] < s[1] + s[2] && c[1] + c[3] > s[1] - s[2]).length; }""")
        check(sun and cross >= 2, "tema Sun: nuvens na altura do sol (vao passar na frente dele) (%s nuvens)" % cross)
        page.goto(URL + "/#/ajustes"); page.wait_for_selector("#rm"); page.click("label:has(#rm)"); page.wait_for_timeout(500)
        a = page.evaluate(litS); page.wait_for_timeout(500); b = page.evaluate(litS)
        check(not page.evaluate("window.__scene.state()")["animando"] and a > 2000 and a == b, "Sun com Reduzir movimento: parado e visivel")
        page.click("label:has(#rm)"); page.wait_for_timeout(300)
        page.click("[data-pick=preto]"); page.wait_for_timeout(1000)
        check(page.evaluate("getComputedStyle(document.getElementById('scene')).opacity") == "0" and not page.evaluate("window.__scene.state()")["animando"], "tema Preto desliga a cena")
        # tema Branco no celular com "modo escuro forcado" do navegador (Chrome/Brave): continua branco
        brd = pw.chromium.launch(args=["--blink-settings=forceDarkModeEnabled=true"])
        cd_ = brd.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, color_scheme="dark")
        pd = cd_.new_page(); login(pd, "igor", "segredo1")
        for t in ("branco", "candy"):
            pd.evaluate("fetch('/api/me/prefs',{method:'PUT',headers:{'X-PC':'1','Content-Type':'application/json'},body:JSON.stringify({theme:'%s'})})" % t)
            pd.goto(URL + "/#/ajustes"); pd.reload(); pd.wait_for_selector("#themes"); pd.wait_for_timeout(800)
            pd.screenshot(path=str(SHOTS / ("16-%s-modo-escuro-forcado.png" % t)))
            from PIL import Image
            px = Image.open(str(SHOTS / ("16-%s-modo-escuro-forcado.png" % t))).convert("RGB").getpixel((6, 420))
            check(min(px) > 200, "tema %s com modo escuro forcado do celular continua claro (pixel %s)" % (t, px))
        pd.evaluate("fetch('/api/me/prefs',{method:'PUT',headers:{'X-PC':'1','Content-Type':'application/json'},body:JSON.stringify({theme:'preto'})})")
        brd.close()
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
            check(b2 & 16, "celular (%s): botao A liga o bit O (valor %s)" % (name, b2))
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
            check(seen == {0, 16} and f[0].evaluate("window.pico8_buttons[0]") == 0, "celular (%s): Aturbo liga e desliga o O sozinho e solta limpo (%s)" % (name, seen))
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
        def press(*ks, hold=170):   # 170 ms: com o navegador de teste ocupado um quadro pode passar de 90 ms
            pt.evaluate("ks => ks.forEach(k => window.__gp.b[k] = true)", list(ks)); pt.wait_for_timeout(hold)
            pt.evaluate("ks => ks.forEach(k => window.__gp.b[k] = false)", list(ks)); pt.wait_for_timeout(130)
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
        press(1); pt.wait_for_timeout(600)
        check(pt.locator("#sheet").count() == 0, "Modo TV: B fecha o detalhe")
        press(5); pt.wait_for_timeout(400)
        check(pt.evaluate("document.querySelector('#tabs [aria-current=page]').dataset.go") == "busca", "Modo TV: RB vai para a proxima aba")
        press(4); pt.wait_for_timeout(400)
        check(pt.evaluate("document.querySelector('#tabs [aria-current=page]').dataset.go") == "biblioteca", "Modo TV: LB volta uma aba")
        pt.mouse.move(10, 10); pt.mouse.move(60, 60); pt.wait_for_timeout(100)
        check(not pt.evaluate("document.documentElement.classList.contains('padnav')"), "Modo TV: destaque some ao usar o mouse")
        # no jogo: Select + Start abre o menu, o jogo nao recebe o controle, B fecha
        pt.locator(".card", has_text="Celeste Classic").click(); pt.wait_for_selector("#sheet.on"); pt.click("#sheet [data-play]")
        frt = None
        for _ in range(60):
            frt = [x for x in pt.frames if "/frame/game.html" in x.url]
            if frt and frt[0].evaluate("window.__ready === true"):
                break
            pt.wait_for_timeout(250)
        hold_read = lambda ks, slot=0: (pt.evaluate("ks => ks.forEach(k => window.__gp.b[k] = true)", list(ks)), pt.wait_for_timeout(160),
                                        frt[0].evaluate("window.pico8_buttons[%d]" % slot), pt.evaluate("ks => ks.forEach(k => window.__gp.b[k] = false)", list(ks)),
                                        pt.wait_for_timeout(120))[2]
        v = hold_read([13, 0])
        check(pt.locator("#player .homemenu.on").count() == 0 and v == 8 | 16 and frt[0].evaluate("window.pico8_buttons[0]") == 0,
              "Modo TV: no jogo, direcional e A vao para o jogo pelo PicoCluster (baixo+O = %s) e soltar zera" % v)
        check(frt[0].evaluate("navigator.getGamepads().length") == 0, "o jogo nao le o controle sozinho (quem le e o PicoCluster, com o mapa de botoes)")
        check(hold_read([9]) == 64, "Start do controle = Start do PICO-8 (bit 64)")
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
        press2(9)                                # Start
        for _ in range(4):
            pt.click("#pw-skip"); pt.wait_for_timeout(80)
        pt.wait_for_timeout(300)
        saved = pt.evaluate("JSON.parse(localStorage.getItem('pc.padmaps'))['Controle Torto (Vendor: 0001)']")
        check(pt.locator("#padwiz").count() == 0 and saved and saved["o"] == [{"b": 2}] and saved["x"] == [{"b": 0}] and "select" not in saved,
              "assistente salva o mapa deste controle neste aparelho (%s)" % saved)
        check("Voltar ao padrão" in pt.inner_text("#padlist"), "controle configurado aparece com Voltar ao padrao")
        pt.screenshot(path=str(SHOTS / "38-controles-fisicos.png"))
        st2 = pt.evaluate("(() => { window.__gp2.b[2] = true; const g = navigator.getGamepads()[1]; const r = PicoPads.read(g); window.__gp2.b[2] = false; return [r.o, r.x]; })()")
        st1 = pt.evaluate("(() => { window.__gp.b[2] = true; const g = navigator.getGamepads()[0]; const r = PicoPads.read(g); window.__gp.b[2] = false; return [r.o, r.x]; })()")
        check(st2 == [True, False] and st1 == [False, True], "botao 2 vira O no controle configurado e continua X no outro (%s %s)" % (st2, st1))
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
        # ---------- Loja (aba Busca): Melhores e Novos, Adicionar, busca, cartucho extra de jogo de varios cartuchos ----------
        for tema, vw in (("preto", (1280, 800)), ("branco", (390, 844)), ("picocluster", (844, 390))):
            cl = br.new_context(viewport={"width": vw[0], "height": vw[1]}, has_touch=vw[0] < 900, is_mobile=vw[0] < 900)
            pl = cl.new_page(); pl.on("pageerror", lambda e: errors.append(str(e))); login(pl, "igor", "segredo1")
            pl.evaluate("fetch('/api/me/prefs',{method:'PUT',headers:{'X-PC':'1','Content-Type':'application/json'},body:JSON.stringify({theme:'%s'})})" % tema)
            pl.goto(URL + "/#/busca"); pl.reload(); pl.wait_for_selector("#loja .store-row .scard")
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
            pl.click("[data-kind=melhores] [data-rn=next]"); pl.wait_for_timeout(900)
            sl = pl.evaluate(rowm + ".scrollLeft")
            check(sl > 500 and pl.locator("[data-kind=melhores] [data-rn=prev]").is_enabled(), "seta Proximos anda uma pagina de cartoes (%s px)" % sl)
            pl.screenshot(path=str(SHOTS / "33-loja-setas.png"))
            pl.click("[data-kind=melhores] [data-rn=prev]"); pl.wait_for_timeout(900)
            check(pl.evaluate(rowm + ".scrollLeft") < 5, "seta Anteriores volta")
            dm = pl.locator("[data-kind=melhores] .scard", has_text="Driftmania")
            check(dm.locator("[data-play]").count() == 1, "jogo que ja esta na pasta aparece com Jogar")
            check(pl.locator("[data-kind=melhores] .scard", has_text="Driftmania DX").locator("[data-install]").inner_text() == "Atualizar", "versao nova aparece com Atualizar")
            n0 = pl.evaluate("fetch('/api/games',{headers:{'X-PC':'1'}}).then(r=>r.json()).then(j=>j.games.length)")
            pl.locator("[data-kind=melhores] .scard", has_text="Lua Nova").locator("[data-install]").click()
            pl.wait_for_selector("[data-kind=melhores] .scard[data-lid='lua_nova-1'] [data-play]", timeout=8000)
            check(pl.evaluate("fetch('/api/games',{headers:{'X-PC':'1'}}).then(r=>r.json()).then(j=>j.games.length)") == n0 + 1, "Adicionar baixa e o jogo entra na biblioteca")
            check("entrou na biblioteca" in pl.inner_text("#toast"), "aviso de jogo adicionado")
            pl.wait_for_timeout(500); pl.screenshot(path=str(SHOTS / "31-loja-adicionado.png"))
            pl.click("[data-more=melhores]"); pl.wait_for_function("document.querySelectorAll('[data-kind=melhores] .scard').length === 31")
            check(pl.locator("[data-more=melhores]").count() == 0, "Ver mais traz a pagina 2 e some quando acaba")
            pl.fill("#q", "lua"); pl.wait_for_selector("#loja .store-grid .scard", timeout=6000)
            check(pl.locator("#gal .card", has_text="Lua Nova").count() == 1 and "Na Loja" in pl.inner_text("#loja"), "digitando: biblioteca em cima e Na Loja embaixo")
            pl.wait_for_timeout(400); pl.screenshot(path=str(SHOTS / "32-loja-busca.png"))
            pl.fill("#q", ""); pl.wait_for_selector("#loja [data-kind=novos]")
            check(pl.locator("#gal .empty").count() == 0, "busca vazia com Loja nao mostra o aviso antigo")
            pl.wait_for_selector("[data-kind=upd] [data-updone]", timeout=20000)
            check(pl.locator("[data-kind=upd] .scard").count() == 1 and "5 → 6" in pl.inner_text("[data-kind=upd]"), "lista de Atualizacoes mostra Driftmania 5 -> 6")
            check(pl.evaluate("getComputedStyle(document.querySelector('[data-kind=upd] .thumb')).imageRendering") in ("pixelated", "crisp-edges"), "capa da atualizacao nitida")
            pl.wait_for_timeout(400); pl.screenshot(path=str(SHOTS / "34-loja-atualizacoes.png"))
            pl.reload(); pl.wait_for_selector(".tab[data-go=busca] .tbadge", timeout=8000)
            check(pl.inner_text(".tab[data-go=busca] .tbadge") == "1", "selo na aba Busca com 1 atualizacao pendente")
            pl.wait_for_selector("[data-kind=upd] [data-updone]", timeout=20000)
            gd = pl.evaluate("fetch('/api/store/updates',{headers:{'X-PC':'1'}}).then(r=>r.json()).then(j=>j.items[0].game_id)")
            pl.click("[data-updall]"); pl.wait_for_selector("text=Seus jogos estão na versão mais nova", timeout=10000)
            check("1 jogo atualizado" in pl.inner_text("#toast"), "Atualizar todos atualiza e avisa")
            check(pl.locator(".tab[data-go=busca] .tbadge").count() == 0, "selo some depois de atualizar")
            check(pl.evaluate("fetch('/api/games',{headers:{'X-PC':'1'}}).then(r=>r.json()).then(j=>j.games.filter(g=>g.id==='%s').length)" % gd) == 1, "jogo atualizado continua o mesmo (mesmo id)")
            pl.screenshot(path=str(SHOTS / "35-loja-atualizado.png"))
            # filtro Melhores (top 50 da Lexaloffle) na biblioteca, na ordem do ranking
            pl.goto(URL + "/#/biblioteca"); pl.wait_for_selector("#chips [data-filt=top]", timeout=15000)
            check("Melhores" in pl.inner_text("#chips [data-filt=top]") and pl.inner_text("#chips [data-filt=top] span") == "2", "chip Melhores com 2 jogos (%s)" % pl.inner_text("#chips [data-filt=top]"))
            pl.click("#chips [data-filt=top]"); pl.wait_for_timeout(400)
            tt = pl.locator("#gal .card .t").all_inner_texts(); rk = pl.locator("#gal .card .rank").all_inner_texts()
            check(tt == ["Lua Nova", "Driftmania DX"] and rk == ["1º", "2º"], "filtro Melhores: so os do top 50, na ordem do ranking (%s %s)" % (tt, rk))
            pl.wait_for_timeout(300); pl.screenshot(path=str(SHOTS / "36-filtro-melhores.png"))
            pl.click("#gal .card >> nth=0"); pl.wait_for_selector("#sheet.on")
            check("1º entre os Melhores" in pl.inner_text("#sheet"), "tela do jogo mostra a posicao nos Melhores")
            pl.goto(URL + "/#/busca"); pl.wait_for_selector("#loja [data-kind=novos]")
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
        ps.goto(URL + "/#/busca"); ps.wait_for_selector("#gal .empty")
        check(ps.locator("#loja").count() == 0, "sem a permissao da Loja a aba Busca fica como antes")
        cs.close()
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
        # ---------- modo offline, passo 2: instalar como app (service worker; localhost conta como https) ----------
        co = br.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True); po = co.new_page(); po.on("pageerror", lambda e: errors.append(str(e)))
        login(po, "igor", "segredo1")
        ok_sw = po.evaluate("() => navigator.serviceWorker.ready.then(r => !!r.active)")
        man = po.evaluate("() => fetch(document.querySelector('link[rel=manifest]').href).then(r => r.json())")
        check(ok_sw and man["display"] == "standalone", "app instalavel: manifesto e service worker ativos (%s, %s)" % (ok_sw, man.get("display")))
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
        n_antes = cdata_de(api_get(po, "/api/games/%s/save" % gid_n))
        seg_antes = [g for g in api_get(po, "/api/games")["games"] if g["id"] == gid_n][0]["seconds"]
        co.set_offline(True); po.goto(URL + "/#/lobby"); po.reload(); po.wait_for_selector(".grid .card", timeout=15000); po.wait_for_timeout(400)
        nomes = po.locator(".grid .card .t").all_inner_texts()
        check(sorted(nomes) == ["Celeste Classic", "Teste Do Nucleo"] and po.locator("[data-filt=off][aria-pressed=true]").count() == 1,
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
        co.set_offline(False); po.wait_for_timeout(4000)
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
        check(not [e for e in errors if "favicon" not in e], "sem erros de JS no console (%s)" % [e for e in errors][:3])
        br.close()
finally:
    srv.terminate()
print("\nCapturas em", SHOTS)
sys.exit(1 if fails else 0)
