"""Ajudante dos testes na TV simulada: a pagina num Chromium daqui, a ponte nativa la (TesteActivity, adb forward 9777).
Uso no python: from tv import *; ver testes em prova_tv.py"""
import json, os, subprocess, time, urllib.request
from playwright.sync_api import sync_playwright
ADB = os.path.expanduser("~/android-sdk/platform-tools/adb"); APP = "br.picocluster.app"; URL = os.environ.get("LAB", "http://127.0.0.1:8099")
PONTE = """(function () { if (window !== window.top) return;
  window.PicoApp = { endereco: function () { return 'x'; }, versao: function () { return '2.0'; }, salvar: function () {}, trocar: function () {}, insets: function () { return '0,0,0,0'; }, tv: function () { return true; } };
  function chama(m, a) { var x = new XMLHttpRequest(); x.open('POST', 'http://127.0.0.1:9777/' + m, false); x.send(JSON.stringify(a)); return x.responseText; }
  window.PicoNativo = {}; ['info', 'abre', 'fecha', 'oficialTem', 'oficialBaixa', 'oficialEstado', 'encerra', 'calar', 'estado', 'volta', 'foto', 'arquivos', 'teclas', 'filtro', 'contas', 'aviso', 'anda'].forEach(function (m) {
    window.PicoNativo[m] = function () { var r = chama(m, Array.prototype.slice.call(arguments)); (window.__log = window.__log || []).push(m + ':' + String(r).length); return m === 'volta' || m === 'oficialTem' ? r === 'true' : r; }; });
})();"""


def adb(*a, bin=False):
    r = subprocess.run([ADB, *a], capture_output=True); return r.stdout if bin else r.stdout.decode(errors="replace")


def ponte(m, *a):
    return urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:9777/" + m, data=json.dumps(list(a)).encode()), timeout=60).read().decode()


def eventos(p=None):
    """leva para a pagina o que o app mandou (evaluateJavascript)"""
    e = urllib.request.urlopen("http://127.0.0.1:9777/eventos", timeout=60).read().decode()
    if p and e:
        p.evaluate(e)
    return e


def tecla(*k):
    for x in k:
        adb("shell", "input", "keyevent", x)


def tela(nome):
    import io
    from PIL import Image
    im = Image.open(io.BytesIO(adb("exec-out", "screencap", "-p", bin=True))).convert("RGB"); im.save(nome); return im


def contas():
    return json.loads(ponte("contas"))


def recomeca(*extras):
    adb("shell", "am", "force-stop", APP); adb("logcat", "-c"); adb("shell", "am", "start", "-W", "-n", APP + "/.TesteActivity", *extras)
    for _ in range(60):
        try:
            return ponte("info")
        except Exception:
            time.sleep(1)


def entra(br):
    cx = br.new_context(viewport={"width": 961, "height": 540}, device_scale_factor=1.332, service_workers="block"); cx.add_init_script(PONTE); p = cx.new_page(); p.set_default_timeout(120000)
    p.goto(URL); p.fill("#u", "igor"); p.fill("#p", "segredo1"); p.click("button[type=submit]"); p.wait_for_selector(".nav"); return p


def abre(p, titulo):
    gid = p.evaluate("t => fetch('/api/games').then(r => r.json()).then(j => j.games.find(g => g.title.toLowerCase().indexOf(t) >= 0).id)", titulo.lower())
    p.goto(URL + "/#/jogo/" + gid); p.reload(); p.wait_for_selector("#sheet.on [data-play]"); p.wait_for_timeout(500); p.click("#sheet [data-play]"); return gid


# cartucho de prova (vai na pasta de cartuchos do servidor de laboratorio, como guarda.p8): conta os toques e guarda a conta no save
GUARDA = """pico-8 cartridge // http://www.pico-8.com
version 41
__lua__
-- guarda
-- by picocluster
cartdata("pc_guarda_1")
n=dget(0) t=0 ant=0
function _update60()
 t+=1
 local b=btn() if b~=0 and ant==0 then n+=1 dset(0,n) end ant=b ult=b~=0 and b or ult
end
function _draw()
 cls(n%16) rectfill(0,0,127,20,0) print("n="..n.." ult="..(ult or 0).." t="..flr(t/60),2,2,7)
 for i=0,15 do rectfill(i*8,100,i*8+7,127,i) end
 circ(64,60,20,7)
end
"""
