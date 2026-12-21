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


_BITS = [bytes(((v & 3) << s) for v in range(256)) for s in (4, 2, 0, 6)]   # 2 bits de baixo de R, G, B, A no lugar certo


def _pixels(path):
    from PIL import Image
    with Image.open(path) as im:
        if im.size != (160, 205):
            raise CartError("imagem nao tem o tamanho de um cartucho (160x205)")
        return im.convert("RGBA").tobytes()


def rom_from_png(path, px=None):
    """Os dados do cartucho vem dos 2 bits mais baixos de cada canal (A R G B) de cada pixel. Feito com bytes.translate e
    inteiros grandes (rapido: ~1 ms por cartucho; antes, pixel a pixel, ~10 ms -> importa com 16 mil cartuchos)."""
    px = px if px is not None else _pixels(path)
    r, g, b, a = (px[i::4].translate(_BITS[i]) for i in range(4))
    v = int.from_bytes(r, "big") | int.from_bytes(g, "big") | int.from_bytes(b, "big") | int.from_bytes(a, "big")
    return v.to_bytes(len(r), "big")[:CART_SIZE]


# ---------------- texto do rotulo: o PICO-8 escreve o nome e o autor embaixo da imagem do cartucho ----------------
# Fonte do PICO-8 (3x5 nas letras; 7x5 nos simbolos), tirada da tabela do FAKE-08 (licenca MIT). O texto fica em 2 linhas
# (y=167 e y=175), a partir de x=18, cada letra ocupando 4 px (simbolo: 8 px), branco sobre cinza.
_FONTE_ESTREITA = (
    0, 9346, 23040, 24445, 31994, 21157, 28079, 10240, 10530, 8778, 21973, 1488, 20, 448, 2, 5268,
    31599, 25751, 29671, 29391, 23497, 31183, 18927, 29257, 31727, 31689, 1040, 1044, 5393, 3640, 17492, 29378,
    11107, 3965, 3503, 3879, 3438, 4007, 4004, 3887, 2941, 3735, 3734, 2989, 2343, 4077, 3437, 1902,
    3964, 1395, 3957, 1806, 3730, 2923, 2938, 2943, 2733, 3023, 3687, 26918, 17553, 12875, 10752, 7,
    8704, 31725, 31663, 14627, 27503, 31143, 31140, 14639, 23533, 29847, 29846, 23469, 18727, 32621, 27501, 15214,
    31716, 11123, 31661, 14798, 29842, 23403, 23418, 23423, 23213, 23503, 29351, 13715, 9362, 25814, 992, 1391,
)
_FONTE_LARGA = (
    918024, 918588, 1392640, 35531352, 50929921, 58720318, 68030556, 69145104, 85923344, 118424632,
    143296640, 168378624, 176227376, 289473968, 541131824, 1111789729, 1206065676, 1661471750, 1728185352, 2157496328,
    2176982578, 2177110046, 2181337533, 2182660616, 2207223304, 2208292642, 2215608604, 2223243676, 2273446188, 2277540376,
    2277555848, 2277639184, 2277641224, 2277643609, 3775011896, 4028662047, 4328982800, 4358348292, 4358439432, 4360569352,
    4408645907, 4412772391, 4420935432, 4425290022, 4427384846, 4559668028, 4869882124, 4951644318, 4964253956, 4964271112,
    5410982566, 6293849096, 6442587481, 6519029888, 7517208844, 7517209616, 7533102142, 7533986832, 7575932436, 7631395612,
    7638851356, 7646354970, 7646679068, 7648302382, 8054079548, 8061964422, 8061965190, 8062485511, 8140252338, 8256504076,
    8357757316, 8657572124, 8657572664, 8661797124, 8670547998, 8707973830, 9164587528, 9225933092, 9389543976, 9647466253,
    9760741165, 9794293788, 10421563684, 10421563811, 10801076358, 11091870232, 12459787016, 12686201895, 12923689220, 14626557448,
    15040778270, 15066934578, 15072691471, 15335401650, 16115532348, 16140667022, 16647225662, 16647225880, 16647259698, 16647357208,
    16647521284, 16647522336, 16648208652, 16651518980, 16660701244, 16660808711, 16701853246, 16714334728, 16852253630, 16852382142,
    16860640190, 16869356990, 16885807550, 16894194110, 16981184703, 17247044720, 17323567392, 17716178622, 18290378948, 19459108275,
    22906492245, 22996675285, 25377089115, 26380636444, 34093383807, 34288427263, 34359738367,
)
_LETRA = {g: chr(32 + i) for i, g in enumerate(_FONTE_ESTREITA)}
_SIMBOLO = frozenset(_FONTE_LARGA)


def label_text(path, px=None):
    """As 2 linhas de texto do rotulo (como estao no cartucho: minuscula = letra grande do PICO-8). '' se vazia.
    So le se a faixa do texto tiver a cara do PICO-8 (fundo cinza 52 e letras brancas): imagem qualquer nao vira nome."""
    px = px if px is not None else _pixels(path)
    ok = tot = 0
    for y in range(165, 182):
        for x in range(16, 146):
            k = (y * 160 + x) * 4
            cor = (px[k] >> 2, px[k + 1] >> 2, px[k + 2] >> 2)
            tot += 1
            ok += cor in ((13, 13, 13), (63, 62, 60))
    if ok < tot * 0.97:
        return "", ""

    def bits(x, y, w):
        v = 0
        for yy in range(5):
            for xx in range(w):
                if x + xx >= 160:
                    v <<= 1; continue
                k = ((y + yy) * 160 + x + xx) * 4
                v = (v << 1) | (1 if px[k] + px[k + 1] + px[k + 2] > 500 else 0)
        return v
    out = []
    for y in (167, 175):
        x, t = 18, ""
        while x < 18 + 128:
            g = bits(x, y, 3)
            if g in _LETRA:
                t += _LETRA[g]; x += 4
            elif bits(x, y, 7) in _SIMBOLO:   # simbolo do PICO-8 (coracao, setas...): fica de fora
                x += 8
            else:                             # desconhecido: pula
                x += 4
        out.append(t.strip())
    return out[0], out[1]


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


def _caixa(s):
    """Maiusculas e minusculas como aparecem no PICO-8. No editor dele, a letra minuscula aparece GRANDE e a maiuscula
    aparece pequena; por isso "iNTO rUINS" no codigo e "Into Ruins" na tela."""
    letras = [c for c in s if c.isalpha()]
    if not letras:
        return s
    if s == s.lower():                                   # tudo minusculo (o normal no PICO-8): "celeste" -> "Celeste"
        return " ".join(w[:1].upper() + w[1:] for w in s.split(" "))
    ws = re.findall(r"[A-Za-z]+", s)
    inv = sum(1 for w in ws if len(w) > 1 and w[0].islower() and w[1:].isupper())
    norm = sum(1 for w in ws if len(w) > 1 and w[0].isupper() and w[1:].islower())
    if inv > norm:                                       # escrito "invertido" para aparecer certo no PICO-8
        s = s.swapcase()
    if s == s.upper() and len(letras) >= 4:              # tudo maiusculo: "ERIC BILLINGSLEY" -> "Eric Billingsley"
        s = " ".join(w[:1].upper() + w[1:].lower() for w in s.split(" "))
    return s


def _clean(s):
    s = "".join(ch for ch in s if 32 <= ord(ch) < 127)   # P8SCII alem do ASCII vira nada
    s = re.sub(r"\s+", " ", s).strip(" -=*~#:|")
    if s:
        s = _caixa(s)
    return s[:60].strip()


_POR = re.compile(r"^(?:(?:a )?(?:game|made|code|coded|art|music|programmed|written|created)\s+)?(?:by|por|feito por)\b[ :]*", re.I)
_VERSAO = re.compile(r"^\s*(?:v|ver\.?|version|versao)\s*\d[\w.]*\s*$", re.I)


def _autor(a):
    return _clean(_POR.sub("", a.strip()))


def title_author(code):
    lines = code.replace("\r\n", "\n").split("\n")
    while lines and not lines[0].strip():               # linhas em branco antes do titulo (ex.: Slimeclimb)
        lines.pop(0)
    com = lambda l: l.lstrip().startswith("--") and not l.lstrip().startswith("--[")
    title = author = ""
    if lines and com(lines[0]):
        title = _clean(lines[0].lstrip()[2:])
        resto = [l.lstrip()[2:].strip() for l in lines[1:3] if com(l)] if len(lines) > 1 and com(lines[1]) else []
        if resto and _VERSAO.match(resto[0]) and len(resto) > 1:   # "-- version 1.2" antes do autor: pula
            resto = resto[1:]
        if resto:
            author = _autor(resto[0])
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


# varios cartuchos: o jogo abre outro cartucho com load("fase2.p8") / load("#id_do_bbs") ou le dados de outro arquivo com
# reload(destino, origem, tamanho, "dados.p8") / cstore(..., "arquivo"). Um cartucho guarda no maximo 32 KB; jogos maiores
# se dividem assim. Nao conta: obj:load(), obj.load() e jogo que tem a propria funcao "load".
_SEM_COMENT = re.compile(r"--\[(=*)\[.*?\]\1\]|--[^\n]*|//[^\n]*", re.S)
_LOAD_PROPRIO = re.compile(r"\bfunction\s+load\b|(?<![\w.:])load\s*=(?!=)")
_LOAD_CHAMA = re.compile(r"(?<![\w.:])load\s*\(\s*[^)\s]")
_ARQ_CHAMA = re.compile(r"(?<![\w.:])(?:reload|cstore)\s*\(")


def _args(code, i):
    """Quantos argumentos tem a chamada cujo "(" esta em code[i-1] (conta virgulas fora de parenteses e textos)."""
    n, nivel, q = 0, 0, ""
    for ch in code[i:i + 400]:
        if q:
            if ch == q:
                q = ""
            continue
        if ch in "\"'":
            q = ch
        elif ch in "([{":
            nivel += 1
        elif ch in ")]}":
            if nivel == 0:
                return n + 1
            nivel -= 1
        elif ch == "," and nivel == 0:
            n += 1
    return 0


def varios_cartuchos(code):
    code = _SEM_COMENT.sub(" ", code)
    if _LOAD_CHAMA.search(code) and not _LOAD_PROPRIO.search(code):
        return True
    return any(_args(code, m.end()) >= 4 for m in _ARQ_CHAMA.finditer(code))


def detect_tags(code):
    tags = [name for name, rx in TAG_RULES if rx.search(code)]
    if varios_cartuchos(code):
        tags.append("multi")
    return tags


def read_code(path):
    p = Path(path)
    if p.stat().st_size > MAX_FILE:
        raise CartError("arquivo grande demais")
    if p.name.lower().endswith(".png"):
        return code_from_rom(rom_from_png(p))
    return code_from_p8(p)


def _com_rotulo(t, a, rotulo):
    """O que faltou no codigo vem do texto do rotulo (pedido do Igor: 1o o nome de dentro do cartucho, depois o da imagem)."""
    linhas = [x for x in rotulo if re.search(r"[A-Za-z0-9]", x)]
    if not linhas:
        return t, a
    rt = _clean(linhas[0]) if len(linhas) == 2 else _clean(linhas[-1])
    ra = _autor(linhas[1]) if len(linhas) == 2 else ""
    if not t:
        return rt, a or ra
    if not a and ra and rt.lower() == t.lower():            # mesmo titulo no codigo e no rotulo: o autor do rotulo serve
        a = ra
    return t, a


# ---------------- tamanho do codigo em tokens (a conta que o editor do PICO-8 mostra embaixo, de 8192) ----------------
# Regras do PICO-8: comentario nao conta; nome, numero, texto e operador contam 1; nao contam  , . : ; :: ) ] }  "end" e
# "local"; menos/til colado num numero (-1) e 1 token so. Conta aproximada (pode errar por poucos tokens), serve para separar
# jogo de rascunho, desenho ou tweetcart.
_TOKEN_RE = re.compile(
    r"--\[(=*)\[.*?\]\1\]"                    # comentario longo
    r"|--[^\n]*"                              # comentario de linha
    r"|//[^\n]*"                              # comentario estilo C (o PICO-8 aceita)
    r"|\[(=*)\[.*?\]\2\]"                     # texto longo [[...]]
    r"|\"(?:\\.|[^\"\\\n])*\"?|'(?:\\.|[^'\\\n])*'?"   # texto
    r"|0[xX][0-9a-fA-F]*(?:\.[0-9a-fA-F]*)?|0[bB][01]*(?:\.[01]*)?|\d+\.?\d*(?:[eE][+-]?\d+)?|\.\d+"   # numero
    r"|[A-Za-z_\x80-\xff][A-Za-z0-9_\x80-\xff]*"   # nome
    r"|\.\.\.|\.\.=|\.\.|>>>=|>>>|<<>=|<<>|>><=|>><|>>=|<<=|\^\^=|\^\^|::|[=~!<>+\-*/\\%^&|]=|>>|<<|\S",
    re.S)
_FREE = {",", ".", ":", ";", "::", ")", "]", "}", "end", "local"}
_KEYWORDS = {"and", "or", "not", "return", "if", "then", "else", "elseif", "while", "do", "repeat", "until", "for", "in",
             "function", "local", "end"}


def count_tokens(code):
    n, prev, prev2 = 0, "", ""
    for m in _TOKEN_RE.finditer(code):
        t = m.group(0)
        if t.startswith("--") or t.startswith("//"):
            continue
        num = t[0].isdigit() or (t[0] == "." and len(t) > 1 and t[1].isdigit())
        # -1 e ~1 sao um token so, quando o menos e de sinal (depois de operador, "(" "," "=" ou palavra como return)
        if num and prev in ("-", "~") and prev2 not in ("valor", ")", "]", "}"):
            prev, prev2 = "valor", prev
            continue
        if t not in _FREE:
            n += 1
        word = t[0].isalnum() or t[0] == "_" or t[0] in "\"'[" or ord(t[0]) > 127
        kind = "valor" if (word and t not in _KEYWORDS) or num else t
        prev, prev2 = kind, prev
    return n


def read_meta(path):
    """(titulo, autor, tags, tokens). Levanta CartError se o arquivo for invalido."""
    p = Path(path)
    if p.name.lower().endswith(".png"):
        if p.stat().st_size > MAX_FILE:
            raise CartError("arquivo grande demais")
        px = _pixels(p)
        code = code_from_rom(rom_from_png(p, px))
        t, a = title_author(code)
        if not (t and a):
            t, a = _com_rotulo(t, a, label_text(p, px))
        return t, a, detect_tags(code), count_tokens(code)
    code = read_code(path)
    t, a = title_author(code)
    return t, a, detect_tags(code), count_tokens(code)


def read_full(path):
    """(titulo, autor, tags). Levanta CartError se o arquivo for invalido."""
    return read_meta(path)[:3]


def read_info(path):
    """Devolve (titulo, autor); ('', '') se nao achar. Levanta CartError se o arquivo for invalido."""
    t, a, _ = read_full(path)
    return t, a


# ---------------- audio: efeitos (sfx) e musica gravados no cartucho ----------------
SFX_BASE, MUSIC_BASE = 0x3200, 0x3100


def _sfx_from_rom(rom):
    out = []
    for i in range(64):
        b = SFX_BASE + i * 68
        notes = []
        for n in range(32):
            v = rom[b + 2 * n] | (rom[b + 2 * n + 1] << 8)
            notes.append([v & 63, (v >> 6) & 7, (v >> 9) & 7, (v >> 12) & 7, (v >> 15) & 1])
        out.append({"speed": rom[b + 65], "ls": rom[b + 66], "le": rom[b + 67], "notes": notes})
    return out


def _music_from_rom(rom):
    out = []
    for i in range(64):
        b = rom[MUSIC_BASE + i * 4: MUSIC_BASE + i * 4 + 4]
        flags = ((b[0] >> 7) & 1) | (((b[1] >> 7) & 1) << 1) | (((b[2] >> 7) & 1) << 2)
        out.append({"flags": flags, "ch": [-1 if (x & 0x40) else (x & 0x3f) for x in b]})
    return out


def _section(text, name):
    m = re.search(r"^__%s__[ \t]*\r?\n" % name, text, flags=re.M)
    if not m:
        return []
    rest = text[m.end():]
    nxt = re.search(r"^__[a-z0-9]+__[ \t]*$", rest, flags=re.M)
    return [l.strip() for l in (rest[:nxt.start()] if nxt else rest).splitlines() if l.strip()]


def _audio_from_p8(path):
    text = Path(path).read_bytes()[:MAX_FILE].decode("utf-8", "replace")
    sfx = [{"speed": 16, "ls": 0, "le": 0, "notes": [[0, 0, 0, 0, 0]] * 32} for _ in range(64)]
    for i, l in enumerate(_section(text, "sfx")[:64]):
        try:
            sp, ls, le = int(l[2:4], 16), int(l[4:6], 16), int(l[6:8], 16)
            notes = []
            for n in range(32):
                s = l[8 + 5 * n: 13 + 5 * n]
                w = int(s[2], 16)
                notes.append([int(s[0:2], 16) & 63, w & 7, int(s[3], 16) & 7, int(s[4], 16) & 7, 1 if w >= 8 else 0])
            sfx[i] = {"speed": sp, "ls": ls, "le": le, "notes": notes}
        except (ValueError, IndexError):
            continue
    music = [{"flags": 0, "ch": [-1, -1, -1, -1]} for _ in range(64)]
    for i, l in enumerate(_section(text, "music")[:64]):
        try:
            fl, chs = l.split()[:2]
            vals = [int(chs[2 * k: 2 * k + 2], 16) for k in range(4)]
            music[i] = {"flags": int(fl, 16) & 7, "ch": [-1 if (v & 0x40) else (v & 0x3f) for v in vals]}
        except (ValueError, IndexError):
            continue
    return sfx, music


TICK, RATE = 183, 22050          # o PICO-8 avanca as notas em passos de 183 amostras a 22050 Hz
MIN_SONG, MIN_LOOP = 10.0, 6.0   # musicas mais curtas que isso costumam ser jingles/efeitos: nao entram no mini-player


def _sfx_len(s):
    if s["le"] == 0 and s["ls"] > 0:
        return s["ls"], False
    return 32, s["le"] > s["ls"]


def _silent(audio, pat):
    return all(c < 0 or all(n[2] == 0 for n in audio["sfx"][c]["notes"]) for c in pat["ch"])


def _pattern_len(audio, pat):
    """Amostras do padrao: termina quando acaba o 1o canal (da esquerda) que nao fica em loop."""
    first = 0
    for c in pat["ch"]:
        if c < 0:
            continue
        s = audio["sfx"][c]
        n, loops = _sfx_len(s)
        ln = n * max(1, s["speed"]) * TICK
        if not first:
            first = ln
        if not loops:
            return ln
    return first


def song_from(audio, start, pats=None):
    """(segundos de uma passada, repete?) tocando a partir do padrao `start`, seguindo as marcas de loop e parada.
    pats: se vier um set, recebe os padroes que a musica toca."""
    music, i, total, seen = audio["music"], start, 0, (pats if pats is not None else set())
    while 0 <= i < 64:
        pat = music[i]
        if _silent(audio, pat):
            break
        if i in seen:
            return total / RATE, True
        seen.add(i)
        ln = _pattern_len(audio, pat)
        if ln <= 0:
            break
        total += ln
        if pat["flags"] & 4:
            break
        if pat["flags"] & 2:
            j = i
            while j > 0 and not (music[j]["flags"] & 1):
                j -= 1
            if j in seen:
                return total / RATE, True
            i = j
            continue
        i += 1
    return total / RATE, False


def songs(audio):
    """TODAS as musicas do cartucho que servem para o mini-player (pedido do Igor: so a mais longa cortava muitas boas).
    Lista de {'start', 'seconds', 'loops'}, da mais longa para a mais curta. Uma "musica" que e so um pedaco de outra
    (ex.: o trecho que repete depois da introducao) nao entra de novo."""
    music = audio["music"]
    starts = []
    for i in range(64):
        if _silent(audio, music[i]):
            continue
        if i == 0 or music[i]["flags"] & 1 or _silent(audio, music[i - 1]) or music[i - 1]["flags"] & 4:
            starts.append(i)
    cands = []
    for st in starts:
        pats = set()
        sec, loops = song_from(audio, st, pats)
        if sec >= MIN_SONG or (loops and sec >= MIN_LOOP):
            cands.append((sec, st, loops, pats))
    cands.sort(key=lambda c: (-c[0], c[1]))
    out, kept = [], []
    for sec, st, loops, pats in cands:
        if any(pats <= k for k in kept):
            continue
        kept.append(pats)
        out.append({"start": st, "seconds": round(sec, 2), "loops": loops})
    return out


def best_song(audio):
    """A musica mais longa do cartucho: {'start', 'seconds', 'loops'} ou None se nao houver nenhuma longa o bastante."""
    music = audio["music"]
    starts = set()
    for i in range(64):
        if _silent(audio, music[i]):
            continue
        if i == 0 or music[i]["flags"] & 1 or _silent(audio, music[i - 1]) or music[i - 1]["flags"] & 4:
            starts.add(i)
    best = None
    for st in sorted(starts):
        sec, loops = song_from(audio, st)
        ok = sec >= MIN_SONG or (loops and sec >= MIN_LOOP)
        if ok and (best is None or sec > best["seconds"] + 1e-6):
            best = {"start": st, "seconds": round(sec, 2), "loops": loops}
    return best


def has_music(audio):
    """Tem uma musica de verdade (longa o bastante) para o mini-player?"""
    return best_song(audio) is not None


def read_audio(path):
    """{'sfx': [64 x {speed, ls, le, notes: [[pitch, onda, volume, efeito, instrumento]...32]}], 'music': [64 x {flags, ch: [4]}]}.
    flags: 1 = inicio do loop, 2 = fim do loop (volta), 4 = para. ch = -1 e canal desligado."""
    p = Path(path)
    if p.stat().st_size > MAX_FILE:
        raise CartError("arquivo grande demais")
    if p.name.lower().endswith(".png"):
        rom = rom_from_png(p)
        if len(rom) < 0x4300:
            raise CartError("cartucho curto demais")
        return {"sfx": _sfx_from_rom(rom), "music": _music_from_rom(rom)}
    sfx, music = _audio_from_p8(p)
    return {"sfx": sfx, "music": music}
