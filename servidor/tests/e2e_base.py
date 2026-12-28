"""Base dos testes de ponta a ponta (Chromium): cada parte (tests/e2e_<parte>.py) sobe o SEU servidor, com a sua pasta de dados
e os cartuchos de mentira da fixture, numa porta so dela. Assim as partes rodam sozinhas ou ao mesmo tempo (tests/e2e.py).
Uso numa parte:
    from e2e_base import *          # URL, carts, base, SHOTS, check, login, menu_open..., e2e_fixture
    with navegador() as (pw, br):
        ...
    terminar()"""
import atexit
import base64 as _b64  # noqa: F401  (as partes usam)
import contextlib
import http.cookiejar
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e2e_fixture  # noqa: E402

PARTES = ["principal", "controles", "contas_tv", "loja", "nucleos", "offline", "grande", "musica", "motor", "nativo", "tv_leve"]   # ordem e porta de cada parte
PARTE = Path(sys.argv[0]).stem.replace("e2e_", "")
ROOT = Path(__file__).resolve().parent.parent
SHOTS = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.mkdtemp())
SHOTS.mkdir(parents=True, exist_ok=True)
base = Path(tempfile.mkdtemp(prefix="pc-e2e-%s-" % PARTE))
carts, pbin = e2e_fixture.build(base)
(pbin / "VERSAO.txt").write_text("0.2.5g\n")   # o instalador grava a versao tirada do nome do zip
# uma segunda versao, mais velha (formato do instalador: pasta por versao): aparece como "PICO-8 0.2.4" na escolha do emulador
_v2 = pbin / "0.2.4"; _v2.mkdir()
for _f in ("pico8", "pico8.dat", "game.html.tpl"):
    shutil.copy2(pbin / _f, _v2 / _f)
(_v2 / "game.js.tpl").write_text((pbin / "game.js.tpl").read_text() + "\nwindow.__p8ver = '0.2.4';\n")
(_v2 / "ARQ").write_text("amd64\n")
PORT = 8791 + (PARTES.index(PARTE) if PARTE in PARTES else 20)
BBS_PORT = e2e_fixture.fake_bbs(base / "bbs")      # "Lexaloffle" de mentira para a Loja (listas, miniaturas, cartuchos)
env = dict(os.environ, PICO_BBS_SITE="http://127.0.0.1:%d" % BBS_PORT, PICO_BBS_CARTS="http://127.0.0.1:%d/carts" % BBS_PORT,
           PICO_DATA=str(base / "data"), PICO_CARTS=str(carts), PICO_BIN=str(pbin), PORT=str(PORT), PYTHONPATH=str(ROOT),
           PICO_WATCH="1", PICO_WATCH_INTERVAL="0.5", PICO_MIN_TOKENS="0")   # cartuchos de teste sao minusculos
srv = subprocess.Popen([sys.executable, str(ROOT / "app.py")], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
atexit.register(srv.terminate)   # parte que quebra no meio nao deixa servidor preso na porta
URL = "http://127.0.0.1:%d" % PORT
for _ in range(60):
    try:
        urllib.request.urlopen(URL + "/healthz", timeout=1)
        break
    except Exception:
        time.sleep(.25)
fails = []
errors = []


def check(cond, msg):
    print(("OK   " if cond else "FALHA"), msg, flush=True)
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


# ---------- menu de filtros da biblioteca (filtros.js): abre, vai no grupo certo e escolhe ----------
def abrir_filtros(p):
    if not p.locator("#fm").count():
        p.click("[data-fopen]"); p.wait_for_selector("#fm.on .fm-row"); p.wait_for_timeout(350)


def filtro(p, f):
    """f: '' (todos), 'top', 'off', 'tag:save', 'cmp:falhas', 'col:<id>' ou 'col:' (a 1a colecao)."""
    abrir_filtros(p)
    grupo = {"tag": "tipo", "cmp": "func", "col": "col"}.get(f.split(":")[0]) if ":" in f else None
    if grupo:
        p.click("#fm [data-fpg=%s]" % grupo); p.wait_for_timeout(350)
    sel = "#fm [data-filt^='col:']" if f == "col:" else "#fm [data-filt='%s']" % f
    p.locator(sel).first.click(); p.wait_for_selector("#fm", state="detached"); p.wait_for_timeout(200)


def sem_filtro(p):
    if p.locator("[data-filtoff]").count():
        p.click("[data-filtoff]"); p.wait_for_timeout(200)


def filtros_texto(p):
    """Tudo o que o menu de filtros oferece (pagina principal e os grupos), como texto; fecha no fim."""
    abrir_filtros(p)
    txt = p.inner_text("#fm")
    for g in [x.get_attribute("data-fpg") for x in p.locator("#fm [data-fpg]").all()]:
        p.click("#fm [data-fpg=%s]" % g); p.wait_for_timeout(300); txt += "\n" + p.inner_text("#fm"); p.click("#fm [data-fback]"); p.wait_for_timeout(300)
    p.click("#fm [data-fclose]"); p.wait_for_selector("#fm", state="detached")
    return txt


def tamanho(p, k):
    abrir_filtros(p); p.click("#fm [data-size=%s]" % k); p.wait_for_timeout(200); p.click("#fm [data-fclose]"); p.wait_for_selector("#fm", state="detached")


# ---------- preparar o servidor pela API (rapido), para as partes que nao testam o primeiro acesso ----------
class Api:
    """Sessao HTTP com cookie (como um navegador logado), para preparar dados sem clicar."""

    def __init__(self):
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def call(self, method, path, body=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(URL + path, data=data, method=method, headers={"X-PC": "1", "Content-Type": "application/json"})
        with self.op.open(req, timeout=30) as r:
            return json.loads(r.read() or b"null")


def criar_admin(nome="igor", senha="segredo1"):
    a = Api()
    a.call("POST", "/api/setup", {"username": nome, "password": senha})
    return a


def criar_usuario(admin, nome, senha, **perm):
    """perm: curator=True, store=True..."""
    return admin.call("POST", "/api/admin/users", dict({"username": nome, "password": senha}, **perm))


def varrer(admin):
    """Le a pasta de cartuchos de novo (depois de gravar um cartucho de teste nela)."""
    return admin.call("POST", "/api/admin/scan")


@contextlib.contextmanager
def navegador():
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        try:
            yield pw, br
        finally:
            try:
                br.close()
            except Exception:
                pass


def terminar():
    srv.terminate()
    print("\nCapturas em", SHOTS)
    sys.exit(1 if fails else 0)
