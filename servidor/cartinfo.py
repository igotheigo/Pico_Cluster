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


def song_from(audio, start):
    """(segundos de uma passada, repete?) tocando a partir do padrao `start`, seguindo as marcas de loop e parada."""
    music, i, total, seen = audio["music"], start, 0, set()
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
