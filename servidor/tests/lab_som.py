"""Laboratorio do som na TV (nao entra no e2e): conta as falhas do som com a pagina travando, como numa TV box fraca.
Uso: python tests/lab_som.py [segundos]
Tudo e nosso: um gerador de senoide faz o papel do jogo (onaudioprocess) e um laco ocupado faz o papel da TV lenta. Um AudioWorklet
(linha propria, nao sofre com a pagina travada) confere a senoide na saida: buraco ou emenda torta = 1 falha."""
import functools
import http.server
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parent.parent
SEG = int(sys.argv[1]) if len(sys.argv) > 1 else 15
REC = """registerProcessor('rec', class extends AudioWorkletProcessor {
  constructor() { super(); this.a = this.b = 0; this.zera(); this.c = 2 * Math.cos(0.05);
    this.port.onmessage = e => { if (e.data === 'zera') this.zera(); else this.port.postMessage({ falhas: this.f, mudo: this.z / this.n }); }; }
  zera() { this.n = 1; this.f = this.z = 0; this.u = -1e9; }
  process(i) { const d = i[0][0], L = d ? d.length : 128;
    for (let j = 0; j < L; j++) { const x = d ? d[j] : 0; this.n++;
      if (x === 0 && this.b === 0) this.z++;
      if (Math.abs(x - this.c * this.b + this.a) > 0.01) { if (this.n - this.u > 960) this.f++; this.u = this.n; }
      this.a = this.b; this.b = x; }
    return true; } });"""
JOGO = """<!doctype html><script src="/static/somfila.js"></script><script>
window.liga = async function (tam, quadro, trava, cada) {
  var c = window.c = new AudioContext(), url = URL.createObjectURL(new Blob([%r], { type: 'text/javascript' }));
  await c.audioWorklet.addModule(url); var rec = window.rec = new AudioWorkletNode(c, 'rec'); rec.connect(c.destination);
  var n = window.no = c.createScriptProcessor(tam, 0, 1), ph = 0;
  n.onaudioprocess = function (e) { var d = e.outputBuffer.getChannelData(0); for (var j = 0; j < d.length; j++) d[j] = 0.5 * Math.sin(0.05 * ph++); };
  n.connect(rec); await c.resume();
  function ocupa(ms) { var t = performance.now(); while (performance.now() - t < ms); }
  var ult = performance.now(); window.q = 0;
  (function laco() { q++; ocupa(quadro); if (trava && performance.now() - ult > cada) { ocupa(trava); ult = performance.now(); } requestAnimationFrame(laco); })();
};
window.mede = function (zera) { return new Promise(function (ok) { if (zera) { rec.port.postMessage('zera'); q = 0; return ok(); } rec.port.onmessage = function (e) { ok(e.data); }; rec.port.postMessage('ler'); }); };
</script>""" % REC
PAI = "<!doctype html><script>%s</script><body><iframe src='/jogo.html' style='width:600px;height:400px'></iframe>"


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        corpo = {"/jogo.html": JOGO, "/tv.html": PAI % "window.PicoApp={tv:function(){return true;}};", "/pc.html": PAI % ""}.get(self.path)
        if corpo is None:
            return super().do_GET()
        self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers(); self.wfile.write(corpo.encode())


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(H, directory=str(RAIZ)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
U = "http://127.0.0.1:%d" % srv.server_port
CARGAS = {"leve (8 ms por quadro)": (8, 0, 0), "TV (40 ms por quadro, trava 120 ms a cada 2 s)": (40, 120, 2000),
          "TV pesada (60 ms, trava 250 ms a cada 3 s)": (60, 250, 3000)}
MODOS = {"pedaco 1024 (sem nada)": ("pc", 1024), "pedaco 4096 (1.11.0)": ("pc", 4096), "fila": ("tv", 1024)}
with sync_playwright() as pw:
    br = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
    for nome, (qd, tr, cd) in CARGAS.items():
        for m, (pag, tam) in MODOS.items():
            cx = br.new_context(); p = cx.new_page(); p.goto(U + "/" + pag + ".html"); p.wait_for_timeout(300)
            f = [x for x in p.frames if "jogo" in x.url][0]
            f.evaluate("a => liga(...a)", [tam, qd, tr, cd]); p.wait_for_timeout(5000)
            f.evaluate("mede(true)"); p.wait_for_timeout(SEG * 1000)
            r = f.evaluate("mede(false)"); i = f.evaluate("window.PicoSomFila.info")
            print("%-48s %-24s falhas %3d em %d s, mudo %4.1f%%  %4.1f quadros/s  %s" % (nome, m, r["falhas"], SEG, r["mudo"] * 100, f.evaluate("q") / SEG,
                  "folga %d ms, faltas %d, maior trava %d ms, carga %.0f%%" % (i["folga"] * 1000, i["faltas"], i["espera"], i["carga"] * 100) if pag == "tv" else ""), flush=True)
            cx.close()
    br.close()
