"""Leitor das listas da Lexaloffle (HTML sintetico no mesmo formato da pagina real)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import bbs  # noqa: E402


def lister_html(rows):
    body = ",\n\t\t".join(rows)
    return "<html><script id=cart_data_script>\n\t\tp_sub = 2;\n\t\tpdat=[\n\t" + body + ",\n\t\t];\n</script></html>"


def row(pid, tid, title, thumb, author, tags="[]"):
    return ("['%s', %d, `%s`,\"%s\",256,170.66666666667,\"2026-12-01 14:30:23\",110720,\"%s\",\"2026-12-17 17:28:04\",0,\"\",67,26,0,7,2,'0',%s,2,276,7,`x`,``]"
            % (pid, tid, title, thumb, author, tags))


SAMPLE = lister_html([
    row("200153", 160852, "Prism Planet", "/bbs/thumbs/pico8_prism_planet-12.png", "noelcody"),
    row("200149", 160850, "Jogo &amp; Cia", "/bbs/thumbs/pico8_jogo_cia-3.png", "ana", '["christmas","advent",]'),
    row("11722", 2145, "Celeste", "/bbs/thumbs/pico15133.png", "noel"),
    row("1", 1, "Sem miniatura", "/gfx/nada.png", "x"),
])


def test_parse_lister():
    it = bbs.parse_lister(SAMPLE)
    assert [x["lid"] for x in it] == ["prism_planet-12", "jogo_cia-3", "15133"]
    assert it[1]["title"] == "Jogo & Cia" and it[1]["tags"] == ["christmas", "advent"] and it[1]["author"] == "ana"
    assert it[0]["thumb"] == "https://www.lexaloffle.com/bbs/thumbs/pico8_prism_planet-12.png"
    assert it[0]["url"] == "https://www.lexaloffle.com/bbs/?tid=160852" and it[0]["created"] == "2026-12-01"
    assert bbs.parse_lister("<html>sem lista</html>") == []


@pytest.mark.parametrize("lid,base", [("intoruins_main-5", "intoruins_main"), ("celeste", "celeste"), ("15133", "15133"), ("a-b-2", "a-b")])
def test_base_lid(lid, base):
    assert bbs.base_lid(lid) == base


def test_list_carts_urls_and_cache():
    seen = []

    def fake(url):
        seen.append(url)
        return SAMPLE.encode()
    bbs._cache.clear()
    a = bbs.list_carts("novos", 2, "pico racer", fetch=fake)
    b = bbs.list_carts("novos", 2, "pico racer", fetch=fake)        # do cache
    assert a == b and len(seen) == 1
    assert "orderby=ts" in seen[0] and "page=2" in seen[0] and "search=pico+racer" in seen[0]
    bbs.list_carts("melhores", 1, "", fetch=fake)
    assert "orderby=featured" in seen[-1] and "search" not in seen[-1]


def test_download_urls():
    seen = []
    bbs.download_cart("celeste-1", fetch=lambda u: seen.append(u) or b"x")
    bbs.download_cart("intoruins_main", fetch=lambda u: seen.append(u) or b"x")
    bbs.download_cart("15133", fetch=lambda u: seen.append(u) or b"x")
    assert seen == ["https://carts.lexaloffle.com/celeste-1.p8.png",
                    "https://www.lexaloffle.com/bbs/get_cart.php?cat=7&play_src=0&lid=intoruins_main",
                    "https://www.lexaloffle.com/bbs/get_cart.php?cat=7&play_src=0&lid=15133"]
    with pytest.raises(ValueError):
        bbs.download_cart("../etc/passwd", fetch=lambda u: b"")


def test_nfo_parse_and_make():
    t = "lid:intoruins_main-7\nmid:intoruins_main\ntitle:Into Ruins\nauthor:ericb\nts:2024-05-07 15:08:25\ncatsub:1792\n"
    d = bbs.parse_nfo(t)
    assert d["lid"] == "intoruins_main-7" and d["title"] == "Into Ruins"
    assert bbs.make_nfo(d) == t
    assert bbs.parse_nfo("lid:../x\n") is None and bbs.parse_nfo("<html>erro</html>") is None
    seen = []
    assert bbs.fetch_nfo("intoruins_main", fetch=lambda u: seen.append(u) or t.encode())["lid"] == "intoruins_main-7"
    assert seen == ["https://www.lexaloffle.com/bbs/cpost_lister3.php?nfo=1&version=000206bw&lid=intoruins_main"]
    with pytest.raises(ValueError):
        bbs.fetch_nfo("x", fetch=lambda u: b"<html>nada</html>")
