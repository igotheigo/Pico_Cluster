"""Fixture dos testes de ponta a ponta: cartuchos falsos (so pixel art nossa) e um 'pico8' falso que
gera um HTML parecido com o exportado, incluindo um IDBFS imitado em /user_data. Nada do PICO-8 real."""
import random
import stat
from pathlib import Path

from PIL import Image

PAL = [(0, 0, 0), (29, 43, 83), (126, 37, 83), (0, 135, 81), (171, 82, 54), (95, 87, 79), (194, 195, 199), (255, 241, 232),
       (255, 0, 77), (255, 163, 0), (255, 236, 39), (0, 228, 54), (41, 173, 255), (131, 118, 156), (255, 119, 168), (255, 204, 170)]
NAMES = ["celeste-classic", "driftmania-5", "pico_hero", "dank_tomb", "freecell", "zelda_demake", "pico_racer", "tiny_town"]


def make_cart(path, seed):
    r = random.Random(seed)
    im = Image.new("RGB", (160, 205), (24, 24, 28))
    px = im.load()
    for y in range(128):
        for x in range(128):
            band = (y // 16 + seed) % 5
            c = PAL[(x // 8 + y // 8 + band + r.randint(0, 1)) % 16] if (x // 8 + y // 8) % 3 else PAL[(seed + y // 16) % 16]
            px[16 + x, 16 + y] = c
    for y in range(150, 190):
        for x in range(16, 144):
            px[x, y] = PAL[(x // 6 + seed) % 16] if (x + y) % 7 == 0 else (40, 40, 48)
    im.save(path)


FAKE_JS = r"""
(function(){
  var cv=document.getElementById('canvas'),cx=cv.getContext('2d'),x=60,y=60,n=0,DB='/user_data';
  window.__ready=false;
  var r=indexedDB.open(DB,21);
  r.onupgradeneeded=function(){var s=r.result.createObjectStore('FILE_DATA');s.createIndex('timestamp','timestamp',{unique:false});};
  r.onsuccess=function(){
    var db=r.result,tx=db.transaction('FILE_DATA','readwrite'),st=tx.objectStore('FILE_DATA'),g=st.get('/user_data/cdata/test.p8d');
    g.onsuccess=function(){
      n=g.result&&g.result.contents?g.result.contents[0]:0; n=(n+1)&255; window.__counter=n;
      st.put({timestamp:new Date(),mode:33206,contents:new Uint8Array([n,7,7])},'/user_data/cdata/test.p8d');
      window.__ready=true;
    };
    tx.oncomplete=function(){db.close();};
  };
  var atraso=+(localStorage.getItem('fake.atraso')||0),t0=Date.now();   // testes: jogo que demora a desenhar a 1a imagem
  function loop(){
    if(window.__freeze||Date.now()-t0<atraso){requestAnimationFrame(loop);return;}
    var b=window.pico8_buttons[0];
    if(b&1)x-=2;if(b&2)x+=2;if(b&4)y-=2;if(b&8)y+=2;
    window.__x=x;window.__y=y;window.__b=b;
    cx.fillStyle='#1d2b53';cx.fillRect(0,0,128,128);
    cx.fillStyle=(b&16)?'#ff004d':(b&32)?'#29adff':'#fff1e8';cx.fillRect(x,y,8,8);
    cx.fillStyle='#ffec27';cx.fillText('save #'+n,4,10);
    requestAnimationFrame(loop);
  }
  loop();
})();
"""
# exportacao em WebAssembly (-w): antes do jogo, busca o game.wasm pelo nome, como o Emscripten (streaming e, se falhar, o jeito antigo)
FAKE_WASM_JS = r"""
(function(){
  var imp={},nome=(document.currentScript&&document.currentScript.src||'').replace(/[^/]*$/,'')+'game.wasm';
  WebAssembly.instantiateStreaming(fetch(nome,{credentials:'same-origin'}),imp).catch(function(){
    return fetch(nome,{credentials:'same-origin'}).then(function(r){return r.arrayBuffer();}).then(function(b){return WebAssembly.instantiate(b,imp);});
  }).then(function(){window.__leve=true;JOGO});
})();
"""
FAKE_HTML = ('<!DOCTYPE html><html><head><meta charset="utf-8"><title>cart</title></head><body style="margin:0;background:#000">'
             '<div id="p8_container" style="background:#222;padding:40px;display:table;margin:auto"><div id="p8_playarea" style="position:relative">'
             '<canvas id="canvas" width="128" height="128" style="width:576px;height:576px"></canvas>'
             '<div id="p8_menu_buttons" style="position:absolute;left:600px;top:0;width:44px;height:300px;background:#555"></div></div></div>'
             '<script>var pico8_buttons=[0,0,0,0,0,0,0,0];var pico8_state=[];var pico8_mouse=[];window.__keys=[];'
             '["keydown","keypress","keyup"].forEach(function(t){document.addEventListener(t,function(e){window.__keys.push(t+":"+e.key+":"+e.keyCode+":"+(e.charCode||0));});});</script>'
             '<script async type="text/javascript" src="game.js"></script></body></html>')


def build(base: Path):
    carts, pbin = base / "carts", base / "bin"
    carts.mkdir(parents=True, exist_ok=True)
    pbin.mkdir(parents=True, exist_ok=True)
    for i, n in enumerate(NAMES):
        make_cart(carts / (n + ".p8.png"), i + 1)
    (carts / "84521.p8").write_text("pico-8 cartridge // http://www.pico-8.com\nversion 42\n__lua__\n-- star harvest\n-- by nova team\ncartdata(\"sh\")\nif btn(0,1) then end\nprint(1)\n")
    (carts / "mouse_paint.p8").write_text("pico-8 cartridge\n__lua__\n-- mouse paint\n-- by teste\npoke(0x5f2d,1)\nx=stat(32)\n")
    (carts / "cancao.p8").write_text("pico-8 cartridge\n__lua__\n-- cancao teste\n-- by banda\n__sfx__\n00200000" + "21550" * 8 + "25550" * 8 + "28550" * 8 + "2d550" * 8
                                    + "\n__music__\n01 00414243\n02 00414243\n")
    (pbin / "game.html.tpl").write_text(FAKE_HTML)
    (pbin / "game.js.tpl").write_text(FAKE_JS)
    (pbin / "gamew.js.tpl").write_text(FAKE_WASM_JS.replace("JOGO", FAKE_JS))
    (pbin / "game.wasm.tpl").write_bytes(b"\0asm\1\0\0\0")
    exe = pbin / "pico8"
    exe.write_text('#!/bin/bash\nD="$(dirname "$0")"\nfor a in "$@"; do [ "$a" = "-export" ] && X=1; done\n'
                   'if [ -n "$X" ]; then cp "$D/game.html.tpl" "$PWD/game.html"; cp "$D/game.js.tpl" "$PWD/game.js"; fi\n'
                   'case "$*" in *"-export -w game.html"*) cp "$D/gamew.js.tpl" "$PWD/game.js"; cp "$D/game.wasm.tpl" "$PWD/game.wasm";; esac\n')
    exe.chmod(exe.stat().st_mode | stat.S_IEXEC)
    (pbin / "pico8.dat").write_text("x")
    return carts, pbin


def fake_bbs(root: Path):
    """Servidor local que imita a Lexaloffle: lister.php (Melhores/Novos/busca, 2 paginas), miniaturas e cartuchos."""
    import threading
    import urllib.parse
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    root.mkdir(parents=True, exist_ok=True)
    rows = {"featured": [("lua_nova-1", "Lua Nova", "ana"), ("driftmania-5", "Driftmania", "mot"), ("driftmania-6", "Driftmania DX", "mot")],
            "ts": [("cometa-2", "Cometa", "bia"), ("fresco-0", "Fresquinho", "rui")]}
    rows["featured"] += [("filler_%02d-1" % i, "Jogo %02d" % i, "x") for i in range(27)]    # 30 por pagina, como no site: tem "Ver mais"
    page2 = [("ultimo-1", "Ultimo da lista", "zed")]
    for i, lid in enumerate(["lua_nova-1", "driftmania-6", "cometa-2", "fresco-0", "ultimo-1", "parte_dois"]):
        make_cart(root / (lid + ".p8.png"), 20 + i)

    def lister(items):
        out = []
        for i, (lid, title, author) in enumerate(items):
            out.append("['%d', %d, `%s`,\"/bbs/thumbs/pico8_%s.png\",256,170.6,\"2026-12-01 10:00:00\",1,\"%s\",\"2026-12-02 10:00:00\",0,\"\",1,1,0,7,2,'0',[],2,1,7,``,``]"
                       % (100 + i, 500 + i, title, lid, author))
        return "<html><script>pdat=[\n" + ",\n".join(out) + ",\n];</script></html>"

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def send(self, code, body, ctype):
            self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(body)))
            self.end_headers(); self.wfile.write(body)

        def do_GET(self):
            u = urllib.parse.urlparse(self.path); q = dict(urllib.parse.parse_qsl(u.query))
            if u.path == "/bbs/lister.php":
                items = rows.get(q.get("orderby"), [])
                if q.get("page") == "2":
                    items = page2 if q.get("orderby") == "featured" else []
                if q.get("search"):
                    items = [x for x in rows["featured"] + rows["ts"] + page2 if q["search"].lower() in x[1].lower()]
                body = lister(items)
                return self.send(200, body.encode(), "text/html")
            if u.path.startswith("/bbs/thumbs/pico8_"):
                from io import BytesIO
                lid = u.path.rsplit("pico8_", 1)[1][:-4]
                b = BytesIO(); Image.open(root / (lid + ".p8.png") if (root / (lid + ".p8.png")).is_file() else next(root.glob("*.png"))).crop((16, 16, 144, 144)).save(b, "PNG")
                return self.send(200, b.getvalue(), "image/png")
            if u.path == "/bbs/cpost_lister3.php" and q.get("nfo") == "1":
                lid = {"driftmania": "driftmania-6"}.get(q.get("lid", ""), q.get("lid", ""))     # Driftmania tem versao nova
                ok = (root / (lid + ".p8.png")).is_file()
                return self.send(200, (("lid:%s\nmid:%s\ntitle:Parte Dois\nauthor:x\nts:2026-01-01 00:00:00\ncatsub:1792\n" % (lid, q["lid"]))
                                       if ok else "<html>nada</html>").encode(), "text/plain")
            if u.path.startswith("/carts/") or u.path == "/bbs/get_cart.php":
                lid = q.get("lid") or u.path[len("/carts/"):-len(".p8.png")]
                f = root / (lid + ".p8.png")
                return self.send(200, f.read_bytes(), "image/png") if f.is_file() else self.send(404, b"no", "text/plain")
            self.send(404, b"no", "text/plain")

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv.server_address[1]


def core_test_cart():
    """Cartucho de verdade (com Lua) para o FAKE-08: quadrado vermelho anda com o direcional, O toca um som, cartdata conta aberturas."""
    notes = "".join("%02x%x%x%x" % (24 + i, 1, 5, 0) for i in range(8)) + "00000" * 24
    return ("pico-8 cartridge // http://www.pico-8.com\nversion 41\n__lua__\n-- teste do nucleo\n-- by picocluster\n"
            "x=64 y=64 t=0\ncartdata(\"pc_teste_nucleo\")\nn=dget(0)+1 dset(0,n)\n"
            "function _update60()\n t+=1\n if btn(0) then x-=1 end\n if btn(1) then x+=1 end\n if btn(2) then y-=1 end\n if btn(3) then y+=1 end\n"
            " if btnp(4) then sfx(0) end\nend\n"
            "function _draw()\n cls(1)\n rectfill(x-4,y-4,x+4,y+4,8)\n print(\"t=\"..t,2,2,7)\n print(\"n=\"..n,2,10,7)\nend\n"
            "__sfx__\n00080000" + notes + "\n")


def motor_cart():
    """Musica sem parar + centenas de funcoes montadas em tabelas (o save state tem de remontar todas) + memcpy com areas sobrepostas."""
    code = ["-- teste do motor", "-- by picocluster", "music(0)", "x=0 t=0 objs={} lixo={}"]
    for i in range(60):   # muitos prototipos de funcao diferentes, com texto e constantes proprios
        code.append("function faz%d(a) local b,c=a*%d,'texto numero %d' return {n=c,passo=function(s) b+=%d return function(k) return b+k+#c end end,meta=setmetatable({},{__index=function(u,k) return k..c end})} end" % (i, i + 1, i, i % 7))
    code.append("for r=1,8 do " + " ".join("add(objs,faz%d(r))" % i for i in range(60)) + " end")
    # a tela de cima rola 3 bytes para a direita por cima dela mesma: 1o byte marcado tem de aparecer UMA vez
    code.append("poke(0x4300,0x88) for i=1,299 do poke(0x4300+i,i%200) end memcpy(0x4303,0x4300,300) ok=1 for i=1,299 do if peek(0x4303+i)~=i%200 then ok=0 end end")
    code.append("function _update60() t+=1 if btn(1) then x+=1 end if btn(0) then x-=1 end for i=1,20 do local o=objs[1+(t*7+i)%#objs] lixo[i]=o:passo()(t)..o.meta.nome end end")
    code.append("function _draw() cls(1) rectfill(x%120,60,x%120+4,68,8) rectfill(0,0,7,7,ok==1 and 11 or 8) print(t,20,2,7) end")
    notes = "".join("%02x%x%x%x" % (24 + i % 12, 3, 6, 0) for i in range(32))
    return "pico-8 cartridge // http://www.pico-8.com\nversion 41\n__lua__\n" + "\n".join(code) + "\n__sfx__\n00100000" + notes + "\n__music__\n03 00424344\n"


def _pxa_literals(code: bytes) -> bytes:
    """Comprime no formato "pxa" do PICO-8 0.2 usando so literais (valido, sem procurar repeticoes): para testar a leitura."""
    mtf, bits = list(range(256)), []
    for c in code:
        p = mtf.index(c); n = 0
        while p >= 16 * ((1 << (n + 1)) - 1):
            n += 1
        bits += [1] + [1] * n + [0]
        v = p - 16 * ((1 << n) - 1)
        bits += [(v >> k) & 1 for k in range(4 + n)]
        mtf.pop(p); mtf.insert(0, c)
    body = bytearray((len(bits) + 7) // 8)
    for i, b in enumerate(bits):
        if b:
            body[i // 8] |= 1 << (i % 8)
    total = 8 + len(body)
    return b"\0pxa" + bytes([len(code) >> 8, len(code) & 255, total >> 8, total & 255]) + bytes(body)


def png_cart(p8_text: str, path: Path, mode: str = "pxa"):
    """Grava um .p8.png de verdade (1 byte por pixel, 2 bits por canal). mode: pxa (0.2+), c (":c:" antigo) ou raw (texto puro)."""
    lua = p8_text.split("__lua__\n", 1)[1].split("\n__", 1)[0].encode()
    data = bytearray(0x8020)
    if "__sfx__\n" in p8_text:   # sfx 0 (o teste toca com O): 68 bytes por efeito em 0x3200
        hexs = p8_text.split("__sfx__\n", 1)[1].split("\n", 1)[0]
        hdr, notes = bytes.fromhex(hexs[:8]), hexs[8:]
        for i in range(32):
            nb = notes[i * 5:i * 5 + 5]
            pitch, wave, vol, eff = int(nb[0:2], 16), int(nb[2], 16), int(nb[3], 16), int(nb[4], 16)
            w = pitch | (wave & 7) << 6 | vol << 9 | eff << 12 | (wave >> 3) << 15
            data[0x3200 + i * 2], data[0x3200 + i * 2 + 1] = w & 255, w >> 8
        data[0x3200 + 64:0x3200 + 68] = hdr
    if mode == "pxa":
        blob = _pxa_literals(lua)
    elif mode == "c":
        body = b"".join(b"\0" + bytes([c]) for c in lua)
        blob = b":c:\0" + bytes([len(lua) >> 8, len(lua) & 255, 0, 0]) + body
    else:
        blob = lua
    assert len(blob) <= 0x3d00, "codigo grande demais para o teste"
    data[0x4300:0x4300 + len(blob)] = blob
    im = Image.new("RGBA", (160, 205), (30, 30, 60, 255))
    px = im.load()
    for i, b in enumerate(data):
        x, y = i % 160, i // 160
        r, g, bl, a = px[x, y]
        px[x, y] = ((r & ~3) | (b >> 4 & 3), (g & ~3) | (b >> 2 & 3), (bl & ~3) | (b & 3), (a & ~3) | (b >> 6 & 3))
    im.save(path)
