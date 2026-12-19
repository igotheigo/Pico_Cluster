"""Le titulo e autor de dentro de um cartucho PICO-8 (.p8 ou .p8.png).

Convencao oficial do PICO-8: as duas primeiras linhas do codigo sao comentarios com o titulo
e o autor, por exemplo:  -- celeste classic  /  -- by maddy thorson
No .p8.png os dados ficam nos 2 bits menos significativos de cada canal (A R G B) de cada pixel;
o codigo comeca em 0x4300 e pode estar sem compressao, no formato antigo (":c:\\0") ou no novo ("\\0pxa").
Implementacao propria; formato conferido com o shrinko8 (MIT, github.com/thisismypassport/shrinko8).
"""
import re
from pathlib import Path

CODE_START, CART_SIZE = 0x4300, 0x8000
OLD_TABLE = ["", "\n", " ", "0", "1", "2", "3", "4", "5", "6", "7", "8", "9"] + list("abcdefghijklmnopqrstuvwxyz") + \
    list("!#%(){}[]<>+=/*:;.,~_")
MAX_FILE = 2 * 1024 * 1024


class CartError(Exception):
    pass


def rom_from_png(path):
    from PIL import Image
    with Image.open(path) as im:
        if im.size != (160, 205):
            raise CartError("imagem nao tem o tamanho de um cartucho (160x205)")
        px = im.convert("RGBA").tobytes()
    out = bytearray(len(px) // 4)
    for k in range(len(out)):
        r, g, b, a = px[4 * k:4 * k + 4]
        out[k] = ((a & 3) << 6) | ((r & 3) << 4) | ((g & 3) << 2) | (b & 3)
    return bytes(out[:CART_SIZE])


class _Bits:
    def __init__(self, data, pos):
        self.d, self.p, self.b, self.n = data, pos, 0, 0

    def bits(self, k):
        while self.n < k:
            if self.p >= len(self.d):
                raise CartError("codigo comprimido cortado")
            self.b |= self.d[self.p] << self.n
            self.p += 1
            self.n += 8
        v = self.b & ((1 << k) - 1)
        self.b >>= k
        self.n -= k
        return v


def _pxa(data, pos):
    unc = (data[pos + 4] << 8) | data[pos + 5]
    br = _Bits(data, pos + 8)
    mtf = list(range(256))
    out = bytearray()
    while len(out) < unc:
        if br.bits(1):  # literal: indice na lista move-to-front
            extra = 0
            while br.bits(1):
                extra += 1
                if extra > 16:
                    raise CartError("literal invalido")
            idx = br.bits(4 + extra) + (((1 << extra) - 1) << 4)
            if idx > 255:
                raise CartError("indice invalido")
            c = mtf.pop(idx)
            mtf.insert(0, c)
            out.append(c)
        else:  # copia de trecho anterior
            offlen = (5 if br.bits(1) else 10) if br.bits(1) else 15
            off = br.bits(offlen) + 1
            if off == 1 and offlen == 10:  # bloco de bytes crus ate um 0
                while True:
                    c = br.bits(8)
                    if c == 0:
                        break
                    out.append(c)
                continue
            n = 3
            while True:
                part = br.bits(3)
                n += part
                if part != 7:
                    break
            if off > len(out):
                raise CartError("referencia invalida")
            for _ in range(n):
                out.append(out[-off])
    return bytes(out[:unc])


def _old(data, pos):
    unc = (data[pos + 4] << 8) | data[pos + 5]
    p, out = pos + 8, bytearray()
    while p < len(data) and len(out) < unc + 1:
        c = data[p]; p += 1
        if c == 0:
            if p >= len(data):
                break
            c2 = data[p]; p += 1
            if c2 == 0:
                break
            out.append(c2)
        elif c <= 0x3b:
            out += OLD_TABLE[c].encode()
        else:
            if p >= len(data):
                break
            c2 = data[p]; p += 1
            n, off = (c2 >> 4) + 2, ((c - 0x3c) << 4) + (c2 & 0xf)
            if off == 0 or off > len(out):
                raise CartError("referencia invalida")
            for _ in range(n):
                out.append(out[-off])
    return bytes(out[:unc])


def code_from_rom(rom):
    if len(rom) < CODE_START + 8:
        raise CartError("cartucho curto demais")
    head = rom[CODE_START:CODE_START + 4]
    if head == b"\0pxa":
        raw = _pxa(rom, CODE_START)
    elif head == b":c:\0":
        raw = _old(rom, CODE_START)
    else:
        raw = rom[CODE_START:].split(b"\0", 1)[0]
    return raw.decode("latin-1")


def code_from_p8(path):
    text = Path(path).read_bytes()[:MAX_FILE].decode("utf-8", "replace")
    m = re.search(r"^__lua__[ \t]*\r?\n", text, flags=re.M)
    if not m:
        return ""
    rest = text[m.end():]
    nxt = re.search(r"^__[a-z0-9]+__[ \t]*$", rest, flags=re.M)
    return rest[:nxt.start()] if nxt else rest


def _clean(s):
    s = "".join(ch for ch in s if 32 <= ord(ch) < 127)   # P8SCII alem do ASCII vira nada
    s = re.sub(r"\s+", " ", s).strip(" -=*~#:|")
    if s and s == s.lower():                             # o PICO-8 mostra minusculas como maiusculas: "celeste" -> "Celeste"
        s = " ".join(w[:1].upper() + w[1:] for w in s.split(" "))
    return s[:60].strip()


def title_author(code):
    lines = code.replace("\r\n", "\n").split("\n")
    title = author = ""
    if lines and lines[0].lstrip().startswith("--") and not lines[0].lstrip().startswith("--["):
        title = _clean(lines[0].lstrip()[2:])
        if len(lines) > 1 and lines[1].lstrip().startswith("--") and not lines[1].lstrip().startswith("--["):
            a = lines[1].lstrip()[2:].strip()
            a = re.sub(r"^(by|por|made by|feito por)\b[ :]*", "", a, flags=re.I)
            author = _clean(a)
    if not re.search(r"[A-Za-z0-9]", title):
        title = author = ""          # sem titulo, a 2a linha nao e autor (ex.: cabecalho "------")
    if not re.search(r"[A-Za-z0-9]", author):
        author = ""
    return title, author


TAG_RULES = (
    # mouse/teclado do "devkit": poke(0x5f2d,1) (24365 em decimal) e leitura com stat(32), stat(33), stat(34)
    ("mouse", re.compile(r"0x5f2d|\b24365\b|stat\s*\(\s*3[234]\s*\)", re.I)),
    # 2 jogadores: btn/btnp com o 2o argumento sendo o jogador 1..7 (o jogador 0 e o principal)
    ("2p", re.compile(r"\bbtnp?\s*\(\s*[^(),\n]{1,12}?\s*,\s*[1-7]\s*\)")),
    # save: cartdata("id") abre os 64 numeros que o jogo guarda entre partidas
    ("save", re.compile(r"\bcartdata\s*[(\"']")),
)


def detect_tags(code):
    return [name for name, rx in TAG_RULES if rx.search(code)]


def read_code(path):
    p = Path(path)
    if p.stat().st_size > MAX_FILE:
        raise CartError("arquivo grande demais")
    if p.name.lower().endswith(".png"):
        return code_from_rom(rom_from_png(p))
    return code_from_p8(p)


def read_full(path):
    """(titulo, autor, tags). Levanta CartError se o arquivo for invalido."""
    code = read_code(path)
    t, a = title_author(code)
    return t, a, detect_tags(code)


def read_info(path):
    """Devolve (titulo, autor); ('', '') se o cartucho nao seguir a convencao. Levanta CartError se o arquivo for invalido."""
    return title_author(read_code(path))
