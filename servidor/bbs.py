"""Lexaloffle BBS (Loja do PicoCluster): listas de cartuchos (Melhores / Novos / busca) e download.

Formato observado em 19/12/2026 (ver DIARIO-DE-TRABALHO.md):
- lista: https://www.lexaloffle.com/bbs/lister.php?use_hurl=1&cat=7&sub=2&page=N&mode=carts&orderby=featured|ts[&search=termo]
  -> HTML com  pdat=[ ['pid', tid, `titulo`, "/bbs/thumbs/pico8_<lid>.png", 256, 170.6, "criado", uid, "autor", "atualizado", ...,
     [tags], ...], ... ]   (30 por pagina). O id do cartucho (lid) sai do nome da miniatura.
- cartucho: https://carts.lexaloffle.com/<lid>.p8.png   (PNG 160x205)
- o player do PICO-8 pede cartuchos extras em  .../bbs/get_cart.php?cat=7&play_src=N&lid=<lid ou nome sem versao>
- antes disso, para load("#nome"), pergunta qual e a versao mais nova:  /bbs/cpost_lister3.php?nfo=1&version=000206bw&lid=<nome>
  -> texto "lid:intoruins_main-7\nmid:intoruins_main\ntitle:Into Ruins\nauthor:ericb\nts:2024-05-07 15:08:25\ncatsub:1792\n"
"""
import html
import os
import re
import threading
import time
import urllib.parse
import urllib.request

BBS = os.environ.get("PICO_BBS_SITE", "https://www.lexaloffle.com")      # trocados so nos testes de ponta a ponta
CARTS = os.environ.get("PICO_BBS_CARTS", "https://carts.lexaloffle.com")
UA = "Mozilla/5.0 (PicoCluster; +self-hosted)"
ORDERS = {"melhores": "featured", "novos": "ts"}
LID_RE = re.compile(r"^[a-z0-9_-]{1,80}$")
MAX_CART = 1024 * 1024

_cache, _lock = {}, threading.Lock()
ROW_RE = re.compile(
    r"\[\s*'(\d+)',\s*(\d+),\s*`((?:[^`\\]|\\.)*)`,\s*\"([^\"]*)\",\s*[\d.]+,\s*[\d.]+,\s*\"([^\"]*)\",\s*(\d+),\s*"
    r"\"((?:[^\"\\]|\\.)*)\",\s*\"([^\"]*)\"(.*?)\],\s*$", re.M)


def lid_from_thumb(thumb):
    m = re.search(r"/pico8_([a-z0-9_-]+)\.png$", thumb or "", re.I) or re.search(r"/pico(\d+)\.png$", thumb or "")
    return m.group(1).lower() if m else ""   # cartuchos antigos tem id numerico: /bbs/thumbs/pico15133.png -> 15133


def base_lid(lid):
    """'intoruins_main-5' -> 'intoruins_main' (o numero final e a versao)."""
    return re.sub(r"-\d+$", "", (lid or "").lower())


def parse_lister(text):
    i = text.find("pdat=[")
    if i < 0:
        return []
    block = text[i:]
    end = block.find("</script>")
    block = block[: end if end > 0 else len(block)]
    out = []
    for m in ROW_RE.finditer(block):
        pid, tid, title, thumb, created, _uid, author, updated, rest = m.groups()
        lid = lid_from_thumb(thumb)
        if not lid:
            continue
        tm = re.search(r"\[((?:\s*\"[^\"]*\"\s*,?)*)\]", rest)
        tags = re.findall(r"\"([^\"]*)\"", tm.group(1)) if tm else []
        out.append({"pid": pid, "tid": int(tid), "lid": lid, "title": html.unescape(title.replace("\\`", "`")).strip(),
                    "author": html.unescape(author).strip(), "thumb": BBS + thumb, "created": created[:10], "updated": updated[:10],
                    "tags": [html.unescape(t) for t in tags][:6], "url": BBS + "/bbs/?tid=" + tid})
    return out


def _get(url, timeout=20, limit=4 * 1024 * 1024):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise ValueError("resposta grande demais")
    return data


def list_carts(kind="melhores", page=1, search="", fetch=None, ttl=600):
    """Itens de uma pagina da Loja. `fetch(url) -> bytes` pode ser trocado nos testes."""
    order = ORDERS.get(kind, "featured")
    q = {"use_hurl": 1, "cat": 7, "sub": 2, "page": max(1, min(int(page), 50)), "mode": "carts", "orderby": order}
    if search:
        q["search"] = search[:60]
    url = BBS + "/bbs/lister.php?" + urllib.parse.urlencode(q)
    now = time.time()
    with _lock:
        hit = _cache.get(url)
        if hit and now - hit[0] < ttl:
            return hit[1]
    items = parse_lister((fetch or _get)(url).decode("utf-8", "replace"))
    with _lock:
        _cache[url] = (now, items)
        if len(_cache) > 200:
            _cache.pop(next(iter(_cache)))
    return items


def known_item(lid):
    """Item (titulo, autor...) de uma lista ja vista recentemente, se houver."""
    with _lock:
        for _t, items in _cache.values():
            for it in items:
                if it["lid"] == lid:
                    return it
    return None


def download_cart(lid, fetch=None):
    """Bytes do .p8.png. Com versao (ex. 'celeste-1') baixa direto; sem versao usa o get_cart.php (pega a mais nova)."""
    lid = (lid or "").lower()
    if not LID_RE.match(lid):
        raise ValueError("id de cartucho invalido")
    f = fetch or (lambda u: _get(u, limit=MAX_CART))
    if re.search(r"-\d+$", lid):
        return f(CARTS + "/" + lid + ".p8.png")
    return f(BBS + "/bbs/get_cart.php?cat=7&play_src=0&lid=" + urllib.parse.quote(lid))


def parse_nfo(text):
    """'chave:valor' por linha -> dict. So aceita se tiver um lid valido."""
    out = {}
    for line in (text or "").splitlines():
        k, sep, v = line.partition(":")
        if sep and k.strip() in ("lid", "mid", "title", "author", "ts", "catsub"):
            out[k.strip()] = v.strip()
    if not LID_RE.match(out.get("lid", "").lower()):
        return None
    out["lid"] = out["lid"].lower()
    return out


def make_nfo(d):
    return "".join("%s:%s\n" % (k, str(d.get(k, "")).replace("\n", " ")) for k in ("lid", "mid", "title", "author", "ts", "catsub"))


def fetch_nfo(lid, fetch=None):
    """Pergunta a Lexaloffle qual e a versao mais nova de um cartucho (o mesmo pedido que o player faz)."""
    lid = (lid or "").lower()
    if not LID_RE.match(lid):
        raise ValueError("id de cartucho invalido")
    url = BBS + "/bbs/cpost_lister3.php?nfo=1&version=000206bw&lid=" + urllib.parse.quote(lid)
    d = parse_nfo((fetch or (lambda u: _get(u, limit=64 * 1024)))(url).decode("utf-8", "replace"))
    if d is None:
        raise ValueError("resposta sem lid")
    return d
