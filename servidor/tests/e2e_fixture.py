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
  function loop(){
    if(window.__freeze){requestAnimationFrame(loop);return;}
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
    exe = pbin / "pico8"
    exe.write_text('#!/bin/bash\nD="$(dirname "$0")"\nfor a in "$@"; do [ "$a" = "-export" ] && X=1; done\n'
                   'if [ -n "$X" ]; then cp "$D/game.html.tpl" "$PWD/game.html"; cp "$D/game.js.tpl" "$PWD/game.js"; fi\n')
    exe.chmod(exe.stat().st_mode | stat.S_IEXEC)
    (pbin / "pico8.dat").write_text("x")
    return carts, pbin
