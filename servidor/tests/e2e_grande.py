"""Ponta a ponta (Chromium) - biblioteca grande (pedido do Igor: 16 mil cartuchos travavam a aba Jogos):
100 jogos por vez com "Mostrar mais", e Admin > Cartuchos pequenos (minimo em tokens, descartar, devolver, apagar).
Sozinha: python tests/e2e_grande.py [pasta_de_capturas]   |   todas, ao mesmo tempo: python tests/e2e.py"""
from e2e_base import *  # noqa: F401,F403

N = 260
for i in range(N):   # cartuchos de texto com tamanhos variados: i*12 tokens (0 a ~3.100)
    (carts / ("grande_%03d.p8" % i)).write_text("pico-8 cartridge\nversion 42\n__lua__\n-- jogo %03d\n-- by teste\n%s" % (i, "a=1 b=2 c=3 d=4\n" * i))
for i in range(3):   # jogo dividido em varios cartuchos: abre o proximo com load()
    (carts / ("multi_%d.p8" % i)).write_text("pico-8 cartridge\nversion 42\n__lua__\n-- saga parte %d\n-- by teste\n%sif fim then load(\"saga_%d.p8\") end\n" % (i, "a=1 b=2 c=3 d=4\n" * 80, i + 1))
ADM = criar_admin()
varrer(ADM)
TOTAL = len(ADM.call("GET", "/api/games")["games"])
check(TOTAL >= N, "biblioteca com %d jogos" % TOTAL)


def cards(p):
    return p.locator("#gal .grid > .card").count()


with navegador() as (pw, br):
    for tema, vw in (("preto", (1280, 800)), ("branco", (390, 844)), ("picocluster", (844, 390)), ("1996", (1280, 800)), ("aurora", (390, 844))):
        cl = br.new_context(viewport={"width": vw[0], "height": vw[1]}, has_touch=vw[0] < 900, is_mobile=vw[0] < 900)
        p = cl.new_page(); p.on("pageerror", lambda e: errors.append(str(e))); login(p, "igor", "segredo1")
        p.evaluate("fetch('/api/me/prefs',{method:'PUT',headers:{'X-PC':'1','Content-Type':'application/json'},body:JSON.stringify({theme:'%s'})})" % tema)
        p.goto(URL + "/#/biblioteca"); p.reload(); p.wait_for_selector("#gal .grid .card")
        if tema == "preto":
            t0 = time.time()
            check(cards(p) == 100, "aba Jogos desenha so 100 de %d (%d)" % (TOTAL, cards(p)))
            check("Mostrando 100 de %d" % TOTAL in p.inner_text("#gal .more-row"), "conta quantos esta mostrando")
            check(p.locator("[data-more]").inner_text().strip().startswith("Mostrar mais 100"), "botao Mostrar mais 100 no fim")
            primeiros = p.eval_on_selector_all("#gal .card", "els => els.map(e => e.dataset.game)")
            p.click("[data-more]"); p.wait_for_timeout(200)
            check(cards(p) == 200, "Mostrar mais acrescenta 100 (%d)" % cards(p))
            check(p.eval_on_selector_all("#gal .card", "els => els.slice(0,100).map(e => e.dataset.game)") == primeiros, "os 100 primeiros continuam no lugar (nao redesenha tudo)")
            check(p.evaluate("document.activeElement === document.querySelectorAll('#gal .card')[100]"), "foco vai para o 1o jogo novo (controle e teclado)")
            resto = TOTAL - 200
            check(p.locator("[data-more]").inner_text().strip().startswith("Mostrar mais %d" % min(100, resto)), "ultimo pedaco: Mostrar mais %d" % min(100, resto))
            while p.locator("[data-more]").count():
                p.click("[data-more]"); p.wait_for_timeout(150)
            check(cards(p) == TOTAL and p.locator("#gal .more-row").count() == 0, "no fim o botao some (%d jogos)" % cards(p))
            # tamanho P/M/G e abrir/fechar a ficha nao voltam ao comeco
            p.click(".seg [data-size=P]"); p.wait_for_timeout(200)
            check(cards(p) == TOTAL, "trocar o tamanho da galeria mantem os ja mostrados")
            p.locator("#gal .card").nth(150).click(); p.wait_for_selector(".sheet", timeout=5000); p.keyboard.press("Escape"); p.wait_for_timeout(500)
            check(cards(p) == TOTAL, "abrir e fechar a ficha de um jogo mantem a lista")
            p.click(".seg [data-size=M]"); p.wait_for_timeout(150)
            # busca e filtro: voltam aos 100 primeiros
            p.fill("#q", "teste"); p.wait_for_timeout(250)
            n1 = ADM.call("GET", "/api/games")["games"]; n1 = sum(1 for g in n1 if "teste" in (g["title"] + " " + (g["author"] or "")).lower())
            check(cards(p) == min(100, n1) and (n1 <= 100 or "de %d" % n1 in p.inner_text("#gal .more-row")), "busca: %d resultados, 100 por vez" % n1)
            p.fill("#q", ""); p.wait_for_timeout(250)
            check(cards(p) == 100, "limpar a busca volta aos 100 primeiros")
            check(time.time() - t0 < 30, "tudo rapido (%.1f s)" % (time.time() - t0))
            # filtro Varios cartuchos (tag automatica)
            ch = p.locator("#chips [data-filt='tag:multi']")
            check(ch.count() == 1 and "Vários cartuchos" in ch.inner_text() and ch.inner_text().strip().endswith("3"), "filtro Vários cartuchos com 3 jogos")
            ch.click(); p.wait_for_timeout(250)
            check(cards(p) == 3 and p.locator("#gal .more-row").count() == 0, "filtro mostra so os 3, sem Mostrar mais")
            p.locator("#chips").screenshot(path=str(SHOTS / "69-filtro-varios-cartuchos.png"))
            p.locator("#gal .card").first.click(); p.wait_for_selector(".sheet", timeout=5000); p.wait_for_timeout(400)
            check("Vários cartuchos" in p.inner_text(".sheet"), "ficha do jogo mostra a tag Vários cartuchos")
            p.keyboard.press("Escape"); p.wait_for_timeout(400)
            ch.click(); p.wait_for_timeout(250)
            check(cards(p) == 100, "tirar o filtro volta aos 100 primeiros")
            # Favoritos com poucos jogos: sem botao
            p.goto(URL + "/#/favoritos"); p.wait_for_timeout(500)
            check(p.locator("#gal .more-row").count() == 0, "lista curta nao mostra Mostrar mais")
            p.goto(URL + "/#/biblioteca"); p.wait_for_selector("#gal .grid .card")
        p.evaluate("window.scrollTo(0, document.body.scrollHeight)"); p.wait_for_timeout(400)
        p.screenshot(path=str(SHOTS / ("70-mostrar-mais-%s-%dx%d.png" % (tema, vw[0], vw[1]))))
        if tema == "preto":
            bx = p.locator("[data-more]").bounding_box()
            check(bx and bx["height"] >= 44, "botao com area de toque de 44 px ou mais")
            check("glass" in (p.get_attribute("[data-more]", "class") or ""), "botao de vidro (APPLE.md)")
        cl.close()

    # ---------- Admin > Cartuchos pequenos ----------
    cl = br.new_context(viewport={"width": 1280, "height": 900})
    p = cl.new_page(); p.on("pageerror", lambda e: errors.append(str(e))); login(p, "igor", "segredo1")
    p.evaluate("fetch('/api/me/prefs',{method:'PUT',headers:{'X-PC':'1','Content-Type':'application/json'},body:JSON.stringify({theme:'preto'})})")
    p.goto(URL + "/#/admin"); p.reload(); p.wait_for_selector("#peq-in")
    check(p.input_value("#peq-in") == "0", "minimo atual aparece (0 nos testes)")
    check(p.locator(".peq-faixas .pf").count() == 6, "faixas de tamanho (0-99, 100-299 ...)")
    p.fill("#peq-in", "500"); p.wait_for_timeout(700)
    prev = ADM.call("GET", "/api/admin/pequenos?min=500")
    txt = p.inner_text("#peq")
    check("prévia" in txt and ("%d" % prev["pequenos"]) in txt.replace(".", ""), "previa ao digitar: %d abaixo de 500" % prev["pequenos"])
    check(p.locator(".pf.abaixo").count() == 3, "faixas abaixo do minimo em vermelho")
    check(p.locator("#peq-save").is_enabled(), "Salvar liberado quando o numero mudou")
    check(ADM.call("GET", "/api/admin/pequenos")["min"] == 0, "previa nao grava")
    p.screenshot(path=str(SHOTS / "71-admin-pequenos-previa.png"), full_page=True)
    p.click("#peq-save"); p.wait_for_timeout(700)
    check(ADM.call("GET", "/api/admin/pequenos")["min"] == 500, "Salvar grava o minimo")
    vis = len(ADM.call("GET", "/api/games")["games"])
    check(vis == TOTAL - prev["pequenos"], "biblioteca esconde os pequenos (%d de %d)" % (vis, TOTAL))
    # descartar com confirmacao
    p.click("#peq-desc"); p.wait_for_selector(".modal [role=alertdialog]")
    p.screenshot(path=str(SHOTS / "72-admin-descartar-confirma.png"))
    p.click("#cf-ok"); p.wait_for_timeout(1500)
    fora = sorted(x.name for x in (base / "data" / "descartados").rglob("*") if x.is_file())
    check(len(fora) >= prev["pequenos"] - prev["protegidos"], "descartar move os arquivos para descartados (%d)" % len(fora))
    check(not (carts / "grande_000.p8").exists() and (carts / "grande_259.p8").exists(), "pequeno saiu da pasta, grande ficou")
    check(p.locator("#peq-dev").is_enabled() and ("(%d)" % len(fora)) in p.inner_text("#peq-dev").replace(".", ""), "Devolver mostra quantos estao descartados")
    p.screenshot(path=str(SHOTS / "73-admin-descartados.png"), full_page=True)
    p.click("#peq-dev"); p.wait_for_timeout(1500)
    check((carts / "grande_000.p8").exists() and not [x for x in (base / "data" / "descartados").rglob("*") if x.is_file()], "Devolver traz tudo de volta")
    p.click("#peq-desc"); p.wait_for_selector(".modal [role=alertdialog]"); p.click("#cf-ok"); p.wait_for_timeout(1500)
    p.click("#peq-del"); p.wait_for_selector(".modal [role=alertdialog]"); p.click("#cf-ok"); p.wait_for_timeout(1000)
    check(not (base / "data" / "descartados").exists() and "(0)" in p.inner_text("#peq-del"), "Apagar de vez apaga os descartados")
    # celular e tema claro
    for tema, vw in (("branco", (390, 844)), ("1996", (390, 844))):
        p.evaluate("fetch('/api/me/prefs',{method:'PUT',headers:{'X-PC':'1','Content-Type':'application/json'},body:JSON.stringify({theme:'%s'})})" % tema)
        p.set_viewport_size({"width": vw[0], "height": vw[1]}); p.reload(); p.wait_for_selector("#peq-in")
        p.fill("#peq-in", "1000"); p.wait_for_timeout(700)
        p.locator("#peq").scroll_into_view_if_needed(); p.wait_for_timeout(300)
        p.screenshot(path=str(SHOTS / ("74-admin-pequenos-%s-%dx%d.png" % (tema, vw[0], vw[1]))))
        larg = p.evaluate("document.documentElement.scrollWidth")
        check(larg <= vw[0], "Admin > Cartuchos pequenos cabe na largura do celular no tema %s (%d px)" % (tema, larg))
    cl.close()

check(not errors, "sem erros de JavaScript %s" % errors[:3])
terminar()
