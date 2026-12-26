"""Mede quanto custa cada quadro de um nucleo (FAKE-08/Retro8) com cartuchos de verdade, sem o servidor.
Uso: python nucleos/medir_nucleo.py PASTA_DE_CARTUCHOS [segundos de jogo] [--nucleo pasta_com_fake08.js] [--freio N]
Mostra, por cartucho: ms por quadro (1/60 s) no meio, em 95% e o pior; e quantas vezes mais rapido que o tempo real."""
import argparse
import functools
import http.server
import json
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser()
ap.add_argument("carts"); ap.add_argument("seg", nargs="?", type=int, default=30)
ap.add_argument("--nucleo", default=str(Path(__file__).resolve().parent.parent / "servidor/static/cores"))
ap.add_argument("--qual", default="fake08"); ap.add_argument("--freio", type=float, default=1); ap.add_argument("--so", default="")
A = ap.parse_args()
FAB = {"fake08": "createFake08", "retro8": "createRetro8"}[A.qual]
PAG = """<!doctype html><canvas id=c width=128 height=128></canvas><script src="/n/%s.js"></script><script>
window.roda = async function (nome, quadros) {
  var M = await %s({ stdin: function () { return null; }, locateFile: function (f) { return '/n/' + f; }, print: function () {}, printErr: function () {} });
  var b = new Uint8Array(await (await fetch('/c/' + encodeURIComponent(nome))).arrayBuffer());
  function str(s) { var n = M.lengthBytesUTF8(s) + 1, p = M._malloc(n); M.stringToUTF8(s, p, n); return p; }
  M.FS.mkdir('/user_data'); M.FS.mkdir('/system'); M.FS.mkdir('/carts'); M.FS.writeFile('/carts/' + nome, b);
  var SV = str('/user_data'), SY = str('/system'), log = M.addFunction(function () {}, 'viii'), fr = 0, som = 0, ult = 0, pulos = 0, dif = 0;
  M._retro_set_environment(M.addFunction(function (c, d) { c &= 0xffff; if (c === 3) { M.HEAPU8[d] = 1; return 1; } if (c === 9) { M.HEAPU32[d >> 2] = SY; return 1; }
    if (c === 31) { M.HEAPU32[d >> 2] = SV; return 1; } if (c === 10) return M.HEAP32[d >> 2] === 2 ? 1 : 0; if (c === 27) { M.HEAPU32[d >> 2] = log; return 1; } if (c === 17) { M.HEAPU8[d] = 0; return 1; } return 0; }, 'iii'));
  M._retro_set_video_refresh(M.addFunction(function (d) { if (d) ult = d; }, 'viiii'));
  M._retro_set_audio_sample(M.addFunction(function () {}, 'vii')); M._retro_set_audio_sample_batch(M.addFunction(function (d, n) { som += n; return n; }, 'iii'));
  M._retro_set_input_poll(M.addFunction(function () {}, 'v'));
  M._retro_set_input_state(M.addFunction(function (p, dv, i, id) { if (p || (dv & 255) !== 1) return 0;   // aperta X/O para sair dos menus e anda para os lados
    var s = Math.floor(fr / 20); return (id === 0 || id === 8) ? (s %% 3 === 0 ? 1 : 0) : id === 7 ? (s %% 16 < 7 ? 1 : 0) : id === 6 ? (s %% 16 > 9 ? 1 : 0) : 0; }, 'iiiii'));
  M._retro_init(); var inf = M._malloc(16), dp = M._malloc(b.length + 1); M.HEAPU8.set(b, dp); M.HEAPU8[dp + b.length] = 0;
  M.HEAPU32[inf >> 2] = str('/carts/' + nome); M.HEAPU32[(inf >> 2) + 1] = dp; M.HEAPU32[(inf >> 2) + 2] = b.length; M.HEAPU32[(inf >> 2) + 3] = 0;
  if (!M._retro_load_game(inf)) return { erro: 'nao abriu' };
  var t = []; for (; fr < quadros; fr++) { var a = performance.now(); M._retro_run(); t.push(performance.now() - a); }
  var px = 0, cor = {}; if (ult) for (var i = 0; i < 16384; i += 7) cor[M.HEAPU16[(ult >> 1) + i]] = 1;
  t = t.slice(120); var o = t.slice().sort(function (x, y) { return x - y; }), soma = t.reduce(function (x, y) { return x + y; }, 0);
  // janelas de 1 segundo: a mais pesada diz se o jogo aguenta a parte dificil
  var pior = 0; for (var j = 0; j + 60 <= t.length; j += 30) { var q = 0; for (var k = 0; k < 60; k++) q += t[j + k]; pior = Math.max(pior, q / 60); }
  return { media: soma / t.length, meio: o[o.length >> 1], p95: o[Math.floor(o.length * 0.95)], max: o[o.length - 1], segPior: pior, som: som / quadros, cores: Object.keys(cor).length };
};
</script>""" % (A.qual, FAB)


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def translate_path(self, path):
        from urllib.parse import unquote
        p = unquote(path.split("?")[0])
        return str(Path(A.nucleo) / p[3:]) if p.startswith("/n/") else str(Path(A.carts) / p[3:])

    def do_GET(self):
        if self.path == "/":
            self.send_response(200); self.send_header("Content-Type", "text/html"); self.end_headers(); self.wfile.write(PAG.encode()); return None
        return super().do_GET()


if __name__ == "__main__":
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        for c in sorted(Path(A.carts).glob("*.p8*")):
            if A.so and A.so not in c.name:
                continue
            p = br.new_page(); p.goto("http://127.0.0.1:%d/" % srv.server_port)
            if A.freio > 1:
                p.context.new_cdp_session(p).send("Emulation.setCPUThrottlingRate", {"rate": A.freio})
            try:
                r = p.evaluate("a => roda(...a)", [c.name, A.seg * 60 + 120])
                print("%-36s" % c.name[:36], "erro " + r["erro"] if "erro" in r else "media %5.2f  meio %5.2f  95%% %5.2f  pior %6.1f  segundo mais pesado %5.2f ms/quadro  (%d cores)" % (
                    r["media"], r["meio"], r["p95"], r["max"], r["segPior"], r["cores"]), flush=True)
            except Exception as e:
                print("%-36s" % c.name[:36], "ERRO", str(e)[:120].replace("\n", " "), flush=True)
            p.close()
        br.close()
