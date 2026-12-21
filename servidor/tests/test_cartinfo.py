"""Leitor de titulo/autor: cartuchos gerados aqui mesmo, com um codificador proprio dos 3 formatos do .p8.png."""
import random
import sys
from pathlib import Path

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import cartinfo  # noqa: E402
from cartinfo import CartError  # noqa: E402

CODE = ("-- celeste classic\n-- by maddy thorson\n" + "".join(
    "function f%d(x)\n  local y=x*%d\n  if y>10 then return y end\n  return x\nend\n" % (i, i) for i in range(120))
    + "-- glifos p8scii: \x80\x81\x8e\x97 fim\n")


class BitW:
    def __init__(self):
        self.out, self.acc, self.n = bytearray(), 0, 0

    def put(self, v, k):
        for i in range(k):
            self.acc |= ((v >> i) & 1) << self.n
            self.n += 1
            if self.n == 8:
                self.out.append(self.acc); self.acc, self.n = 0, 0

    def done(self):
        if self.n:
            self.out.append(self.acc)
        return bytes(self.out)


def enc_pxa(code, raw_block=False):
    data = code.encode("latin-1")
    w, mtf, i = BitW(), list(range(256)), 0
    if raw_block:  # bloco cru: copia com deslocamento 1 em 10 bits
        w.put(0, 1); w.put(1, 1); w.put(0, 1); w.put(0, 10)
        for c in data[:5]:
            w.put(c, 8)
        w.put(0, 8)
        i = 5
    while i < len(data):
        best, boff = 0, 0
        for off in range(1, min(i, 32767) + 1):
            n = 0
            while i + n < len(data) and data[i + n - off] == data[i + n] and n < 200:
                n += 1
            if n > best:
                best, boff = n, off
        if best >= 3 and not (boff == 1 and False):
            w.put(0, 1)
            if boff - 1 < 32:
                w.put(1, 1); w.put(1, 1); w.put(boff - 1, 5)
            elif boff - 1 < 1024 and boff != 1:
                w.put(1, 1); w.put(0, 1); w.put(boff - 1, 10)
            else:
                w.put(0, 1); w.put(boff - 1, 15)
            rem = best - 3
            while rem >= 7:
                w.put(7, 3); rem -= 7
            w.put(rem, 3)
            i += best
        else:
            c = data[i]; idx = mtf.index(c)
            e = 0
            while idx > ((1 << e) - 1) * 16 + (1 << (4 + e)) - 1:
                e += 1
            w.put(1, 1)
            for _ in range(e):
                w.put(1, 1)
            w.put(0, 1)
            w.put(idx - ((1 << e) - 1) * 16, 4 + e)
            mtf.pop(idx); mtf.insert(0, c)
            i += 1
    body = w.done()
    return b"\0pxa" + len(data).to_bytes(2, "big") + (8 + len(body)).to_bytes(2, "big") + body


def enc_old(code):
    table = {ch: i for i, ch in enumerate(cartinfo.OLD_TABLE) if ch}
    data, out, i = code, bytearray(), 0
    while i < len(data):
        best, boff = 0, 0
        for off in range(1, min(i, 3135) + 1):
            n = 0
            while i + n < len(data) and data[i + n - off] == data[i + n] and n < 17 and n < off:
                n += 1
            if n > best:
                best, boff = n, off
        if best >= 3:
            out += bytes([0x3c + (boff >> 4), ((best - 2) << 4) | (boff & 0xf)]); i += best
        elif data[i] in table:
            out.append(table[data[i]]); i += 1
        else:
            out += bytes([0, ord(data[i])]); i += 1
    out += b"\0\0"
    return b":c:\0" + len(data).to_bytes(2, "big") + b"\0\0" + bytes(out)


def make_png(path, codebytes, size=(160, 205)):
    rom = bytearray(random.Random(1).randbytes(0x4300)) + codebytes
    rom += bytes(0x8000 - len(rom))
    im = Image.new("RGBA", size)
    r = random.Random(2)
    px = []
    for k in range(size[0] * size[1]):
        b = rom[k] if k < len(rom) else 0
        base = [r.randrange(256) & ~3 for _ in range(4)]
        px.append((base[0] | ((b >> 4) & 3), base[1] | ((b >> 2) & 3), base[2] | (b & 3), (base[3] | 0xfc) & ~3 | ((b >> 6) & 3)))
    im.putdata(px)
    im.save(path)
    return path


@pytest.mark.parametrize("fmt", ["raw", "old", "pxa", "pxa_bloco_cru"])
def test_roundtrip_all_formats(tmp_path, fmt):
    code = CODE if fmt != "old" else CODE.replace("\x80\x81\x8e\x97", "")
    blob = {"raw": code.encode("latin-1") + b"\0", "old": enc_old(code) if fmt == "old" else b"",
            "pxa": enc_pxa(code), "pxa_bloco_cru": enc_pxa(code, raw_block=True)}[fmt]
    assert len(blob) < 0x8000 - 0x4300, "codigo de teste grande demais"
    p = make_png(tmp_path / "c.p8.png", blob)
    got = cartinfo.code_from_rom(cartinfo.rom_from_png(p))
    assert got == code
    assert cartinfo.read_info(p) == ("Celeste Classic", "Maddy Thorson")


def test_compression_really_used():
    assert len(enc_pxa(CODE)) < len(CODE) / 3  # garante que o teste passa por copias, nao so literais
    assert len(enc_old(CODE.replace("\x80\x81\x8e\x97", ""))) < len(CODE) / 2


@pytest.mark.parametrize("code,expect", [
    ("-- celeste classic\n-- by maddy thorson\n", ("Celeste Classic", "Maddy Thorson")),
    ("-- Driftmania\n-- By Mot\nx=1", ("Driftmania", "Mot")),
    ("--driftmania 5\n--mot\n", ("Driftmania 5", "Mot")),
    ("-- dank tomb\nfunction _init() end", ("Dank Tomb", "")),
    ("x=1\n-- not a title", ("", "")),
    ("--[[ bloco ]]\n-- autor", ("", "")),
    ("-------------\n-- please see the bbs\n", ("", "")),
    ("\n-- linha 2", ("Linha 2", "")),                          # linhas em branco antes do titulo (ex.: Slimeclimb)
    ("\n\n-- slimeclimb\n-- version 1.2\n-- game by uppercasserole\n", ("Slimeclimb", "Uppercasserole")),
    ("-- iNTO rUINS\n-- ERIC BILLINGSLEY\n", ("Into Ruins", "Eric Billingsley")),   # escrito invertido para o PICO-8
    ("-- Driftmania DX\n-- by NOVA TEAM\n", ("Driftmania DX", "Nova Team")),
    ("-- jogo\n-- v1.2\n", ("Jogo", "V1.2")),                    # versao sem autor depois: fica como esta
    ("-- \x80\x81 super \x97 jogo\n-- por \x8eana\n", ("Super Jogo", "Ana")),
    ("-- " + "a" * 200 + "\n", ("A" + "a" * 59, "")),
    ("-- tetris\r\n-- by alguem\r\n", ("Tetris", "Alguem")),
])
def test_title_author_rules(code, expect):
    assert cartinfo.title_author(code) == expect


def test_p8_text_file(tmp_path):
    p = tmp_path / "x.p8"
    p.write_text("pico-8 cartridge // http://www.pico-8.com\nversion 42\n__lua__\n-- pico racer\n-- by zep\nprint(1)\n__gfx__\n0000\n")
    assert cartinfo.read_info(p) == ("Pico Racer", "Zep")
    q = tmp_path / "y.p8"
    q.write_text("sem secao lua")
    assert cartinfo.read_info(q) == ("", "")


def test_bad_inputs(tmp_path):
    img = tmp_path / "grande.p8.png"
    Image.new("RGBA", (300, 300)).save(img)
    with pytest.raises(CartError):
        cartinfo.read_info(img)
    w = BitW(); w.put(0, 1); w.put(0, 1); w.put(100, 15)   # 1o simbolo ja copia de 101 bytes atras: invalido
    bad = b"\0pxa" + (50).to_bytes(2, "big") + (20).to_bytes(2, "big") + w.done()
    with pytest.raises(CartError):
        cartinfo.read_info(make_png(tmp_path / "invalido.p8.png", bad))
    bad_old = b":c:\0" + (50).to_bytes(2, "big") + b"\0\0" + bytes([0x3c + 5, 0x20])
    with pytest.raises(CartError):
        cartinfo.read_info(make_png(tmp_path / "invalido_antigo.p8.png", bad_old))
    junk = tmp_path / "lixo.p8.png"
    junk.write_bytes(b"nao e png")
    with pytest.raises(Exception):
        cartinfo.read_info(junk)


@pytest.mark.parametrize("code,tags", [
    ("poke(0x5f2d,1)\nx=stat(32)", ["mouse"]),
    ("poke(24365, 1)", ["mouse"]),
    ("if stat( 34 )==1 then end", ["mouse"]),
    ("if btn(0,1) then end\nif btnp(4, 1) then end", ["2p"]),
    ("if btn(\x8b,1) then end", ["2p"]),
    ("if btn(0) or btnp(5) then end", []),
    ("if btn(0,0) then end", []),
    ("cartdata(\"meu_jogo\")\ndset(0,1)", ["save"]),
    ("cartdata'x'", ["save"]),
    ("-- sem cartdata aqui? fala de mycartdata\nfunction mycartdata() end", []),
    ("poke(0x5f2d,1) btn(1,1) cartdata(\"a\")", ["mouse", "2p", "save"]),
])
def test_detect_tags(code, tags):
    assert cartinfo.detect_tags(code) == tags


def test_read_full_from_png(tmp_path):
    code = "-- jogo duplo\n-- by ana\ncartdata('jd')\nif btn(0,1) then end\n"
    p = make_png(tmp_path / "d.p8.png", enc_pxa(code))
    assert cartinfo.read_full(p) == ("Jogo Duplo", "Ana", ["2p", "save"])


def _rom_with_audio():
    rom = bytearray(0x8000)
    b = 0x3200 + 3 * 68                      # sfx 3: nota 0 = pitch 33, onda 3 (quadrada), volume 5, efeito 2, sem instrumento
    v = 33 | (3 << 6) | (5 << 9) | (2 << 12)
    rom[b], rom[b + 1] = v & 255, v >> 8
    v2 = 12 | (6 << 6) | (7 << 9) | (0 << 12) | (1 << 15)   # nota 1: instrumento proprio (bit 15)
    rom[b + 2], rom[b + 3] = v2 & 255, v2 >> 8
    rom[b + 65], rom[b + 66], rom[b + 67] = 16, 4, 8
    m = 0x3100 + 2 * 4                       # padrao 2: canal 0 = sfx 3, outros desligados; inicio do loop + parar
    rom[m:m + 4] = bytes([3 | 0x80, 0x41, 0x42 | 0x80, 0x43])
    return bytes(rom)


def test_audio_from_png(tmp_path):
    rom = _rom_with_audio()
    im = Image.new("RGBA", (160, 205))
    im.putdata([(((x >> 4) & 3) | 0x40, ((x >> 2) & 3) | 0x40, (x & 3) | 0x40, 0xfc | ((x >> 6) & 3)) for x in list(rom) + [0] * (160 * 205 - len(rom))])
    p = tmp_path / "a.p8.png"; im.save(p)
    a = cartinfo.read_audio(p)
    s3 = a["sfx"][3]
    assert s3["speed"] == 16 and s3["ls"] == 4 and s3["le"] == 8
    assert s3["notes"][0] == [33, 3, 5, 2, 0] and s3["notes"][1] == [12, 6, 7, 0, 1]
    assert a["music"][2] == {"flags": 1 | 4, "ch": [3, -1, -1, -1]}
    assert a["music"][0] == {"flags": 0, "ch": [0, 0, 0, 0]}
    assert cartinfo.best_song(a) is None    # so um trecho de 4 s que para: jingle, nao musica


def test_audio_from_p8_text(tmp_path):
    sfx0 = "00100408" + "21350" + "0cf70" + "00000" * 30
    p = tmp_path / "m.p8"
    p.write_text("pico-8 cartridge\n__lua__\n-- m\n__sfx__\n" + sfx0 + "\n__music__\n05 00414243\n02 41424344\n")
    a = cartinfo.read_audio(p)
    assert a["sfx"][0]["speed"] == 16 and a["sfx"][0]["ls"] == 4 and a["sfx"][0]["le"] == 8
    assert a["sfx"][0]["notes"][0] == [33, 3, 5, 0, 0] and a["sfx"][0]["notes"][1] == [12, 7, 7, 0, 1]
    assert a["music"][0] == {"flags": 5, "ch": [0, -1, -1, -1]} and a["music"][1] == {"flags": 2, "ch": [-1, -1, -1, -1]}
    assert not cartinfo.has_music(a)        # trecho curto que para


def test_no_music(tmp_path):
    p = tmp_path / "s.p8"
    p.write_text("pico-8 cartridge\n__lua__\n-- s\n__sfx__\n" + "00100000" + "21300" * 32 + "\n__music__\n00 00414243\n")  # volume 0
    assert not cartinfo.has_music(cartinfo.read_audio(p))
    q = tmp_path / "t.p8"; q.write_text("pico-8 cartridge\n__lua__\n-- t\n")
    assert not cartinfo.has_music(cartinfo.read_audio(q))


def _audio(sfx_specs, patterns):
    """sfx_specs: {indice: (speed, ls, le)} com 32 notas audiveis; patterns: lista de (flags, [4 canais])."""
    sfx = [{"speed": 16, "ls": 0, "le": 0, "notes": [[0, 0, 0, 0, 0]] * 32} for _ in range(64)]
    for i, (sp, ls, le) in sfx_specs.items():
        sfx[i] = {"speed": sp, "ls": ls, "le": le, "notes": [[30, 3, 5, 0, 0]] * 32}
    music = [{"flags": 0, "ch": [-1, -1, -1, -1]} for _ in range(64)]
    for i, (fl, ch) in enumerate(patterns):
        music[i] = {"flags": fl, "ch": ch}
    return {"sfx": sfx, "music": music}


PAT = 32 * 16 * 183 / 22050   # um padrao com velocidade 16 dura ~4,25 s


def test_best_song_picks_longest_not_first_jingle():
    # padrao 0: jingle curto que para; padrao 1 vazio; padroes 2-5: tema longo em loop
    a = _audio({0: (16, 0, 0), 1: (16, 0, 0)}, [(4, [0, -1, -1, -1]), (0, [-1, -1, -1, -1]), (1, [1, -1, -1, -1]), (0, [1, -1, -1, -1]),
                                                (0, [1, -1, -1, -1]), (2, [1, -1, -1, -1])])
    b = cartinfo.best_song(a)
    assert b["start"] == 2 and b["loops"] and abs(b["seconds"] - 4 * PAT) < 0.05


def test_short_songs_are_ignored():
    jingle = _audio({0: (16, 0, 0)}, [(4, [0, -1, -1, -1])])                              # 4,25 s sem loop
    assert cartinfo.best_song(jingle) is None and not cartinfo.has_music(jingle)
    two = _audio({0: (16, 0, 0)}, [(4, [0, -1, -1, -1]), (0, [-1, -1, -1, -1]), (4, [0, -1, -1, -1])])
    assert cartinfo.best_song(two) is None
    loop2 = _audio({0: (16, 0, 0)}, [(1, [0, -1, -1, -1]), (2, [0, -1, -1, -1])])          # loop de 8,5 s: musica de verdade
    assert cartinfo.best_song(loop2) == {"start": 0, "seconds": round(2 * PAT, 2), "loops": True}
    loop1 = _audio({0: (16, 0, 0)}, [(3, [0, -1, -1, -1])])                              # loop de 4,25 s: curto demais
    assert cartinfo.best_song(loop1) is None
    long3 = _audio({0: (16, 0, 0)}, [(0, [0, -1, -1, -1]), (0, [0, -1, -1, -1]), (4, [0, -1, -1, -1])])   # 12,7 s sem loop
    assert cartinfo.best_song(long3)["seconds"] > 10


def test_pattern_length_uses_first_non_looping_channel():
    a = _audio({0: (16, 0, 8), 1: (32, 0, 0)}, [(4, [0, 1, -1, -1])])   # canal 0 em loop; manda o canal 1 (velocidade 32)
    sec, loops = cartinfo.song_from(a, 0)
    assert abs(sec - 2 * PAT) < 0.05 and not loops


def _rotulo(path, linhas):
    """Escreve o texto do rotulo como o PICO-8 (letra 3x5 branca), sem estragar os 2 bits de dados de cada pixel."""
    from PIL import Image
    im = Image.open(path).convert("RGBA"); px = im.load()
    for y in range(163, 184):                    # faixa cinza do rotulo (como no PICO-8)
        for x in range(14, 148):
            r, gg, b, a = px[x, y]
            px[x, y] = ((52 & ~3) | (r & 3), (52 & ~3) | (gg & 3), (52 & ~3) | (b & 3), a)
    for y0, txt in zip((167, 175), linhas):
        for i, ch in enumerate(txt):
            g = cartinfo._FONTE_ESTREITA[ord(ch) - 32]
            for yy in range(5):
                for xx in range(3):
                    if g >> (14 - (yy * 3 + xx)) & 1:
                        r, gg, b, a = px[18 + i * 4 + xx, y0 + yy]
                        px[18 + i * 4 + xx, y0 + yy] = ((252 & ~3) | (r & 3), (248 & ~3) | (gg & 3), (240 & ~3) | (b & 3), a)
    im.save(path)


def test_nome_pelo_rotulo_quando_o_codigo_nao_tem(tmp_path):
    """Pedido do Igor (16 mil cartuchos): 1o o nome de dentro do cartucho; se nao tiver, o nome escrito no rotulo."""
    import e2e_fixture
    semcom = "pico-8 cartridge\n__lua__\nx=1 print(x)\n"
    a = tmp_path / "a.p8.png"; e2e_fixture.png_cart(semcom, a); _rotulo(a, ["", "advent 2026 launcher"])
    assert cartinfo.label_text(a) == ("", "advent 2026 launcher")
    assert cartinfo.read_info(a) == ("Advent 2026 Launcher", "")                  # so 1 linha: e o titulo
    b = tmp_path / "b.p8.png"; e2e_fixture.png_cart(semcom, b); _rotulo(b, ["iNTO rUINS", "by ERIC BILLINGSLEY"])
    assert cartinfo.read_info(b) == ("Into Ruins", "Eric Billingsley")
    assert cartinfo.read_full(b)[2] == []                                          # tags continuam vindo do codigo
    # o codigo tem prioridade; o rotulo so completa o autor quando o titulo e o mesmo
    c = tmp_path / "c.p8.png"; e2e_fixture.png_cart("pico-8 cartridge\n__lua__\n-- jogo bom\nprint(1)\n", c); _rotulo(c, ["jogo bom", "by ana"])
    assert cartinfo.read_info(c) == ("Jogo Bom", "Ana")
    d = tmp_path / "d.p8.png"; e2e_fixture.png_cart("pico-8 cartridge\n__lua__\n-- outro\n-- by bia\nprint(1)\n", d); _rotulo(d, ["diferente", "by ana"])
    assert cartinfo.read_info(d) == ("Outro", "Bia")
    e = tmp_path / "e.p8.png"; e2e_fixture.png_cart(semcom, e)                     # sem nada: fica para o nome do arquivo
    assert cartinfo.read_info(e) == ("", "") and cartinfo.label_text(e) == ("", "")
    f = tmp_path / "f.p8.png"; e2e_fixture.make_cart(f, 3)                          # imagem que nao e rotulo do PICO-8: nao vira nome
    assert cartinfo.label_text(f) == ("", "")
    assert cartinfo.code_from_rom(cartinfo.rom_from_png(b)).startswith("x=1")      # o texto do rotulo nao estragou o codigo


def test_varios_cartuchos():
    """Jogo dividido em varios cartuchos (cada um guarda no maximo 32 KB): abre outro com load() ou le de outro com reload/cstore."""
    sim = ['load("fase2.p8")', 'load("#loot_goblin")', "x=load(nome..'.p8')", 'reload(0,0,0x2000,"gfx.p8")',
           'cstore(0,0,0x100,"dados")', 'reload(0,0,f(1,2),"m.p8")', 'if fim then load(prox) end']
    nao = ['obj:load("x")', 'cfg.load("x")', 'function load(x) end load(1)', 'load=function() end load(2)', '-- load("a.p8")',
           '--[[ load("a.p8") ]]', 'reload(0x6000,0x6000,0x2000)', 'reload()', 'load()', 'download(1)', 'preload(x)']
    for s in sim:
        assert cartinfo.varios_cartuchos(s), s
        assert "multi" in cartinfo.detect_tags(s), s
    for s in nao:
        assert not cartinfo.varios_cartuchos(s), s


def test_todas_as_musicas_do_cartucho():
    """Pedido do Igor: nao so a mais longa. Menu (3 padroes que param), fase (4 em loop) e chefe (loop de 2) = 3 musicas;
    o trecho que repete depois da introducao da fase nao conta de novo; jingle curto fica de fora."""
    V = [-1, -1, -1]
    a = _audio({0: (16, 0, 0)}, [
        (0, [0] + V), (0, [0] + V), (4, [0] + V),                     # 0-2: menu, para (12,7 s)
        (0, V + [-1]),                                                # 3: vazio
        (0, [0] + V), (1, [0] + V), (0, [0] + V), (2, [0] + V),       # 4-7: fase: introducao + loop 5-7
        (0, V + [-1]),                                                # 8: vazio
        (1, [0] + V), (2, [0] + V),                                   # 9-10: chefe, loop de 2 (8,5 s)
        (0, V + [-1]),
        (4, [0] + V),                                                 # 12: jingle de 4 s que para
    ])
    ss = cartinfo.songs(a)
    assert [s["start"] for s in ss] == [4, 0, 9]
    assert ss[0]["loops"] and not ss[1]["loops"] and ss[2]["loops"]
    assert abs(ss[0]["seconds"] - 4 * PAT) < 0.05 and abs(ss[1]["seconds"] - 3 * PAT) < 0.05
    assert cartinfo.best_song(a)["start"] == 4                        # a mais longa continua igual (aparelho com app antigo)
    assert cartinfo.songs(_audio({0: (16, 0, 0)}, [(4, [0] + V)])) == []
