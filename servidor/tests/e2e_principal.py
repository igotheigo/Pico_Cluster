"""Ponta a ponta (Chromium) - primeiro acesso, biblioteca, pagina do jogo, jogar, saves entre aparelhos, usuarios, colecoes, temas.
Sozinha: python tests/e2e_principal.py [pasta_de_capturas]   |   todas, ao mesmo tempo: python tests/e2e.py"""
import base64 as _b64  # noqa: F401

from e2e_base import *  # noqa: F401,F403

with navegador() as (pw, br):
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
        tamanho(page, sz); page.wait_for_timeout(250)
        page.screenshot(path=str(SHOTS / ("03-biblioteca-%s.png" % sz)))
    tamanho(page, "M")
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
    chips = filtros_texto(page)
    check("musica" not in chips.lower(), "tag interna de musica nao aparece nos filtros")
    # tags automaticas e colecoes
    check("Save" in chips and "2 jogadores" in chips and "Mouse" in chips, "filtros de tags aparecem para as tags existentes (%s)" % chips.replace("\n", " "))
    filtro(page, "tag:save")
    check(page.locator(".grid .card").count() == 1 and "Star Harvest" in page.inner_text("#gal"), "filtro Save mostra so os jogos com save")
    check("Save" in page.inner_text("#factive") and page.locator(".fbtn.on").count() == 1, "filtro escolhido aparece como pilula e o botao Filtros fica marcado")
    sem_filtro(page)
    check(page.locator(".grid .card").count() == 11 and page.locator("#factive .fpill").count() == 0, "o X da pilula limpa o filtro")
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
    filtro(page, "col:")
    names = page.inner_text("#gal")
    check(page.locator(".grid .card").count() == 2 and "Dank Tomb" in names and "Star Harvest" in names, "filtro da colecao mostra os jogos dela")
    page.screenshot(path=str(SHOTS / "20-colecoes-filtro.png"))
    sem_filtro(page)
    # compatibilidade: admin avalia
    page.locator(".card", has_text="Freecell").click(); page.wait_for_selector("#sheet.on"); page.wait_for_timeout(400)
    check("🤔" in page.inner_text("#sh-compat") and "Não testado" in page.inner_text("#sh-compat"), "jogo sem avaliacao mostra 🤔 Nao testado")
    page.fill("#compat-note", "audio estala na fase 2"); page.click("[data-compat=falhas]"); page.wait_for_timeout(500)
    txt = page.inner_text("#sh-compat")
    check("😕" in txt and "Funciona com falhas" in txt and "audio estala" in txt and "avaliado por igor" in txt, "admin avalia com observacao (%s)" % txt.replace("\n", " | "))
    page.screenshot(path=str(SHOTS / "21-compat-detalhe.png"))
    page.keyboard.press("Escape"); page.wait_for_timeout(500)
    check(page.locator(".card", has_text="Freecell").locator(".cbadge").inner_text() == "😕", "cartao ganha o selo 😕")
    filtro(page, "cmp:falhas")
    check(page.locator(".grid .card").count() == 1, "filtro de compatibilidade funciona")
    page.screenshot(path=str(SHOTS / "21-compat-filtro.png"))
    sem_filtro(page)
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
    # busca (fica na aba Jogos)
    page.fill("#q", "dank"); page.wait_for_timeout(300)
    check(page.locator(".grid .card").count() == 1, "busca filtra por nome")
    page.fill("#q", "nova team"); page.wait_for_timeout(300)
    check(page.locator(".grid .card").count() == 1, "busca acha pelo autor")
    page.fill("#q", "nao existe nenhum"); page.wait_for_timeout(300)
    check(page.locator("[data-naloja]").count() == 1, "nada na biblioteca: oferece procurar na Loja")
    page.click("[data-naloja]"); page.wait_for_selector("h1:has-text('Loja')")
    check(page.input_value("#q") == "nao existe nenhum", "Procurar na Loja leva o texto junto")
    page.goto(URL + "/#/biblioteca"); page.wait_for_selector("#q"); page.fill("#q", ""); page.wait_for_timeout(200)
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
        lum = 0.299 * px[0] + 0.587 * px[1] + 0.114 * px[2]   # claro = luminancia alta (o Candy tem bolhas rosa animadas no fundo)
        check(lum > 150, "tema %s com modo escuro forcado do celular continua claro (pixel %s, luminancia %.0f)" % (t, px, lum))
    pd.evaluate("fetch('/api/me/prefs',{method:'PUT',headers:{'X-PC':'1','Content-Type':'application/json'},body:JSON.stringify({theme:'preto'})})")
    brd.close()
    check(not [e for e in errors if "favicon" not in e], "sem erros de JS no console (%s)" % [e for e in errors][:3])
terminar()
