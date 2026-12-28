import base64
from datetime import datetime
import hashlib
import json
import os
import stat
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import create_app  # noqa: E402
import bbs as _bbs_mod  # noqa: E402


def _sem_internet(url):
    raise IOError("testes nao acessam a Lexaloffle de verdade")


_bbs_mod._get = _sem_internet      # nenhum teste fala com o site real (o ranking "Melhores" busca sozinho em segundo plano)

H = {"X-PC": "1"}


@pytest.fixture()
def env(tmp_path):
    carts = tmp_path / "carts"
    (carts / "sub").mkdir(parents=True)
    (carts / "driftmania-5.p8.png").write_bytes(b"\x89PNG-fake-1")
    (carts / "sub" / "copia.p8.png").write_bytes(b"\x89PNG-fake-1")  # mesmo conteudo: nao duplica
    (carts / "Celeste_Classic.p8").write_text("pico-8 cartridge\n")
    (carts / "1234567.p8").write_text("pico-8 cartridge\nversion 42\n__lua__\n-- pico racer\n-- by zep\nprint(1)\n")
    pbin = tmp_path / "bin"
    pbin.mkdir()
    exe = pbin / "pico8"
    exe.write_text('#!/bin/bash\nif [ "$FAKE_FAIL" = 1 ]; then echo boom; exit 1; fi\n'
                   'for a in "$@"; do [ "$a" = "-export" ] && X=1; done\n'
                   'if [ -n "$X" ]; then echo \'<html><script src="game.js"></script></html>\' > "$PWD/game.html"; echo js > "$PWD/game.js"; fi\n')
    exe.chmod(exe.stat().st_mode | stat.S_IEXEC)
    (pbin / "pico8.dat").write_text("dat")
    app = create_app({"DATA": str(tmp_path / "data"), "CARTS": str(carts), "BIN": str(pbin), "TESTING": True})
    return app, app.test_client(), tmp_path


def setup_admin(c):
    r = c.post("/api/setup", json={"username": "igor", "password": "segredo1"}, headers=H)
    assert r.status_code == 200
    return r


def login(app, name, pw):
    c = app.test_client()
    r = c.post("/api/login", json={"username": name, "password": pw}, headers=H)
    return c, r


def gid(c):
    return c.get("/api/games").get_json()["games"][0]["id"]


def test_csrf_header_required(env):
    app, c, _ = env
    assert c.post("/api/setup", json={"username": "igor", "password": "segredo1"}).status_code == 403


def test_first_access_creates_admin_once(env):
    app, c, _ = env
    assert c.get("/api/state").get_json()["setup_needed"] is True
    setup_admin(c)
    s = c.get("/api/state").get_json()
    assert s["setup_needed"] is False and s["user"]["is_admin"] is True
    assert c.post("/api/setup", json={"username": "x" * 5, "password": "segredo1"}, headers=H).status_code == 403


def test_weak_password_and_bad_username(env):
    app, c, _ = env
    assert c.post("/api/setup", json={"username": "igor", "password": "123"}, headers=H).status_code == 400
    assert c.post("/api/setup", json={"username": "a b", "password": "segredo1"}, headers=H).status_code == 400


def test_login_logout_and_wrong_password(env):
    app, c, _ = env
    setup_admin(c)
    c.post("/api/logout", headers=H)
    assert c.get("/api/games").status_code == 401
    assert login(app, "igor", "errada")[1].status_code == 401
    c2, r = login(app, "IGOR", "segredo1")
    assert r.status_code == 200 and c2.get("/api/games").status_code == 200


def test_login_lockout_after_5_failures(env):
    app, c, _ = env
    setup_admin(c)
    for _ in range(5):
        login(app, "igor", "errada")
    assert login(app, "igor", "segredo1")[1].status_code == 403


def test_admin_user_management(env):
    app, c, _ = env
    setup_admin(c)
    r = c.post("/api/admin/users", json={"username": "ana", "password": "senha123"}, headers=H)
    assert r.status_code == 200
    uid = r.get_json()["id"]
    assert c.post("/api/admin/users", json={"username": "ana", "password": "senha123"}, headers=H).status_code == 409
    ana, _ = login(app, "ana", "senha123")
    assert ana.get("/api/admin/users").status_code == 403
    assert c.patch("/api/admin/users/%d" % uid, json={"active": False}, headers=H).status_code == 200
    assert login(app, "ana", "senha123")[1].status_code == 403
    assert c.patch("/api/admin/users/%d" % uid, json={"active": True, "password": "novasenha"}, headers=H).status_code == 200
    assert login(app, "ana", "novasenha")[1].status_code == 200


def test_inactivated_user_session_dies(env):
    app, c, _ = env
    setup_admin(c)
    uid = c.post("/api/admin/users", json={"username": "ana", "password": "senha123"}, headers=H).get_json()["id"]
    ana, _ = login(app, "ana", "senha123")
    c.patch("/api/admin/users/%d" % uid, json={"active": False}, headers=H)
    assert ana.get("/api/games").status_code == 401


def test_cannot_remove_last_admin(env):
    app, c, _ = env
    setup_admin(c)
    me = c.get("/api/state").get_json()["user"]["id"]
    assert c.patch("/api/admin/users/%d" % me, json={"active": False}, headers=H).status_code == 409
    assert c.patch("/api/admin/users/%d" % me, json={"is_admin": False}, headers=H).status_code == 409


def test_open_signup_toggle(env):
    app, c, _ = env
    setup_admin(c)
    anon = app.test_client()
    assert anon.post("/api/signup", json={"username": "visita", "password": "senha123"}, headers=H).status_code == 403
    c.put("/api/admin/settings", json={"signup_open": True}, headers=H)
    assert anon.post("/api/signup", json={"username": "visita", "password": "senha123"}, headers=H).status_code == 200
    assert anon.get("/api/admin/users").status_code == 403


def test_change_password(env):
    app, c, _ = env
    setup_admin(c)
    assert c.post("/api/me/password", json={"old": "x", "new": "novasenha"}, headers=H).status_code == 401
    assert c.post("/api/me/password", json={"old": "segredo1", "new": "novasenha"}, headers=H).status_code == 200
    assert login(app, "igor", "novasenha")[1].status_code == 200


def test_library_scan_dedup_and_titles(env):
    app, c, _ = env
    setup_admin(c)
    games = c.get("/api/games").get_json()["games"]
    assert len(games) == 3  # a copia identica nao entra
    assert {g["title"] for g in games} == {"Driftmania 5", "Celeste Classic", "Pico Racer"}
    assert {g["author"] for g in games if g["title"] == "Pico Racer"} == {"Zep"}


def test_scan_marks_missing(env):
    app, c, tmp = env
    setup_admin(c)
    (tmp / "carts" / "Celeste_Classic.p8").unlink()
    assert c.post("/api/admin/scan", headers=H).get_json()["ok"]
    assert len(c.get("/api/games").get_json()["games"]) == 2


def test_cover_png_and_placeholder(env):
    app, c, _ = env
    setup_admin(c)
    for g in c.get("/api/games").get_json()["games"]:
        r = c.get("/api/games/%s/cover" % g["id"])
        assert r.status_code == 200
        assert r.mimetype in ("image/png", "image/svg+xml")


def test_favorite_status_and_isolation_between_users(env):
    app, c, _ = env
    setup_admin(c)
    g = gid(c)
    c.post("/api/admin/users", json={"username": "ana", "password": "senha123"}, headers=H)
    assert c.put("/api/games/%s/state" % g, json={"favorite": True, "status": "concluido", "notes": "fase 3"}, headers=H).status_code == 200
    assert c.put("/api/games/%s/state" % g, json={"status": "invalido"}, headers=H).status_code == 400
    mine = [x for x in c.get("/api/games").get_json()["games"] if x["id"] == g][0]
    assert mine["favorite"] and mine["status"] == "concluido" and mine["notes"] == "fase 3"
    ana, _ = login(app, "ana", "senha123")
    hers = [x for x in ana.get("/api/games").get_json()["games"] if x["id"] == g][0]
    assert not hers["favorite"] and hers["status"] == ""


def test_playtime_and_lobby(env):
    app, c, _ = env
    setup_admin(c)
    g = gid(c)
    c.post("/api/games/%s/playtime" % g, json={"seconds": 30}, headers=H)
    c.post("/api/games/%s/playtime" % g, json={"seconds": 99999}, headers=H)  # limitado a 600
    L = c.get("/api/lobby").get_json()
    assert L["stats"]["total"] == 630 and L["stats"]["today"] == 630
    assert L["playing"][0]["id"] == g and L["daily_pick"] is not None


def _abre_leve(r):
    """O que a pagina da TV faz com a lista enxuta (casca.js, montaLeve)."""
    out = []
    for i, t, a, sha, tags, kind, man, add in r["jogos"]:
        m = r["meus"].get(i, [0, "", 0, 0, "", ""])
        out.append({"id": i, "title": t, "author": a, "manual": bool(man), "kind": kind, "tags": tags.split(",") if tags else [], "v": sha or i, "compat": r["compat"].get(i, {}),
                    "favorite": bool(m[0]), "status": m[1], "seconds": m[2], "last_played": m[3], "notes": m[4], "core": m[5] or "nativo", "added_at": add, "top": r["ranks"].get(i)})
    return out


def test_lista_enxuta_e_lobby_da_tv(env):
    app, c, _ = env
    setup_admin(c)
    jogos = c.get("/api/games").get_json()["games"]
    g, g2 = jogos[0]["id"], jogos[1]["id"]
    c.put("/api/games/%s/state" % g, json={"favorite": True, "status": "concluido", "notes": "fase 3", "core": "fake08"}, headers=H)
    c.post("/api/games/%s/playtime" % g2, json={"seconds": 90}, headers=H)
    c.put("/api/games/%s/compat" % g, json={"core": "fake08", "level": "falhas", "note": "som"}, headers=H)
    leve, cheia = c.get("/api/games?leve=1").get_json(), c.get("/api/games").get_json()
    assert _abre_leve(leve) == cheia["games"] and leve["top"] == cheia["top"]        # os MESMOS jogos, na mesma ordem
    assert any(x["compat"] for x in cheia["games"]) and any(x["core"] == "fake08" for x in cheia["games"])
    normal, tv = c.get("/api/lobby").get_json(), c.get("/api/lobby?tv=1").get_json()
    assert "az" not in normal and "meus" not in normal                                # celular e PC: igual a antes
    assert [x["id"] for x in tv["favoritos"]] == [g] and tv["favoritos"][0]["compat"]["fake08"]["level"] == "falhas"
    assert tv["jogos"] == len(jogos) and len(tv["az"]) == min(30, len(jogos))
    assert tv["marca"] == leve["marca"] and tv["meus"] == leve["meus"]
    assert {k: v for k, v in tv["stats"].items() if k != "top"} == {k: v for k, v in normal["stats"].items() if k != "top"}
    c.put("/api/games/%s/state" % g2, json={"favorite": True}, headers=H)             # favoritar nao faz a TV baixar a lista de novo
    assert c.get("/api/lobby?tv=1").get_json()["marca"] == leve["marca"]
    c.patch("/api/admin/games/%s" % g, json={"title": "Outro Nome"}, headers=H)       # renomear faz
    assert c.get("/api/lobby?tv=1").get_json()["marca"] != leve["marca"]
    c.post("/api/admin/users", json={"username": "ana", "password": "senha123"}, headers=H)
    ana, _ = login(app, "ana", "senha123")
    la = ana.get("/api/lobby?tv=1").get_json()
    assert la["favoritos"] == [] and la["meus"] == {}                                 # nada do outro usuario
    assert app.test_client().get("/api/games?leve=1").status_code == 401 and app.test_client().get("/api/lobby?tv=1").status_code == 401


def test_paginas_da_tv(env):
    app, c, tmp = env
    setup_admin(c)
    nomes = ["Água Viva", "agua 2", "1942 b", "[beta]", "Zebra", "bola", "Élan", "casa", "dado"]
    for i in range(9):
        (tmp / "carts" / ("pag%d.p8" % i)).write_text("pico-8 cartridge\nversion 42\n__lua__\n-- paginado %d\n-- by x\nx=%d\n" % (i, i))
    c.post("/api/admin/scan", headers=H)
    for j in c.get("/api/games").get_json()["games"]:
        if j["title"].lower().startswith("paginado"):
            c.patch("/api/admin/games/" + j["id"], json={"title": nomes[int(j["title"][-1])], "author": "Zé"}, headers=H)
    pega = lambda q="": c.get("/api/tv/jogos" + q).get_json()      # noqa: E731
    tudo = pega("?n=200")
    n = len(c.get("/api/games").get_json()["games"])
    assert tudo["total"] == n == len(tudo["jogos"])
    t = [j["title"] for j in tudo["jogos"]]
    assert t.index("[beta]") < t.index("1942 b") < t.index("agua 2") < t.index("Água Viva") < t.index("bola") < t.index("Élan") < t.index("Zebra")
    assert tudo["indice"]["#"] == 0 and t[tudo["indice"]["Z"]] == "Zebra" and tudo["indice"]["A"] <= t.index("agua 2")
    p = [pega("?de=%d&n=4" % d) for d in range(0, n, 4)]
    assert [j["title"] for x in p for j in x["jogos"]] == t and "indice" not in p[1]      # as paginas juntas dao a lista
    assert [j["title"] for j in pega("?q=AGUA")["jogos"]] == ["agua 2", "Água Viva"] and pega("?q=z%C3%A9")["total"] == 10 and pega("?q=nada_disso")["total"] == 0
    g = [j for j in tudo["jogos"] if j["title"] == "bola"][0]["id"]
    c.put("/api/games/%s/state" % g, json={"favorite": True, "status": "quero_jogar"}, headers=H)
    c.put("/api/games/%s/compat" % g, json={"core": "fake08", "level": "perfeito", "note": ""}, headers=H)
    cid = c.post("/api/collections", json={"name": "Minha"}, headers=H).get_json()["id"]
    assert c.get("/api/tv/colecoes").get_json()["colecoes"] == [{"id": cid, "nome": "Minha", "jogos": 0, "ids": [], "capa": None}]
    c.put("/api/collections/%s/games/%s" % (cid, g), headers=H)
    for f in ("fav", "st:quero_jogar", "cmp:perfeito", "col:%s" % cid):
        r = pega("?f=" + f)
        assert [j["id"] for j in r["jogos"]] == [g] and r["jogos"][0]["favorite"] is True, f
    k = c.get("/api/tv/colecoes").get_json()["colecoes"][0]
    assert k["jogos"] == 1 and k["ids"] == [g] and k["capa"]["id"] == g
    assert c.get("/api/tv/jogos?f=xis").status_code == 400 and c.get("/api/tv/jogos?de=a").status_code == 400
    c.post("/api/admin/users", json={"username": "ana", "password": "senha123"}, headers=H)
    ana, _ = login(app, "ana", "senha123")
    assert ana.get("/api/tv/jogos?f=fav").get_json()["total"] == 0 and ana.get("/api/tv/jogos?f=col:%s" % cid).get_json()["total"] == 0 and ana.get("/api/tv/colecoes").get_json()["colecoes"] == []
    anon = app.test_client()
    assert anon.get("/api/tv/jogos").status_code == 401 and anon.get("/api/tv/colecoes").status_code == 401


def test_ordem_az():
    from pc.jogos import ordem_az
    t = ["zebra", "Água", "agua 2", "1942", "Banana", "[demo]", "ábaco", "", None, "élan", "Eco"]
    assert sorted(t, key=ordem_az) == ["", None, "[demo]", "1942", "ábaco", "Água", "agua 2", "Banana", "Eco", "élan", "zebra"]


def test_export_and_frame_path(env):
    app, c, _ = env
    setup_admin(c)
    g = gid(c)
    assert c.get("/frame/game.html?g=" + g).status_code == 404
    assert c.post("/api/games/%s/export" % g, headers=H).status_code == 200
    r = c.get("/frame/game.html?g=" + g)
    body = r.get_data(as_text=True)
    assert r.status_code == 200 and ("/frame/game.js?g=" + g) in body
    assert 'id="pc-frame"' in body and body.index('id="pc-frame"') < body.index("<script")
    assert c.get("/frame/game.js?g=" + g).status_code == 200
    anon = app.test_client()
    assert anon.get("/frame/game.html?g=" + g).status_code == 401


def test_modo_leve_em_webassembly(env):
    """TV: exporta com -w (parametro numa palavra so), numa pasta a parte; sem .wasm volta para a exportacao normal e nao tenta de novo."""
    app, c, tmp = env
    setup_admin(c)
    g = gid(c)
    exe, log = tmp / "bin" / "pico8", tmp / "args.log"
    def finge(leve):
        exe.write_text('#!/bin/bash\nA="${@: -1}"\necho "$A" >> %s\nT=normal\ncase "$A" in "-w "*) [ %d = 1 ] || { echo "erro x"; exit 0; }; T=leve; A="${A#-w }"; printf WASM > "${A%%.html}.wasm";; esac\n'
                       'echo \'<html><head></head><script src="game.js"></script></html>\' > "$A"; echo "js $T" > "${A%%.html}.js"\n' % (log, leve))
    finge(1)
    assert c.get("/frame/game.wasm?g=" + g).status_code == 404
    assert c.post("/api/games/%s/export?w=1" % g, headers=H).get_json() == {"ok": True, "wasm": True}
    assert log.read_text() == "-w game.html\n"
    assert c.get("/api/games/%s" % g).get_json()["exported"] is False            # a normal (celular e PC) continua separada
    h = c.get("/frame/game.html?w=1&g=" + g).get_data(as_text=True)
    assert '/frame/game.js?g=%s&w=1"' % g in h and "/frame/game.wasm?g=" + g in h and 'id="pc-wasm"' in h
    assert c.get("/frame/game.js?w=1&g=" + g).get_data(as_text=True).strip() == "js leve"
    r = c.get("/frame/game.wasm?g=" + g)
    assert r.data == b"WASM" and r.mimetype == "application/wasm"
    assert app.test_client().get("/frame/game.wasm?g=" + g).status_code == 401
    assert c.post("/api/games/%s/export" % g, headers=H).get_json() == {"ok": True, "wasm": False}
    h = c.get("/frame/game.html?g=" + g).get_data(as_text=True)
    assert "pc-wasm" not in h and "&w=1" not in h and c.get("/frame/game.js?g=" + g).get_data(as_text=True).strip() == "js normal"
    # outro jogo, PICO-8 que nao gera o .wasm: abre pelo normal, e a tentativa nao se repete
    finge(0); log.write_text("")
    g2 = [x["id"] for x in c.get("/api/games").get_json()["games"] if x["id"] != g][0]
    for _ in range(2):
        assert c.post("/api/games/%s/export?w=1" % g2, headers=H).get_json() == {"ok": True, "wasm": False}
    assert log.read_text().count("-w ") == 2 and log.read_text().count("\ngame.html") + log.read_text().startswith("game.html") == 1   # 2 jeitos de chamar, uma vez so
    assert "pc-wasm" not in c.get("/frame/game.html?w=1&g=" + g2).get_data(as_text=True)


def test_export_failure_reports_error(env, monkeypatch):
    app, c, _ = env
    setup_admin(c)
    monkeypatch.setenv("FAKE_FAIL", "1")
    r = c.post("/api/games/%s/export" % gid(c), headers=H)
    assert r.status_code == 500 and "falhou" in r.get_json()["error"]


def test_export_without_binary(env):
    app, c, tmp = env
    setup_admin(c)
    (tmp / "bin" / "pico8").unlink()
    r = c.post("/api/games/%s/export" % gid(c), headers=H)
    assert r.status_code == 500 and "nao encontrado" in r.get_json()["error"]


def save_body(text, base=0, force=False):
    return {"db": "/user_data", "base_updated_at": base, "force": force,
            "files": [{"path": "/user_data/cdata/a.p8d", "mode": 33206, "timestamp": 1, "b64": base64.b64encode(text.encode()).decode()}]}


def test_save_roundtrip_per_user(env):
    app, c, _ = env
    setup_admin(c)
    g = gid(c)
    assert c.get("/api/games/%s/save" % g).get_json() == {"exists": False}
    r = c.put("/api/games/%s/save" % g, json=save_body("um"), headers=H)
    assert r.status_code == 200
    got = c.get("/api/games/%s/save" % g).get_json()
    assert got["exists"] and got["db"] == "/user_data" and got["files"][0]["path"].endswith("a.p8d")
    c.post("/api/admin/users", json={"username": "ana", "password": "senha123"}, headers=H)
    ana, _ = login(app, "ana", "senha123")
    assert ana.get("/api/games/%s/save" % g).get_json() == {"exists": False}


def test_save_conflict_and_force(env):
    app, c, _ = env
    setup_admin(c)
    g = gid(c)
    t1 = c.put("/api/games/%s/save" % g, json=save_body("um"), headers=H).get_json()["updated_at"]
    r = c.put("/api/games/%s/save" % g, json=save_body("dois", base=0), headers=H)  # cliente desatualizado
    assert r.status_code == 409 and r.get_json()["server_updated_at"] == t1
    assert c.put("/api/games/%s/save" % g, json=save_body("dois", base=t1), headers=H).status_code == 200
    assert c.put("/api/games/%s/save" % g, json=save_body("tres", base=0, force=True), headers=H).status_code == 200


def test_save_backups_limited_and_restore(env):
    app, c, _ = env
    setup_admin(c)
    g = gid(c)
    base = 0
    for i in range(8):
        base = c.put("/api/games/%s/save" % g, json=save_body("v%d" % i, base=base), headers=H).get_json()["updated_at"]
    bk = c.get("/api/games/%s/save/backups" % g).get_json()["backups"]
    assert len(bk) == 5
    assert c.post("/api/games/%s/save/restore/%d" % (g, bk[-1]["id"]), headers=H).status_code == 200
    got = c.get("/api/games/%s/save" % g).get_json()
    assert base64.b64decode(got["files"][0]["b64"]).decode() == "v2"  # o mais antigo guardado


def test_save_rejects_garbage_and_huge(env):
    app, c, _ = env
    setup_admin(c)
    g = gid(c)
    assert c.put("/api/games/%s/save" % g, json={"files": "x"}, headers=H).status_code == 400
    huge = save_body("x" * (5 * 1024 * 1024))
    assert c.put("/api/games/%s/save" % g, json=huge, headers=H).status_code in (413,)


def test_saves_zip_export(env):
    import io, zipfile
    app, c, _ = env
    setup_admin(c)
    g = gid(c)
    c.put("/api/games/%s/save" % g, json=save_body("conteudo"), headers=H)
    r = c.get("/api/me/saves.zip")
    z = zipfile.ZipFile(io.BytesIO(r.data))
    assert any(z.read(n) == b"conteudo" for n in z.namelist())


def test_prefs(env):
    app, c, _ = env
    setup_admin(c)
    assert c.put("/api/me/prefs", json={"theme": "picocluster", "library_size": "G", "reduce_motion": True}, headers=H).status_code == 200
    assert c.get("/api/me/prefs").get_json()["theme"] == "picocluster"
    assert c.put("/api/me/prefs", json={"theme": "rosa"}, headers=H).status_code == 400
    assert c.get("/api/state").get_json()["pico8_version"] is None          # sem VERSAO.txt: so "PICO-8"
    (Path(app.config["BIN"]) / "VERSAO.txt").write_text("0.2.5g\n")
    assert c.get("/api/state").get_json()["pico8_version"] == "0.2.5g"
    assert c.get("/api/admin/status").get_json()["pico8_version"] == "0.2.5g"
    (Path(app.config["BIN"]) / "VERSAO.txt").write_text("<b>x</b>")      # lixo nao vai para a tela
    assert c.get("/api/state").get_json()["pico8_version"] is None
    for t in ("aurora", "1996"):   # temas novos
        assert c.put("/api/me/prefs", json={"theme": t}, headers=H).status_code == 200 and c.get("/api/me/prefs").get_json()["theme"] == t


def test_admin_status_and_clear_cache(env):
    app, c, _ = env
    setup_admin(c)
    g = gid(c)
    c.post("/api/games/%s/export" % g, headers=H)
    s = c.get("/api/admin/status").get_json()
    assert s["pico8"] and s["pico8_dat"] and s["exports"] == 1
    c.post("/api/admin/clear-cache", headers=H)
    assert c.get("/api/admin/status").get_json()["exports"] == 0


def test_non_admin_cannot_create_or_edit_users(env):
    app, c, _ = env
    setup_admin(c)
    c.post("/api/admin/users", json={"username": "ana", "password": "senha123"}, headers=H)
    ana, _ = login(app, "ana", "senha123")
    assert ana.post("/api/admin/users", json={"username": "bob", "password": "senha123"}, headers=H).status_code == 403
    assert ana.patch("/api/admin/users/1", json={"active": False}, headers=H).status_code == 403
    assert ana.put("/api/admin/settings", json={"signup_open": True}, headers=H).status_code == 403
    assert ana.post("/api/admin/scan", headers=H).status_code == 403
    assert ana.post("/api/admin/clear-cache", headers=H).status_code == 403


def test_duplicate_keeps_first_path(env):
    app, c, _ = env
    setup_admin(c)
    g = [x for x in c.get("/api/games").get_json()["games"] if x["title"] == "Driftmania 5"][0]["id"]
    r = c.get("/api/games/%s/download" % g)
    assert "driftmania-5.p8.png" in r.headers["Content-Disposition"]


def test_export_passes_accept_future(env, tmp_path):
    app, c, tmp = env
    setup_admin(c)
    exe = tmp / "bin" / "pico8"
    exe.write_text('#!/bin/bash\necho "$@" > "%s/args"\nfor a in "$@"; do [ "$a" = "-export" ] && X=1; done\n'
                   '[ -n "$X" ] && { echo x > "$PWD/game.html"; echo y > "$PWD/game.js"; }\nexit 0\n' % tmp)
    assert c.post("/api/games/%s/export" % gid(c), headers=H).status_code == 200
    assert "-accept_future 1" in (tmp / "args").read_text()


def test_future_version_friendly_message(env):
    app, c, tmp = env
    setup_admin(c)
    (tmp / "bin" / "pico8").write_text('#!/bin/bash\necho "RUNNING: /x/cart.p8.png future version: 42 could not load"\n')
    r = c.post("/api/games/%s/export" % gid(c), headers=H)
    assert r.status_code == 500 and "versao mais nova do PICO-8" in r.get_json()["error"]


def test_frame_css_goes_inside_head(env):
    app, c, tmp = env
    setup_admin(c)
    (tmp / "bin" / "pico8").write_text('#!/bin/bash\nfor a in "$@"; do [ "$a" = "-export" ] && X=1; done\n'
                                       '[ -n "$X" ] && { echo \'<html><head><title>t</title></head><body><script src="game.js"></script></body></html>\' > "$PWD/game.html"; echo y > "$PWD/game.js"; }\nexit 0\n')
    g = gid(c)
    c.post("/api/games/%s/export" % g, headers=H)
    body = c.get("/frame/game.html?g=" + g).get_data(as_text=True)
    assert body.startswith("<html><head><style id=\"pc-frame\">")


def test_old_rows_get_title_from_cart_and_changed_file_rereads(env):
    import sqlite3
    app, c, tmp = env
    setup_admin(c)
    db = sqlite3.connect(str(tmp / "data" / "picocluster.db"))
    db.execute("UPDATE games SET title='1234567', author='', meta_v=0")   # como estava antes desta versao
    db.commit()
    c.post("/api/admin/scan", headers=H)
    titles = {g["title"] for g in c.get("/api/games").get_json()["games"]}
    assert "Pico Racer" in titles and "1234567" not in titles
    f = tmp / "carts" / "1234567.p8"
    f.write_text("pico-8 cartridge\n__lua__\n-- pico racer 2\n-- by zep\n")
    os.utime(f, (1, 1))
    c.post("/api/admin/scan", headers=H)
    assert "Pico Racer 2" in {g["title"] for g in c.get("/api/games").get_json()["games"]}


def test_broken_cart_falls_back_to_filename(env):
    app, c, tmp = env
    setup_admin(c)
    (tmp / "carts" / "quebrado_demais.p8.png").write_bytes(b"isto nao e png")
    c.post("/api/admin/scan", headers=H)
    assert "Quebrado Demais" in {g["title"] for g in c.get("/api/games").get_json()["games"]}


def test_old_database_is_migrated(tmp_path):
    import sqlite3
    d = tmp_path / "data"; d.mkdir()
    db = sqlite3.connect(str(d / "picocluster.db"))
    db.executescript("CREATE TABLE games(id TEXT PRIMARY KEY, title TEXT NOT NULL, relpath TEXT NOT NULL, kind TEXT NOT NULL,"
                     " size INTEGER NOT NULL, mtime REAL NOT NULL, present INTEGER NOT NULL DEFAULT 1, added_at REAL NOT NULL);"
                     "INSERT INTO games VALUES('abc','Velho','x.p8','p8',1,1,1,1);")
    db.commit(); db.close()
    create_app({"DATA": str(d), "CARTS": str(tmp_path / "nada"), "BIN": str(tmp_path), "SCAN_ON_START": False})
    cols = {r[1] for r in sqlite3.connect(str(d / "picocluster.db")).execute("PRAGMA table_info(games)")}
    assert {"author", "meta_v"} <= cols


def test_admin_rename_survives_rescan_and_can_reset(env):
    import sqlite3
    app, c, tmp = env
    setup_admin(c)
    g = [x for x in c.get("/api/games").get_json()["games"] if x["title"] == "Pico Racer"][0]["id"]
    r = c.patch("/api/admin/games/" + g, json={"title": "  Pico   Racer DX ", "author": "zep & cia"}, headers=H)
    assert r.status_code == 200 and r.get_json()["title"] == "Pico Racer DX" and r.get_json()["manual"]
    db = sqlite3.connect(str(tmp / "data" / "picocluster.db"))
    db.execute("UPDATE games SET meta_v=0"); db.commit()          # forca releitura de todos
    os.utime(tmp / "carts" / "1234567.p8", (5, 5))              # e o arquivo "mudou"
    c.post("/api/admin/scan", headers=H)
    got = [x for x in c.get("/api/games").get_json()["games"] if x["id"] == g][0]
    assert got["title"] == "Pico Racer DX" and got["author"] == "zep & cia" and got["manual"]
    r = c.patch("/api/admin/games/" + g, json={"title": ""}, headers=H)  # volta ao automatico
    assert r.get_json() == {"ok": True, "title": "Pico Racer", "author": "Zep", "manual": False}


def test_rename_only_admin_and_limits(env):
    app, c, _ = env
    setup_admin(c)
    g = gid(c)
    c.post("/api/admin/users", json={"username": "ana", "password": "senha123"}, headers=H)
    ana, _ = login(app, "ana", "senha123")
    assert ana.patch("/api/admin/games/" + g, json={"title": "Hack"}, headers=H).status_code == 403
    assert c.patch("/api/admin/games/" + g, json={"title": "x" * 81}, headers=H).status_code == 400
    assert c.patch("/api/admin/games/nao-existe", json={"title": "x"}, headers=H).status_code == 404
    assert c.patch("/api/admin/games/" + g, json={"title": "<b>Oi</b>"}, headers=H).get_json()["title"] == "<b>Oi</b>"  # guardado cru; a tela escapa


def png_cart(color=(10, 20, 30)):
    import io
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGBA", (160, 205), color + (255,)).save(b, "PNG")
    return b.getvalue()


def big_png():
    import io
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGBA", (300, 300)).save(b, "PNG")   # PNG de verdade, mas nao tem o tamanho de cartucho
    return b.getvalue()


def up(c, *files):
    import io
    data = {"files": [(io.BytesIO(d), n) for n, d in files]}
    return c.post("/api/admin/upload", data=data, headers=H, content_type="multipart/form-data")


def test_upload_png_p8_and_dedup(env):
    app, c, tmp = env
    setup_admin(c)
    r = up(c, ("Meu Jogo!.p8.png", png_cart()), ("outro.p8", b"pico-8 cartridge // x\nversion 42\n__lua__\n-- outro jogo\n-- by eu\n"))
    j = r.get_json()
    assert r.status_code == 200 and j["added"] == 2, j
    assert (tmp / "carts" / "Meu Jogo_.p8.png").is_file() and (tmp / "carts" / "outro.p8").is_file()
    assert "Outro Jogo" in [x.get("title") for x in j["results"]]
    assert "Outro Jogo" in {g["title"] for g in c.get("/api/games").get_json()["games"]}
    r2 = up(c, ("copia.p8.png", png_cart()))       # mesmo conteudo com outro nome
    assert r2.get_json()["results"][0]["status"] == "repetido" and not (tmp / "carts" / "copia.p8.png").exists()


def test_upload_never_overwrites_and_rejects_junk(env):
    app, c, tmp = env
    setup_admin(c)
    before = (tmp / "carts" / "driftmania-5.p8.png").read_bytes()
    j = up(c, ("driftmania-5.p8.png", png_cart((99, 1, 1))), ("falso.p8.png", b"nao e png"), ("grande.p8.png", png_cart()[:10]), ("tamanho.p8.png", big_png()),
           ("errado.p8", b"isto nao e cartucho"), ("virus.exe", b"MZ"), ("../../fora.p8.png", png_cart((5, 5, 5)))).get_json()
    st = {x["name"]: x["status"] for x in j["results"]}
    assert st["driftmania-5.p8.png"] == "adicionado" and (tmp / "carts" / "driftmania-5-2.p8.png").is_file()
    assert (tmp / "carts" / "driftmania-5.p8.png").read_bytes() == before
    assert st["falso.p8.png"] == st["grande.p8.png"] == st["errado.p8"] == st["virus.exe"] == st["tamanho.p8.png"] == "invalido"
    assert st["../../fora.p8.png"] == "adicionado" and (tmp / "carts" / "fora.p8.png").is_file() and not (tmp / "fora.p8.png").exists()
    assert not list((tmp / "carts").glob(".pc-envio-*"))


def test_upload_zip(env):
    import io
    import zipfile
    app, c, tmp = env
    setup_admin(c)
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("pasta/a.p8.png", png_cart((1, 2, 3)))
        z.writestr("../../../etc/b.p8", "pico-8 cartridge\n__lua__\n-- b\n")
        z.writestr("leia.txt", "ignorar")
        z.writestr("ruim.p8.png", "x")
    j = up(c, ("pack.zip", b.getvalue()), ("quebrado.zip", b"PK nada")).get_json()
    st = {x["name"]: x["status"] for x in j["results"]}
    assert st == {"a.p8.png": "adicionado", "b.p8": "adicionado", "ruim.p8.png": "invalido", "quebrado.zip": "invalido"}, st
    assert (tmp / "carts" / "a.p8.png").is_file() and (tmp / "carts" / "b.p8").is_file()


def test_upload_only_admin_and_readonly_folder(env):
    app, c, tmp = env
    setup_admin(c)
    c.post("/api/admin/users", json={"username": "ana", "password": "senha123"}, headers=H)
    ana, _ = login(app, "ana", "senha123")
    assert up(ana, ("x.p8.png", png_cart())).status_code == 403
    assert ana.get("/api/admin/can-upload").status_code == 403
    assert c.get("/api/admin/can-upload").get_json() == {"ok": True}
    os.chmod(tmp / "carts", 0o555)
    try:
        if os.access(tmp / "carts", os.W_OK):
            pytest.skip("rodando como root: chmod nao impede escrita")
        assert up(c, ("x.p8.png", png_cart())).status_code == 409
    finally:
        os.chmod(tmp / "carts", 0o755)


def test_upload_readonly_message_via_config(tmp_path):
    carts = tmp_path / "carts"; carts.mkdir()
    app = create_app({"DATA": str(tmp_path / "d"), "CARTS": str(carts), "BIN": str(tmp_path)})
    c = app.test_client()
    setup_admin(c)
    import builtins
    real = os.access
    os.access = lambda p, m: False if m == os.W_OK and str(p) == str(carts) else real(p, m)
    try:
        r = up(c, ("x.p8.png", png_cart()))
        assert r.status_code == 409 and "somente leitura" in r.get_json()["error"]
        assert c.get("/api/admin/can-upload").get_json() == {"ok": False}
    finally:
        os.access = real


def test_folder_watch_detects_new_and_removed(env):
    app, c, tmp = env
    setup_admin(c)
    assert app.check_folder() is False                 # 1a leitura: a varredura inicial ja cobriu
    assert app.check_folder() is False                 # nada mudou
    (tmp / "carts" / "novo.p8").write_text("pico-8 cartridge\n__lua__\n-- jogo novo\n")
    assert app.check_folder() is True
    assert "Jogo Novo" in {g["title"] for g in c.get("/api/games").get_json()["games"]}
    (tmp / "carts" / "novo.p8").unlink()
    assert app.check_folder() is True
    assert "Jogo Novo" not in {g["title"] for g in c.get("/api/games").get_json()["games"]}


def test_watch_thread_runs(tmp_path):
    import time as _t
    carts = tmp_path / "carts"; carts.mkdir()
    app = create_app({"DATA": str(tmp_path / "d"), "CARTS": str(carts), "BIN": str(tmp_path), "WATCH": True, "WATCH_INTERVAL": 0.1})
    c = app.test_client()
    setup_admin(c)
    (carts / "z.p8").write_text("pico-8 cartridge\n__lua__\n-- zeta\n")
    for _ in range(50):
        if "Zeta" in {g["title"] for g in c.get("/api/games").get_json()["games"]}:
            break
        _t.sleep(0.1)
    assert "Zeta" in {g["title"] for g in c.get("/api/games").get_json()["games"]}


def test_tags_in_games_and_manual_title_keeps_tags_fresh(env):
    import sqlite3
    app, c, tmp = env
    setup_admin(c)
    f = tmp / "carts" / "duplo.p8"
    f.write_text("pico-8 cartridge\n__lua__\n-- duplo\ncartdata('d')\nif btn(0,1) then end\n")
    c.post("/api/admin/scan", headers=H)
    g = [x for x in c.get("/api/games").get_json()["games"] if x["title"] == "Duplo"][0]
    assert g["tags"] == ["2p", "save"]
    c.patch("/api/admin/games/" + g["id"], json={"title": "Duplo Manual"}, headers=H)
    db = sqlite3.connect(str(tmp / "data" / "picocluster.db"))
    db.execute("UPDATE games SET tags='', meta_v=1 WHERE id=?", (g["id"],)); db.commit()   # versao anterior, sem tags
    c.post("/api/admin/scan", headers=H)
    g2 = [x for x in c.get("/api/games").get_json()["games"] if x["id"] == g["id"]][0]
    assert g2["title"] == "Duplo Manual" and g2["tags"] == ["2p", "save"]   # nome manual ficou, tags atualizaram


def test_old_rows_get_tags_on_upgrade(env):
    import sqlite3
    app, c, tmp = env
    setup_admin(c)
    (tmp / "carts" / "velho.p8").write_text("pico-8 cartridge\n__lua__\n-- velho\ncartdata('v')\n")
    c.post("/api/admin/scan", headers=H)
    db = sqlite3.connect(str(tmp / "data" / "picocluster.db"))
    db.execute("UPDATE games SET tags='', meta_v=1"); db.commit()   # como estava na versao anterior
    c.post("/api/admin/scan", headers=H)
    assert [x for x in c.get("/api/games").get_json()["games"] if x["title"] == "Velho"][0]["tags"] == ["save"]


def test_collections_crud_and_isolation(env):
    app, c, _ = env
    setup_admin(c)
    g = gid(c)
    r = c.post("/api/collections", json={"name": "  Celular   leve "}, headers=H)
    assert r.status_code == 200 and r.get_json()["name"] == "Celular leve"
    cid = r.get_json()["id"]
    assert c.post("/api/collections", json={"name": "celular LEVE"}, headers=H).status_code == 409
    assert c.post("/api/collections", json={"name": ""}, headers=H).status_code == 400
    assert c.post("/api/collections", json={"name": "x" * 41}, headers=H).status_code == 400
    assert c.put("/api/collections/%d/games/%s" % (cid, g), headers=H).status_code == 200
    assert c.put("/api/collections/%d/games/%s" % (cid, g), headers=H).status_code == 200   # repetir nao duplica
    assert c.put("/api/collections/%d/games/naoexiste" % cid, headers=H).status_code == 404
    L = c.get("/api/collections").get_json()["collections"]
    assert L == [{"id": cid, "name": "Celular leve", "games": [g]}]
    import time as _t
    g2 = [x["id"] for x in c.get("/api/games").get_json()["games"] if x["id"] != g][0]
    _t.sleep(0.01); c.put("/api/collections/%d/games/%s" % (cid, g2), headers=H)
    _t.sleep(0.01); c.put("/api/collections/%d/games/%s" % (cid, g), headers=H)   # readicionar nao muda a ordem
    assert c.get("/api/collections").get_json()["collections"][0]["games"] == [g, g2]
    c.delete("/api/collections/%d/games/%s" % (cid, g2), headers=H)
    c.post("/api/admin/users", json={"username": "ana", "password": "senha123"}, headers=H)
    ana, _ = login(app, "ana", "senha123")
    assert ana.get("/api/collections").get_json()["collections"] == []
    assert ana.put("/api/collections/%d/games/%s" % (cid, g), headers=H).status_code == 404
    assert ana.delete("/api/collections/%d" % cid, headers=H).status_code == 404
    assert ana.patch("/api/collections/%d" % cid, json={"name": "hack"}, headers=H).status_code == 404
    assert c.patch("/api/collections/%d" % cid, json={"name": "Sofa"}, headers=H).status_code == 200
    assert c.delete("/api/collections/%d/games/%s" % (cid, g), headers=H).status_code == 200
    assert c.get("/api/collections").get_json()["collections"][0] == {"id": cid, "name": "Sofa", "games": []}
    assert c.delete("/api/collections/%d" % cid, headers=H).status_code == 200
    assert c.get("/api/collections").get_json()["collections"] == []


def test_curator_role_can_rate_but_not_admin(env):
    app, c, _ = env
    setup_admin(c)
    g = gid(c)
    uid = c.post("/api/admin/users", json={"username": "cura", "password": "senha123", "curator": True}, headers=H).get_json()["id"]
    c.post("/api/admin/users", json={"username": "comum", "password": "senha123"}, headers=H)
    cur, _ = login(app, "cura", "senha123")
    me = cur.get("/api/state").get_json()["user"]
    assert me["curator"] and me["can_rate"] and not me["is_admin"]
    # curador avalia
    r = cur.put("/api/games/%s/compat" % g, json={"core": "nativo", "level": "falhas", "note": "  audio   estala "}, headers=H)
    assert r.status_code == 200 and r.get_json()["compat"]["p8-local"]["level"] == "falhas"
    got = [x for x in c.get("/api/games").get_json()["games"] if x["id"] == g][0]["compat"]["p8-local"]
    assert got["note"] == "audio estala" and got["by"] == "cura"
    # curador NAO tem poderes de admin
    for call in (lambda: cur.get("/api/admin/users"), lambda: cur.patch("/api/admin/users/1", json={"password": "hackhack"}, headers=H),
                 lambda: cur.post("/api/admin/users", json={"username": "x1x", "password": "senha123"}, headers=H),
                 lambda: cur.put("/api/admin/settings", json={"signup_open": True}, headers=H),
                 lambda: cur.patch("/api/admin/games/" + g, json={"title": "x"}, headers=H)):
        assert call().status_code == 403
    # usuario comum nao avalia, mas ve
    com, _ = login(app, "comum", "senha123")
    assert com.put("/api/games/%s/compat" % g, json={"level": "perfeito"}, headers=H).status_code == 403
    assert [x for x in com.get("/api/games").get_json()["games"] if x["id"] == g][0]["compat"]["p8-local"]["level"] == "falhas"
    assert not com.get("/api/state").get_json()["user"]["can_rate"]
    # admin tira o papel
    c.patch("/api/admin/users/%d" % uid, json={"curator": False}, headers=H)
    assert cur.put("/api/games/%s/compat" % g, json={"level": "perfeito"}, headers=H).status_code == 403


def test_compat_levels_reset_and_validation(env):
    app, c, _ = env
    setup_admin(c)
    g = gid(c)
    assert c.put("/api/games/%s/compat" % g, json={"level": "perfeito"}, headers=H).get_json()["compat"]["p8-local"]["level"] == "perfeito"
    assert c.put("/api/games/%s/compat" % g, json={"level": "otimo"}, headers=H).status_code == 400
    assert c.put("/api/games/%s/compat" % g, json={"level": "perfeito", "core": "mame"}, headers=H).status_code == 400
    assert c.put("/api/games/%s/compat" % g, json={"level": "x", "note": "y" * 500}, headers=H).status_code == 400
    c.put("/api/games/%s/compat" % g, json={"level": "nao_funciona", "note": "z" * 500}, headers=H)
    assert len([x for x in c.get("/api/games").get_json()["games"] if x["id"] == g][0]["compat"]["p8-local"]["note"]) == 200
    assert c.put("/api/games/%s/compat" % g, json={"level": "nao_testado"}, headers=H).get_json()["compat"] == {}
    assert c.put("/api/games/naoexiste/compat", json={"level": "perfeito"}, headers=H).status_code == 404


def _gid_by_title(c, t):
    return [x["id"] for x in c.get("/api/games").get_json()["games"] if x["title"] == t]


def _p8(title, extra=""):
    return "pico-8 cartridge\n__lua__\n-- %s\n-- by zep\n%s\n" % (title, extra)


def test_replaced_file_same_name_keeps_game_and_user_data(env):
    app, c, tmp = env
    setup_admin(c)
    f = tmp / "carts" / "racer.p8"
    f.write_text(_p8("racer", "v=1"))
    c.post("/api/admin/scan", headers=H)
    g = _gid_by_title(c, "Racer")[0]
    c.put("/api/games/%s/state" % g, json={"favorite": True}, headers=H)
    c.put("/api/games/%s/save" % g, json=save_body("progresso"), headers=H)
    cid = c.post("/api/collections", json={"name": "Corrida"}, headers=H).get_json()["id"]
    c.put("/api/collections/%d/games/%s" % (cid, g), headers=H)
    c.put("/api/games/%s/compat" % g, json={"level": "perfeito"}, headers=H)
    c.post("/api/games/%s/export" % g, headers=H)
    assert len(list((tmp / "data" / "exports").glob("*/%s/game.html" % g))) == 1   # exports/<versao do PICO-8>/<jogo>
    old_v = [x for x in c.get("/api/games").get_json()["games"] if x["id"] == g][0]["v"]
    f.write_text(_p8("racer turbo", "v=2 cartdata('r')"))           # versao nova, mesmo nome de arquivo
    os.utime(f, (9, 9))
    c.post("/api/admin/scan", headers=H)
    games = c.get("/api/games").get_json()["games"]
    me = [x for x in games if x["id"] == g]
    assert len(me) == 1 and me[0]["title"] == "Racer Turbo" and me[0]["tags"] == ["save"] and me[0]["favorite"]
    assert me[0]["v"] != old_v and me[0]["compat"]["p8-local"]["level"] == "perfeito"
    assert c.get("/api/games/%s/save" % g).get_json()["exists"]
    assert c.get("/api/collections").get_json()["collections"][0]["games"] == [g]
    assert not list((tmp / "data" / "exports").glob("*/" + g))          # exportacao antiga apagada (todas as versoes)
    assert len([x for x in games if x["title"].startswith("Racer")]) == 1   # ("Pico Racer" do fixture e outro jogo)


def test_new_version_with_new_filename_same_title_keeps_game(env):
    app, c, tmp = env
    setup_admin(c)
    (tmp / "carts" / "celeste-1.p8").write_text(_p8("celeste", "v=1"))
    c.post("/api/admin/scan", headers=H)
    g = _gid_by_title(c, "Celeste")[0]
    c.put("/api/games/%s/state" % g, json={"favorite": True}, headers=H)
    (tmp / "carts" / "celeste-1.p8").unlink()
    (tmp / "carts" / "celeste-2.p8").write_text(_p8("celeste", "v=2"))
    c.post("/api/admin/scan", headers=H)
    assert _gid_by_title(c, "Celeste") == [g]
    assert [x for x in c.get("/api/games").get_json()["games"] if x["id"] == g][0]["favorite"]


def test_title_match_only_when_unique(env):
    app, c, tmp = env
    setup_admin(c)
    (tmp / "carts" / "a1.p8").write_text(_p8("tetris", "a"))
    c.post("/api/admin/scan", headers=H)
    g = _gid_by_title(c, "Tetris")[0]
    (tmp / "carts" / "a1.p8").unlink()
    (tmp / "carts" / "b1.p8").write_text(_p8("tetris", "b"))
    (tmp / "carts" / "b2.p8").write_text(_p8("tetris", "c"))      # dois candidatos: nao adivinha
    c.post("/api/admin/scan", headers=H)
    ids = _gid_by_title(c, "Tetris")
    assert len(ids) == 2 and g not in ids


def test_filename_titles_are_not_used_as_clue(env):
    app, c, tmp = env
    setup_admin(c)
    (tmp / "carts" / "jogo.p8").write_text("pico-8 cartridge\n__lua__\nx=1\n")
    c.post("/api/admin/scan", headers=H)
    g = _gid_by_title(c, "Jogo")[0]
    (tmp / "carts" / "jogo.p8").unlink()
    (tmp / "pasta").mkdir(exist_ok=True)
    (tmp / "carts" / "sub" / "jogo.p8").write_text("pico-8 cartridge\n__lua__\nx=2\n")   # outro jogo sem titulo, mesmo nome
    c.post("/api/admin/scan", headers=H)
    assert _gid_by_title(c, "Jogo") != [g]


def test_moved_file_keeps_game(env):
    app, c, tmp = env
    setup_admin(c)
    g = _gid_by_title(c, "Driftmania 5")[0]
    c.put("/api/games/%s/state" % g, json={"status": "concluido"}, headers=H)
    (tmp / "carts" / "driftmania-5.p8.png").rename(tmp / "carts" / "sub" / "drift.p8.png")
    (tmp / "carts" / "sub" / "copia.p8.png").unlink()
    c.post("/api/admin/scan", headers=H)
    me = [x for x in c.get("/api/games").get_json()["games"] if x["id"] == g]
    assert len(me) == 1 and me[0]["status"] == "concluido"


def test_old_content_readded_gets_new_id(env):
    app, c, tmp = env
    setup_admin(c)
    f = tmp / "carts" / "x.p8"
    old = _p8("xis", "1")
    f.write_text(old)
    c.post("/api/admin/scan", headers=H)
    g = _gid_by_title(c, "Xis")[0]
    f.write_text(_p8("xis dois", "2")); os.utime(f, (3, 3))
    c.post("/api/admin/scan", headers=H)
    (tmp / "carts" / "x_antigo.p8").write_text(old)              # a versao antiga volta como outro arquivo
    c.post("/api/admin/scan", headers=H)
    games = c.get("/api/games").get_json()["games"]
    ids = [x["id"] for x in games]
    assert len(ids) == len(set(ids))
    assert [x["title"] for x in games if x["id"] == g] == ["Xis Dois"]
    assert "Xis" in [x["title"] for x in games]


def test_upload_dedup_uses_content_after_update(env):
    app, c, tmp = env
    setup_admin(c)
    f = tmp / "carts" / "y.p8"
    f.write_text(_p8("ypsilon", "1"))
    c.post("/api/admin/scan", headers=H)
    f.write_text(_p8("ypsilon", "2")); os.utime(f, (4, 4))
    c.post("/api/admin/scan", headers=H)
    r = up(c, ("y_novo.p8", _p8("ypsilon", "2").encode())).get_json()
    assert r["results"][0]["status"] == "repetido"


def test_sha_migration(tmp_path):
    import sqlite3
    d = tmp_path / "data"; d.mkdir()
    db = sqlite3.connect(str(d / "picocluster.db"))
    db.executescript("CREATE TABLE games(id TEXT PRIMARY KEY, title TEXT NOT NULL, relpath TEXT NOT NULL, kind TEXT NOT NULL,"
                     " size INTEGER NOT NULL, mtime REAL NOT NULL, present INTEGER NOT NULL DEFAULT 1, added_at REAL NOT NULL);"
                     "INSERT INTO games VALUES('abc123abc123','Velho','x.p8','p8',1,1,1,1);")
    db.commit(); db.close()
    create_app({"DATA": str(d), "CARTS": str(tmp_path / "nada"), "BIN": str(tmp_path), "SCAN_ON_START": False})
    assert sqlite3.connect(str(d / "picocluster.db")).execute("SELECT sha FROM games").fetchone()[0] == "abc123abc123"


SONG = "pico-8 cartridge\n__lua__\n-- cancao\n__sfx__\n00100000" + "21350" * 32 + "\n__music__\n01 00414243\n02 00414243\n"   # loop de 8,5 s
JINGLE = "pico-8 cartridge\n__lua__\n-- jingle\n__sfx__\n00100000" + "21350" * 32 + "\n__music__\n04 00414243\n"           # 4 s e para

# cartucho com 2 musicas: 0-1 (loop de 8,5 s) e 3-5 (loop de 12,7 s); o padrao 2 e vazio
DUAS = ("pico-8 cartridge\nversion 42\n__lua__\n-- duas musicas %d\n-- by teste\n__sfx__\n00100000" + "1e350" * 32 +
        "\n__music__\n01 00414243\n02 00414243\n00 41424344\n01 00414243\n00 00414243\n02 00414243\n")


def test_music_tag_audio_api_and_pick(env):
    app, c, tmp = env
    setup_admin(c)
    (tmp / "carts" / "cancao.p8").write_text(SONG)
    c.post("/api/admin/scan", headers=H)
    g = [x for x in c.get("/api/games").get_json()["games"] if x["title"] == "Cancao"][0]
    assert "musica" in g["tags"]
    a = c.get("/api/games/%s/audio" % g["id"]).get_json()
    assert a["music"][0]["ch"] == [0, -1, -1, -1] and a["sfx"][0]["notes"][0] == [33, 3, 5, 0, 0]
    assert a["song"] == {"start": 0, "seconds": round(2 * 32 * 16 * 183 / 22050, 2), "loops": True}
    (tmp / "carts" / "jingle.p8").write_text(JINGLE)
    c.post("/api/admin/scan", headers=H)
    j = [x for x in c.get("/api/games").get_json()["games"] if x["title"] == "Jingle"][0]
    assert "musica" not in j["tags"] and c.get("/api/games/%s/audio" % j["id"]).get_json()["song"] is None
    assert c.get("/api/music/pick").get_json()["game"]["id"] == g["id"]
    assert c.get("/api/music/pick?not=" + g["id"]).get_json()["game"] is None
    assert app.test_client().get("/api/music/pick").status_code == 401


def test_store_permission_flag(env):
    app, c, _ = env
    setup_admin(c)
    assert c.get("/api/state").get_json()["user"]["can_store"]          # admin sempre pode
    uid = c.post("/api/admin/users", json={"username": "loj", "password": "senha123", "store": True}, headers=H).get_json()["id"]
    c.post("/api/admin/users", json={"username": "sem", "password": "senha123"}, headers=H)
    lj, _ = login(app, "loj", "senha123"); sm, _ = login(app, "sem", "senha123")
    me = lj.get("/api/state").get_json()["user"]
    assert me["store"] and me["can_store"] and not me["is_admin"]
    assert not sm.get("/api/state").get_json()["user"]["can_store"]
    assert lj.get("/api/admin/users").status_code == 403                 # loja nao da poderes de admin
    c.patch("/api/admin/users/%d" % uid, json={"store": False}, headers=H)
    assert not lj.get("/api/state").get_json()["user"]["can_store"]


def _store_env(env, monkeypatch=None):
    import io
    from PIL import Image
    import bbs as _b
    from test_bbs import lister_html, row
    app, c, tmp = env
    calls = []

    def png(seed):
        b = io.BytesIO(); Image.new("RGBA", (160, 205), (seed, 1, 2, 255)).save(b, "PNG"); return b.getvalue()
    pages = {"featured": lister_html([row("1", 10, "Driftmania", "/bbs/thumbs/pico8_driftmania-5.png", "mot"),
                                      row("2", 11, "Driftmania Seis", "/bbs/thumbs/pico8_driftmania-6.png", "mot"),
                                      row("3", 12, "Jogo Novo", "/bbs/thumbs/pico8_jogo_novo-1.png", "ana")]),
             "ts": lister_html([row("4", 13, "Fresquinho", "/bbs/thumbs/pico8_fresco-0.png", "bia")])}
    carts = {"jogo_novo-1": png(7), "intoruins_main": png(9), "fresco-0": png(11), "intoruins_main-7": png(13)}

    def fake(url):
        calls.append(url)
        if "cpost_lister3.php" in url:
            if url.endswith("lid=intoruins_main"):
                return b"lid:intoruins_main-7\nmid:intoruins_main\ntitle:Into Ruins\nauthor:ericb\nts:2024-05-07 15:08:25\ncatsub:1792\n"
            return b"<html>nao achei</html>"
        if "lister.php" in url:
            return pages["ts" if "orderby=ts" in url else "featured"].encode()
        for k, v in carts.items():
            if url.endswith("/" + k + ".p8.png") or url.endswith("lid=" + k):
                return v
        raise IOError("404")
    _b._cache.clear()
    app.config["BBS_FETCH"] = fake
    return app, c, tmp, calls


def test_store_list_status_and_permission(env):
    app, c, tmp, calls = _store_env(env)
    setup_admin(c)
    j = c.get("/api/store?kind=melhores").get_json()
    st = {x["lid"]: x["status"] for x in j["items"]}
    # a pasta tem driftmania-5.p8.png: mesma versao = na biblioteca; versao nova = atualizar; outro = novo
    assert st == {"driftmania-5": "na_biblioteca", "driftmania-6": "atualizar", "jogo_novo-1": "novo"}, st
    assert [x["title"] for x in c.get("/api/store?kind=novos").get_json()["items"]] == ["Fresquinho"]
    assert c.get("/api/store?kind=hackers").status_code == 400
    c.post("/api/admin/users", json={"username": "sem", "password": "senha123"}, headers=H)
    sem, _ = login(app, "sem", "senha123")
    assert sem.get("/api/store").status_code == 403
    assert sem.post("/api/store/install", json={"lid": "jogo_novo-1"}, headers=H).status_code == 403


def test_store_install_and_lexaloffle_down(env):
    app, c, tmp, calls = _store_env(env)
    setup_admin(c)
    c.get("/api/store?kind=melhores")
    r = c.post("/api/store/install", json={"lid": "jogo_novo-1"}, headers=H).get_json()
    assert r["ok"] and r["status"] == "adicionado" and (tmp / "carts" / "jogo_novo-1.p8.png").is_file()
    assert r["title"] == "Jogo Novo"      # cartucho sem titulo dentro: usa o nome que esta na Lexaloffle (nao "Jogo Novo 1")
    assert r["game_id"] in [g["id"] for g in c.get("/api/games").get_json()["games"]]
    assert {x["lid"]: x["status"] for x in c.get("/api/store?kind=melhores").get_json()["items"]}["jogo_novo-1"] in ("na_biblioteca",)
    assert c.post("/api/store/install", json={"lid": "jogo_novo-1"}, headers=H).get_json()["status"] == "repetido"
    assert c.post("/api/store/install", json={"lid": "nao_existe-1"}, headers=H).status_code == 502
    assert c.post("/api/store/install", json={"lid": "../x"}, headers=H).status_code == 400
    import bbs as _b
    _b._cache.clear()
    app.config["BBS_FETCH"] = lambda u: (_ for _ in ()).throw(IOError("fora do ar"))
    r = c.get("/api/store?kind=melhores")
    assert r.status_code == 502 and "Lexaloffle" in r.get_json()["error"]


def test_extra_cart_for_multicart_games(env):
    app, c, tmp, calls = _store_env(env)
    setup_admin(c)
    r = c.get("/api/bbs/cart?lid=driftmania")                      # sem versao: acha driftmania-5 na pasta
    assert r.status_code == 200 and r.data == (tmp / "carts" / "driftmania-5.p8.png").read_bytes()
    r = c.get("/api/bbs/cart?lid=intoruins_main")                  # nao esta na pasta: baixa (admin tem Loja) e guarda no cache
    assert r.status_code == 200 and r.mimetype == "image/png"
    assert (tmp / "data" / "bbscache" / "intoruins_main.p8.png").is_file()
    assert not (tmp / "carts" / "intoruins_main.p8.png").exists()    # cartucho extra nao vira jogo na biblioteca
    n = len(calls); c.get("/api/bbs/cart?lid=intoruins_main"); assert len(calls) == n   # segunda vez do cache
    c.post("/api/admin/users", json={"username": "sem", "password": "senha123"}, headers=H)
    sem, _ = login(app, "sem", "senha123")
    assert sem.get("/api/bbs/cart?lid=intoruins_main").status_code == 200   # ja esta no cache: serve
    assert sem.get("/api/bbs/cart?lid=fresco-0").status_code == 404         # sem Loja nao baixa
    assert sem.get("/api/bbs/cart?lid=../../x").status_code == 404
    assert app.test_client().get("/api/bbs/cart?lid=driftmania").status_code == 401


def test_frame_has_bbs_interceptor(env):
    app, c, tmp = env
    setup_admin(c)
    g = gid(c)
    c.post("/api/games/%s/export" % g, headers=H)
    body = c.get("/frame/game.html?g=" + g).get_data(as_text=True)
    assert 'id="pc-bbs"' in body and body.index('id="pc-bbs"') < body.index("game.js")


def test_store_update_keeps_same_game(env):
    from test_bbs import lister_html, row
    import bbs as _b
    app, c, tmp, calls = _store_env(env)
    (tmp / "carts" / "jogo_velho-2.p8.png").write_bytes(png_cart((1, 2, 3)))
    setup_admin(c)
    c.post("/api/admin/scan", headers=H)
    old = [g for g in c.get("/api/games").get_json()["games"] if g["title"].lower().startswith("jogo velho")][0]["id"]
    c.put("/api/games/%s/state" % old, json={"favorite": True}, headers=H)
    fake = app.config["BBS_FETCH"]

    def fake2(url):
        if "lister.php" in url:
            return lister_html([row("9", 9, "Jogo Velho", "/bbs/thumbs/pico8_jogo_velho-3.png", "x"),
                                row("8", 8, "Drift antigo", "/bbs/thumbs/pico8_driftmania-4.png", "x")]).encode()
        if url.endswith("/jogo_velho-3.p8.png"):
            return png_cart((4, 5, 6))
        return fake(url)
    _b._cache.clear()
    app.config["BBS_FETCH"] = fake2
    st = {x["lid"]: (x["status"], x["game_id"]) for x in c.get("/api/store").get_json()["items"]}
    assert st["jogo_velho-3"] == ("atualizar", old)
    assert st["driftmania-4"][0] == "na_biblioteca"          # a pasta ja tem uma versao mais nova
    r = c.post("/api/store/install", json={"lid": "jogo_velho-3"}, headers=H).get_json()
    assert r["status"] == "adicionado" and r["game_id"] == old, r
    assert (tmp / "carts" / "jogo_velho-3.p8.png").is_file() and not (tmp / "carts" / "jogo_velho-2.p8.png").exists()
    assert any(p.name.endswith("jogo_velho-2.p8.png") for p in (tmp / "data" / "substituidos").iterdir())
    g = [x for x in c.get("/api/games").get_json()["games"] if x["id"] == old][0]
    assert g["favorite"] and len([x for x in c.get("/api/games").get_json()["games"] if "velho" in x["title"].lower()]) == 1
    assert c.get("/api/store").get_json()["items"][0]["status"] == "na_biblioteca"
    # o jogo atualizado tem id antigo e conteudo novo: instalar de novo o mesmo cartucho e "repetido" (nao cria copia)
    r2 = c.post("/api/store/install", json={"lid": "jogo_velho-3"}, headers=H).get_json()
    assert r2["status"] == "repetido" and r2["game_id"] == old, r2
    assert len(list((tmp / "carts").glob("jogo_velho*"))) == 1



def test_multicart_nfo_then_cart(env):
    """Fluxo real do player: pergunta a versao (nfo) e depois pede o cartucho com a versao."""
    app, c, tmp, calls = _store_env(env)
    setup_admin(c)
    r = c.get("/api/bbs/nfo?lid=driftmania")                       # esta na pasta como driftmania-5
    assert r.status_code == 200 and r.get_data(as_text=True).startswith("lid:driftmania-5\nmid:driftmania\n")
    r = c.get("/api/bbs/nfo?lid=intoruins_main")                   # nao esta na pasta: pergunta a Lexaloffle (admin tem Loja)
    assert r.get_data(as_text=True).startswith("lid:intoruins_main-7\n") and (tmp / "data" / "bbscache" / "intoruins_main.nfo").is_file()
    n = len(calls); c.get("/api/bbs/nfo?lid=intoruins_main"); assert len(calls) == n   # 10 min de cache
    r = c.get("/api/bbs/cart?lid=intoruins_main-7")
    assert r.status_code == 200 and calls[-1].endswith("/intoruins_main-7.p8.png")
    assert c.get("/api/bbs/nfo?lid=nao_existe").status_code == 404     # Lexaloffle respondeu sem lid
    c.post("/api/admin/users", json={"username": "sem", "password": "senha123"}, headers=H)
    sem, _ = login(app, "sem", "senha123")
    assert sem.get("/api/bbs/nfo?lid=intoruins_main").get_data(as_text=True).startswith("lid:intoruins_main-7")  # do cache
    n = len(calls)
    assert sem.get("/api/bbs/nfo?lid=outro_jogo").status_code == 404 and len(calls) == n   # sem Loja nao pergunta a Lexaloffle
    assert app.test_client().get("/api/bbs/nfo?lid=driftmania").status_code == 401


def test_store_updates_list(env):
    app, c, tmp = env
    calls = []
    nfo = {"driftmania": ("driftmania-6", "Driftmania"), "celeste_classic": ("celeste_classic-2", "Celeste Classic"),
           "1234567": ("1234567-1", "Outro Jogo")}
    carts = {"driftmania-6": png_cart((50, 1, 1)), "celeste_classic-2": png_cart((60, 1, 1)), "1234567-1": png_cart((70, 1, 1))}

    def fake(url):
        calls.append(url)
        if "cpost_lister3.php" in url:
            lid = url.rsplit("lid=", 1)[1]
            if lid in nfo:
                return ("lid:%s\nmid:%s\ntitle:%s\nauthor:a\nts:2026-12-01 10:00:00\ncatsub:1792\n" % (nfo[lid][0], lid, nfo[lid][1])).encode()
            return b"<html></html>"
        for k, v in carts.items():
            if url.endswith("/" + k + ".p8.png") or url.endswith("lid=" + k):
                return v
        raise IOError("404")
    app.config.update(BBS_FETCH=fake, UPDATES_SYNC=True, UPDATES_PAUSE=0)
    setup_admin(c)
    j = c.get("/api/store/updates").get_json()
    assert not j["running"] and j["total"] == 3 and j["done"] == 3 and j["checked_at"] > 0
    got = {x["lid_old"]: x["lid_new"] for x in j["items"]}
    # versao no nome: numero maior = atualizacao; sem versao: titulo igual e conteudo diferente; titulo diferente = outro jogo
    assert got == {"driftmania-5": "driftmania-6", "celeste_classic": "celeste_classic-2"}, got
    n = len(calls)
    c.get("/api/store/updates"); assert len(calls) == n                 # nao procura de novo antes de 26 h (a diaria das 3h cuida)
    jp = c.get("/api/store/updates?peek=1").get_json(); assert len(calls) == n and len(jp["items"]) == 2   # selo: so olha
    gid_d = [x for x in j["items"] if x["lid_old"] == "driftmania-5"][0]["game_id"]
    r = c.post("/api/store/install", json={"lid": "driftmania-6"}, headers=H).get_json()
    assert r["game_id"] == gid_d
    j2 = c.get("/api/store/updates").get_json()
    assert [x["lid_old"] for x in j2["items"]] == ["celeste_classic"]   # o atualizado some da lista
    nfo["celeste_classic"] = ("celeste_classic", "Celeste Classic")
    assert c.get("/api/store/updates?force=1").get_json()["items"] == []   # procurar de novo
    assert (tmp / "data" / "atualizacoes.json").is_file()
    c.post("/api/admin/users", json={"username": "sem", "password": "senha123"}, headers=H)
    sem, _ = login(app, "sem", "senha123")
    assert sem.get("/api/store/updates").status_code == 403


def test_store_updates_survive_restart(env):
    app, c, tmp = env
    app.config.update(BBS_FETCH=lambda u: (b"lid:driftmania-9\nmid:driftmania\ntitle:D\n" if "cpost" in u else b"<html></html>"),
                      UPDATES_SYNC=True, UPDATES_PAUSE=0)
    setup_admin(c)
    assert [x["lid_new"] for x in c.get("/api/store/updates").get_json()["items"]] == ["driftmania-9"]
    app2 = create_app({"DATA": str(tmp / "data"), "CARTS": str(tmp / "carts"), "BIN": str(tmp / "bin"), "TESTING": True,
                       "BBS_FETCH": lambda u: 1 / 0, "UPDATES_SYNC": True})
    c2 = app2.test_client()
    c2.post("/api/login", json={"username": "igor", "password": "segredo1"}, headers=H)
    assert [x["lid_new"] for x in c2.get("/api/store/updates").get_json()["items"]] == ["driftmania-9"]   # lido do arquivo, sem procurar


def test_top50_filter(env):
    from test_bbs import lister_html, row
    import bbs as _b
    app, c, tmp = env
    calls = []
    p1 = [row(str(i), i, "Jogo %d" % i, "/bbs/thumbs/pico8_jogo%d-1.png" % i, "x") for i in range(30)]
    p1[1] = row("1", 1, "Driftmania", "/bbs/thumbs/pico8_driftmania-6.png", "mot")          # mesmo nome-base, outra versao
    p2 = [row(str(i), i, "Outro %d" % i, "/bbs/thumbs/pico8_outro%d-1.png" % i, "x") for i in range(30)]
    p2[9] = row("9", 9, "Celeste Classic", "/bbs/thumbs/pico8_celeste_x-1.png", "maddy")    # rank 40: pelo titulo
    p2[24] = row("24", 24, "Pico Racer", "/bbs/thumbs/pico8_1234567.png", "zep")            # rank 55: fora do top 50

    def fake(url):
        calls.append(url)
        return lister_html(p2 if "page=2" in url else p1).encode()
    _b._cache.clear()
    app.config.update(BBS_FETCH=fake, TOP_SYNC=True)
    setup_admin(c)
    j = c.get("/api/games").get_json()
    tops = {g["title"]: g["top"] for g in j["games"] if g["top"]}
    assert tops == {"Driftmania 5": 2, "Celeste Classic": 40}, tops
    assert j["top"]["checked_at"] > 0 and (tmp / "data" / "melhores.json").is_file()
    assert len([u for u in calls if "orderby=featured" in u]) == 2                  # so 2 paginas (50 primeiros)
    n = len(calls); c.get("/api/games"); assert len(calls) == n                     # guardado: nao busca de novo
    gid_c = [g["id"] for g in j["games"] if g["title"] == "Celeste Classic"][0]
    assert c.get("/api/games/" + gid_c).get_json()["top"] == 40


def test_top50_lexaloffle_down(env):
    app, c, tmp = env
    import bbs as _b
    _b._cache.clear()
    app.config.update(BBS_FETCH=lambda u: (_ for _ in ()).throw(IOError("fora")), TOP_SYNC=True)
    setup_admin(c)
    j = c.get("/api/games").get_json()
    assert j["games"] and all(g["top"] is None for g in j["games"]) and not j["top"]["running"]


def test_core_choice_and_cart(env):
    app, c, tmp = env
    setup_admin(c)
    g = gid(c)
    assert [x for x in c.get("/api/games").get_json()["games"] if x["id"] == g][0]["core"] == "nativo"
    assert c.put("/api/games/%s/state" % g, json={"core": "fake08"}, headers=H).status_code == 200
    j = [x for x in c.get("/api/games").get_json()["games"] if x["id"] == g][0]
    assert j["core"] == "fake08"
    c.put("/api/games/%s/state" % g, json={"favorite": True}, headers=H)          # mudar outra coisa nao apaga a escolha
    assert c.get("/api/games/" + g).get_json()["core"] == "fake08"
    assert c.put("/api/games/%s/state" % g, json={"core": "mame"}, headers=H).status_code == 400
    r = c.get("/api/games/%s/cart" % g)
    assert r.status_code == 200 and r.headers["X-Cart-Name"] and len(r.data) > 0
    fr = c.get("/frame/core.html?core=fake08&g=" + g).get_data(as_text=True)
    assert "/static/corehost.js" in fr and 'id="canvas"' in fr and c.get("/static/cores/fake08.js").status_code == 200   # o corehost.js carrega o nucleo
    assert c.get("/frame/core.html?core=nada&g=" + g).status_code == 404
    assert app.test_client().get("/api/games/%s/cart" % g).status_code == 401
    w = c.get("/static/cores/fake08.wasm")
    assert w.status_code == 200 and w.mimetype == "application/wasm" and w.data[:4] == b"\0asm"
    # Retro8: terceiro emulador (sem save state)
    assert c.put("/api/games/%s/state" % g, json={"core": "retro8"}, headers=H).status_code == 200
    assert c.get("/api/games/" + g).get_json()["core"] == "retro8"
    fr = c.get("/frame/core.html?core=retro8&g=" + g).get_data(as_text=True)
    assert "/static/corehost.js" in fr and c.get("/static/cores/retro8.js").status_code == 200
    w = c.get("/static/cores/retro8.wasm")
    assert w.status_code == 200 and w.mimetype == "application/wasm" and w.data[:4] == b"\0asm"
    assert c.get("/static/cores/RETRO8-LICENSE.txt").status_code == 200        # GPLv3: a licenca vai junto
    assert c.put("/api/games/%s/compat" % g, json={"core": "retro8", "level": "falhas"}, headers=H).get_json()["compat"]["retro8"]["level"] == "falhas"
    assert c.put("/api/games/%s/states/1?core=retro8" % g, json={"data": "eA=="}, headers=H).status_code == 400   # Retro8 nao tem save state


def test_save_states(env):
    app, c, tmp = env
    setup_admin(c)
    g = gid(c)
    blob = base64.b64encode(b"\x1f\x8b" + b"x" * 1000).decode()
    thumb = "data:image/png;base64," + base64.b64encode(b"png").decode()
    assert c.get("/api/games/%s/states?core=fake08" % g).get_json()["slots"] == {}
    assert c.put("/api/games/%s/states/2?core=fake08" % g, json={"data": blob, "gz": True, "thumb": thumb}, headers=H).get_json()["ok"]
    assert c.put("/api/games/%s/states/auto?core=fake08" % g, json={"data": blob}, headers=H).status_code == 200
    sl = c.get("/api/games/%s/states?core=fake08" % g).get_json()["slots"]
    assert set(sl) == {"2", "auto"} and sl["2"]["thumb"] == thumb and sl["2"]["gz"] and sl["2"]["size"] == 1002
    got = c.get("/api/games/%s/states/2?core=fake08" % g).get_json()
    assert got["data"] == blob and got["gz"]
    assert c.get("/api/games/%s/states/3?core=fake08" % g).status_code == 404
    assert c.put("/api/games/%s/states/9?core=fake08" % g, json={"data": blob}, headers=H).status_code == 404
    assert c.put("/api/games/%s/states/1?core=nativo" % g, json={"data": blob}, headers=H).status_code == 400
    assert c.put("/api/games/%s/states/1?core=fake08" % g, json={"data": "%%%"}, headers=H).status_code == 400
    c.delete("/api/games/%s/states/2?core=fake08" % g, headers=H)
    assert set(c.get("/api/games/%s/states?core=fake08" % g).get_json()["slots"]) == {"auto"}
    # cada usuario tem os seus
    c.post("/api/admin/users", json={"username": "ana", "password": "senha123"}, headers=H)
    ana, _ = login(app, "ana", "senha123")
    assert ana.get("/api/games/%s/states?core=fake08" % g).get_json()["slots"] == {}
    assert ana.get("/api/games/%s/states/auto?core=fake08" % g).status_code == 404


def test_pwa_manifest_and_sw(env):
    app, c, tmp = env
    anon = app.test_client()                         # sem login: o navegador busca isto antes de entrar
    m = anon.get("/manifest.webmanifest")
    assert m.status_code == 200 and m.mimetype == "application/manifest+json"
    j = m.get_json(force=True)
    assert j["display"] == "fullscreen" and j["display_override"][-1] == "standalone" and j["start_url"].startswith("/") and {"192x192", "512x512"} <= {i["sizes"] for i in j["icons"]}
    assert any(i.get("purpose") == "maskable" for i in j["icons"])
    for i in j["icons"]:
        r = anon.get(i["src"]); assert r.status_code == 200 and r.data[:8] == b"\x89PNG\r\n\x1a\n"
    sw = anon.get("/sw.js")
    assert sw.status_code == 200 and "javascript" in sw.mimetype and sw.headers["Cache-Control"] == "no-cache" and "pc-casca-" in sw.get_data(as_text=True)
    assert 'rel="manifest"' in anon.get("/").get_data(as_text=True)
    # passo 3: tudo que a casca guarda existe, e o offline.js vem antes do player.js
    import re as _re
    casca = _re.search(r"var CASCA = \[(.*?)\];", sw.get_data(as_text=True), _re.S).group(1)
    for u in _re.findall(r"'([^']+)'", casca):
        assert anon.get(u).status_code == 200, u
    idx = anon.get("/").get_data(as_text=True)
    assert "/static/offline.js" in casca and idx.index("/static/offline.js") < idx.index("/static/player.js")


def test_daily_update_check_at_3am(env):
    """Procura diaria de atualizacoes as 3h (horario do Igor, America/Bahia = UTC-3)."""
    from app import local_tz, next_daily
    tz = local_tz("America/Bahia")
    t = lambda *a: datetime(*a, tzinfo=tz).timestamp()
    assert datetime(2026, 12, 20, 14, 11, tzinfo=tz).utcoffset().total_seconds() == -3 * 3600
    assert next_daily(t(2026, 12, 20, 14, 11), "03:00", tz) == t(2026, 12, 21, 3, 0)    # depois das 3h: amanha
    assert next_daily(t(2026, 12, 21, 2, 59), "03:00", tz) == t(2026, 12, 21, 3, 0)     # antes: hoje
    assert next_daily(t(2026, 12, 21, 3, 0), "03:00", tz) == t(2026, 12, 22, 3, 0)      # na hora: a proxima e amanha
    assert next_daily(t(2026, 12, 31, 23, 0), "03:00", tz) == t(2027, 1, 1, 3, 0)       # virada de ano
    assert local_tz("Nao/Existe").utcoffset(None).total_seconds() == -3 * 3600         # sem dados de fuso: UTC-3
    app, c, tmp = env
    calls = []
    app.config.update(BBS_FETCH=lambda u: (calls.append(u), b"lid:driftmania-9\nmid:driftmania\ntitle:D\n" if "cpost" in u else b"<html></html>")[1],
                      UPDATES_PAUSE=0)
    setup_admin(c)
    assert app.start_daily_check() is True and calls                    # a procura das 3h roda sem ninguem abrir a Loja
    j = c.get("/api/store/updates?peek=1").get_json()
    assert [x["lid_new"] for x in j["items"]] == ["driftmania-9"] and j["checked_at"] > 0 and not j["running"]
    n = len(calls)
    c.get("/api/store/updates"); assert len(calls) == n                 # abrir a Loja depois nao procura de novo


def test_varias_versoes_do_pico8(env, tmp_path):
    """Mais de uma versao do PICO-8 na VM (pedido do Igor): a mais nova e o "nativo"; as outras aparecem como "p8-<versao>";
    a versao de ARM (PocketCHIP) exporta pelo tradutor qemu-arm (aqui, um falso que so anota e roda o programa)."""
    from pc.pico8 import chave
    assert sorted(["0.2.6", "0.2.10", "0.2.5g", "0.2.6b", "0.2.5c"], key=chave) == ["0.2.5c", "0.2.5g", "0.2.6", "0.2.6b", "0.2.10"]
    _, _, tmp = env
    b = tmp_path / "bin2"
    for ver, arq in (("0.2.5g", "amd64"), ("0.2.6b", "armhf")):
        d = b / ver; d.mkdir(parents=True)
        exe = d / "pico8"
        exe.write_text('#!/bin/bash\nfor a in "$@"; do [ "$a" = "-export" ] && X=1; done\n'
                       'if [ -n "$X" ]; then echo \'<html><script src="game.js"></script></html>\' > "$PWD/game.html"; echo "js %s" > "$PWD/game.js"; fi\n' % ver)
        exe.chmod(0o755); (d / "pico8.dat").write_text("dat"); (d / "ARQ").write_text(arq + "\n")
    log = tmp_path / "qemu.log"
    q = tmp_path / "qemu-arm-falso"
    q.write_text('#!/bin/bash\necho "$@" >> %s\n[ "$1" = "-L" ] || exit 9\nshift 2\nexec "$@"\n' % log); q.chmod(0o755)
    app = create_app({"DATA": str(tmp / "data2"), "CARTS": str(tmp / "carts"), "BIN": str(b), "TESTING": True, "QEMU_ARM": str(q)})
    c = app.test_client(); setup_admin(c)
    st = c.get("/api/state").get_json()
    assert st["pico8_version"] == "0.2.6b"
    assert st["pico8_versions"] == [{"id": "nativo", "ver": "0.2.6b", "arq": "armhf"}, {"id": "p8-0.2.5g", "ver": "0.2.5g", "arq": "amd64"}]
    adm = c.get("/api/admin/status").get_json()
    assert adm["pico8"] and adm["pico8_dat"] and [(v["ver"], v["pronto"]) for v in adm["pico8_versions"]] == [("0.2.6b", True), ("0.2.5g", True)]
    g = _gid_by_title(c, "Pico Racer")[0]
    assert c.get("/api/games/%s" % g).get_json()["exported"] is False
    assert c.post("/api/games/%s/export" % g, headers=H).status_code == 200
    assert c.get("/frame/game.js?g=" + g).get_data(as_text=True).strip() == "js 0.2.6b"      # padrao = a mais nova (ARM)
    assert log.read_text().startswith("-L /usr/arm-linux-gnueabihf ") and log.read_text().count("-export") == 1
    assert c.get("/frame/game.js?g=" + g).headers["Cache-Control"].startswith("no-cache") or "max-age=0" in c.get("/frame/game.js?g=" + g).headers["Cache-Control"]
    # escolher a 0.2.5g para este jogo: exporta de novo com ela e o mesmo endereco passa a servir a 0.2.5g
    assert c.put("/api/games/%s/state" % g, json={"core": "p8-0.2.5g"}, headers=H).status_code == 200
    j = c.get("/api/games/%s" % g).get_json()
    assert j["core"] == "p8-0.2.5g" and j["exported"] is False
    assert c.post("/api/games/%s/export" % g, headers=H).status_code == 200
    assert c.get("/frame/game.js?g=" + g).get_data(as_text=True).strip() == "js 0.2.5g"
    assert "game.js?g=" + g in c.get("/frame/game.html?g=" + g).get_data(as_text=True)
    assert log.read_text().count("-export") == 1                                                # amd64 nao usa o tradutor
    assert sorted(p.parent.parent.name for p in (tmp / "data2" / "exports").glob("*/*/game.html")) == ["0.2.5g", "0.2.6b"]
    # avaliacao de compatibilidade por versao; versao que nao existe e recusada
    assert c.put("/api/games/%s/compat" % g, json={"core": "p8-0.2.5g", "level": "perfeito"}, headers=H).status_code == 200
    assert c.get("/api/games/%s" % g).get_json()["compat"]["p8-0.2.5g"]["level"] == "perfeito"
    assert c.put("/api/games/%s/state" % g, json={"core": "p8-9.9.9"}, headers=H).status_code == 400
    # o outro usuario continua no padrao (cada um escolhe o seu)
    c.post("/api/admin/users", json={"username": "ana", "password": "senha123"}, headers=H)
    ana, _ = login(app, "ana", "senha123")
    assert ana.get("/frame/game.js?g=" + g).get_data(as_text=True).strip() == "js 0.2.6b"
    # cartucho com conteudo novo: apaga as exportacoes de todas as versoes
    f = tmp / "carts" / "1234567.p8"
    f.write_text("pico-8 cartridge\nversion 42\n__lua__\n-- pico racer\n-- by zep\nprint(2)\n"); os.utime(f, (7, 7))
    c.post("/api/admin/scan", headers=H)
    assert not list((tmp / "data2" / "exports").glob("*/" + g))


def test_pico8_oficial_para_a_tv(env, tmp_path):
    """O app da TV baixa da VM a versao de ARM do PICO-8 (a que o dono comprou): a lista e de quem entrou, o arquivo so do administrador."""
    _, _, tmp = env
    b = tmp_path / "bin3"
    for ver, arq in (("0.2.5g", "amd64"), ("0.2.6b", "armhf")):
        d = b / ver; d.mkdir(parents=True); (d / "pico8").write_bytes(b"exe" + ver.encode()); (d / "pico8.dat").write_bytes(b"dat" * 10); (d / "ARQ").write_text(arq)
    app = create_app({"DATA": str(tmp / "data3"), "CARTS": str(tmp / "carts"), "BIN": str(b), "TESTING": True})
    anon = app.test_client(); c = app.test_client(); setup_admin(c)
    assert anon.get("/api/nativo/pico8/0.2.6b").status_code == 401 and anon.get("/api/nativo/pico8/0.2.6b/pico8").status_code == 401
    j = c.get("/api/nativo/pico8/0.2.6b").get_json()
    assert j["ver"] == "0.2.6b" and [(a["nome"], a["tam"]) for a in j["arquivos"]] == [("pico8", 9), ("pico8.dat", 30)]
    for a in j["arquivos"]:
        r = c.get("/api/nativo/pico8/0.2.6b/" + a["nome"])
        assert r.status_code == 200 and hashlib.sha256(r.data).hexdigest() == a["sha256"] and r.headers["Cache-Control"] == "no-store"
    assert c.get("/api/nativo/pico8/0.2.5g").status_code == 404                  # a de PC nao roda na TV
    for ruim in ("/api/nativo/pico8/9.9.9", "/api/nativo/pico8/0.2.6b/ARQ", "/api/nativo/pico8/0.2.6b/..%2F0.2.5g%2Fpico8", "/api/nativo/pico8/..", "/api/nativo/pico8/%2e%2e/pico8"):
        assert c.get(ruim).status_code == 404, ruim
    c.post("/api/admin/users", json={"username": "ana", "password": "senha123"}, headers=H)
    ana, _ = login(app, "ana", "senha123")
    assert ana.get("/api/nativo/pico8/0.2.6b").status_code == 200 and ana.get("/api/nativo/pico8/0.2.6b/pico8").status_code == 403
    g = _gid_by_title(c, "Pico Racer")[0]
    assert c.get("/frame/core.html?core=pico8&nat=1&g=" + g).status_code == 200 and c.get("/frame/core.html?core=pico8&g=" + g).status_code == 404


def test_compat_antiga_nativo_vai_para_a_versao_certa(tmp_path):
    """Avaliacoes antigas guardadas como "nativo" passam para a versao do PICO-8 que era usada quando foram feitas
    (antes da 1a exportacao com a versao nova = a versao antiga). Roda uma vez so."""
    import sqlite3 as _sq
    carts = tmp_path / "carts"; carts.mkdir()
    for i in range(3):
        (carts / ("j%d.p8" % i)).write_text("pico-8 cartridge\n__lua__\n-- jogo %d\n" % i)
    b = tmp_path / "bin"
    for ver in ("0.2.5g", "0.2.6b"):
        (b / ver).mkdir(parents=True); (b / ver / "pico8").write_text("#!/bin/sh\n"); (b / ver / "pico8").chmod(0o755)
    cfg = {"DATA": str(tmp_path / "data"), "CARTS": str(carts), "BIN": str(b), "TESTING": True}
    app = create_app(cfg); c = app.test_client(); setup_admin(c)
    ids = sorted(x["id"] for x in c.get("/api/games").get_json()["games"])
    db = _sq.connect(str(tmp_path / "data" / "picocluster.db"))
    db.execute("DELETE FROM settings WHERE key='compat_por_versao'")       # como um banco de antes desta versao
    t_nova = 1_800_000_000
    (tmp_path / "data" / "exports" / "0.2.6b" / ids[2]).mkdir(parents=True)
    os.utime(tmp_path / "data" / "exports" / "0.2.6b" / ids[2], (t_nova, t_nova))   # 1a exportacao com a 0.2.6b
    db.executemany("INSERT INTO compat(game_id,core,level,note,updated_by,updated_at) VALUES(?,?,?,?,?,?)",
                   [(ids[0], "nativo", "nao_funciona", "", 1, t_nova - 100), (ids[1], "nativo", "perfeito", "", 1, t_nova + 100),
                    (ids[2], "nativo", "falhas", "", 1, t_nova - 5), (ids[2], "p8-0.2.5g", "perfeito", "", 1, t_nova - 1)])
    db.commit(); db.close()
    app2 = create_app(cfg); c2 = app2.test_client()
    c2.post("/api/login", json={"username": "igor", "password": "segredo1"}, headers=H)
    cm = {x["id"]: x["compat"] for x in c2.get("/api/games").get_json()["games"]}
    assert cm[ids[0]] == {"p8-0.2.5g": cm[ids[0]]["p8-0.2.5g"]} and cm[ids[0]]["p8-0.2.5g"]["level"] == "nao_funciona"   # antes: 0.2.5g
    assert list(cm[ids[1]]) == ["p8-0.2.6b"] and cm[ids[1]]["p8-0.2.6b"]["level"] == "perfeito"                         # depois: 0.2.6b
    assert list(cm[ids[2]]) == ["p8-0.2.5g"] and cm[ids[2]]["p8-0.2.5g"]["level"] == "perfeito"     # ja havia a explicita: fica ela
    # avaliar agora no "nativo" guarda na versao padrao (a mais nova)
    r = c2.put("/api/games/%s/compat" % ids[0], json={"core": "nativo", "level": "perfeito"}, headers=H).get_json()
    assert r["compat"]["p8-0.2.6b"]["level"] == "perfeito" and r["compat"]["p8-0.2.5g"]["level"] == "nao_funciona"


def test_save_reenviado_igual_nao_e_conflito(env):
    """O aparelho reenvia (fila offline) um save que ja chegou, com a base antiga: mesmo conteudo = ok, sem conflito."""
    app, c, _ = env
    setup_admin(c); g = gid(c)
    r1 = c.put("/api/games/%s/save" % g, json=dict(save_body("um"), base_updated_at=0), headers=H).get_json()
    r2 = c.put("/api/games/%s/save" % g, json=dict(save_body("dois"), base_updated_at=r1["updated_at"]), headers=H).get_json()
    again = c.put("/api/games/%s/save" % g, json=dict(save_body("dois"), base_updated_at=r1["updated_at"]), headers=H)
    assert again.status_code == 200 and again.get_json()["updated_at"] == r2["updated_at"]
    other = c.put("/api/games/%s/save" % g, json=dict(save_body("tres"), base_updated_at=r1["updated_at"]), headers=H)
    assert other.status_code == 409                                   # conteudo diferente com base velha continua sendo conflito


# ---------------- pequenos demais para ser jogo (pedido do Igor, 16 mil cartuchos) ----------------
def _p8n(nome, titulo, linhas):
    """Cartucho .p8 de texto com 'linhas' x 3 tokens de codigo (a=1)."""
    return "pico-8 cartridge\nversion 42\n__lua__\n-- %s\n-- by ana\n%s" % (titulo, "a=1\n" * linhas)


@pytest.fixture()
def peq(tmp_path):
    carts = tmp_path / "carts"; (carts / "sub").mkdir(parents=True)
    (carts / "grande.p8").write_text(_p8n("grande", "Jogo Grande", 300))          # 900 tokens
    (carts / "sub" / "tweet.p8").write_text(_p8n("tweet", "Tweet", 30))           # 90 tokens
    (carts / "rascunho.p8").write_text(_p8n("rascunho", "Rascunho", 100))         # 300 tokens
    (carts / "rascunho-copia.p8").write_text(_p8n("rascunho", "Rascunho", 100))   # copia identica (a biblioteca guarda 1)
    (carts / "sub" / "quebrado.p8.png").write_bytes(b"\x89PNG-nao-e-cartucho")     # nao le: 0 tokens
    app = create_app({"DATA": str(tmp_path / "data"), "CARTS": str(carts), "BIN": str(tmp_path), "TESTING": True, "MIN_TOKENS": 500})
    c = app.test_client(); setup_admin(c)
    return app, c, tmp_path


def _titulos(c):
    return sorted(g["title"] for g in c.get("/api/games").get_json()["games"])


def test_tokens_do_cartucho():
    import cartinfo
    assert cartinfo.count_tokens("x=-1 y=a-1\nprint('oi') -- comentario\nfunction f(a,b) local c=a+b return c end") == 23
    assert cartinfo.count_tokens("--[[ longo\n a=1 ]] t={1,-2} s=[[texto]]") == 8
    assert cartinfo.count_tokens("") == 0


def test_pequenos_somem_da_biblioteca(peq):
    app, c, _ = peq
    assert _titulos(c) == ["Jogo Grande"]
    st = c.get("/api/admin/status").get_json()
    assert st["games"] == 4 and st["games_small"] == 3
    r = c.get("/api/admin/pequenos").get_json()
    assert r["min"] == 500 and r["pequenos"] == 3 and r["protegidos"] == 0 and r["lidos"] == 4 and r["descartados"] == 0
    assert [e["tokens"] for e in r["exemplos"]] == [0, 90, 300]
    assert [f["n"] for f in r["faixas"]] == [2, 0, 1, 1, 0, 0]
    # previa sem gravar; depois grava
    assert c.get("/api/admin/pequenos?min=100").get_json()["pequenos"] == 2
    assert c.get("/api/admin/pequenos?min=300").get_json()["pequenos"] == 2          # 300 tokens com minimo 300: e jogo
    assert c.get("/api/admin/pequenos?min=301").get_json()["pequenos"] == 3
    assert c.get("/api/admin/pequenos").get_json()["min"] == 500
    assert c.put("/api/admin/pequenos", json={"min": 100}, headers=H).get_json()["min"] == 100
    assert _titulos(c) == ["Jogo Grande", "Rascunho"]
    assert c.put("/api/admin/pequenos", json={"min": 0}, headers=H).status_code == 200
    assert len(_titulos(c)) == 4
    assert c.put("/api/admin/pequenos", json={"min": 9000}, headers=H).status_code == 400
    import sqlite3 as _sq   # cartucho ainda nao lido (-1) nao some
    with _sq.connect(str(app.config["DATA"]) + "/picocluster.db") as k:
        k.execute("UPDATE games SET tokens=-1 WHERE title='Tweet'")
    c.put("/api/admin/pequenos", json={"min": 500}, headers=H)
    assert _titulos(c) == ["Jogo Grande", "Tweet"]
    assert c.put("/api/admin/pequenos", json={"min": "x"}, headers=H).status_code == 400


def test_pequeno_que_o_usuario_usou_continua(peq):
    app, c, _ = peq
    c.put("/api/admin/pequenos", json={"min": 0}, headers=H)
    ids = {g["title"]: g["id"] for g in c.get("/api/games").get_json()["games"]}
    c.put("/api/admin/pequenos", json={"min": 500}, headers=H)
    assert c.put("/api/games/%s/state" % ids["Tweet"], json={"favorite": True}, headers=H).status_code == 200
    assert _titulos(c) == ["Jogo Grande", "Tweet"]
    r = c.get("/api/admin/pequenos").get_json()
    assert r["pequenos"] == 3 and r["protegidos"] == 1 and "Tweet" not in [e["title"] for e in r["exemplos"]]
    # outro usuario nao ve o pequeno que o admin favoritou
    c.post("/api/admin/users", json={"username": "bia", "password": "segredo2"}, headers=H)
    c2, _ = login(app, "bia", "segredo2")
    assert _titulos(c2) == ["Jogo Grande"]


def test_descartar_devolver_e_apagar(peq):
    app, c, tmp = peq
    c.put("/api/admin/pequenos", json={"min": 0}, headers=H)
    ids = {g["title"]: g["id"] for g in c.get("/api/games").get_json()["games"]}
    c.put("/api/admin/pequenos", json={"min": 500}, headers=H)
    c.put("/api/games/%s/state" % ids["Tweet"], json={"status": "quero_jogar"}, headers=H)   # usado: nunca descarta
    r = c.post("/api/admin/pequenos/descartar", headers=H).get_json()
    assert r["movidos"] == 3 and r["falhas"] == 0 and r["descartados"] == 3          # rascunho + copia + quebrado
    carts = tmp / "carts"
    assert sorted(str(p.relative_to(carts)) for p in carts.rglob("*") if p.is_file()) == ["grande.p8", "sub/tweet.p8"]
    assert (tmp / "data" / "descartados" / "rascunho.p8").is_file() and (tmp / "data" / "descartados" / "sub" / "quebrado.p8.png").is_file()
    assert c.get("/api/admin/status").get_json()["games"] == 2
    assert app.check_folder() in (True, False) and c.get("/api/admin/status").get_json()["games"] == 2   # nao volta sozinho
    # devolver: mesmos ids (saves, favoritos etc. continuam)
    r = c.post("/api/admin/descartados/devolver", headers=H).get_json()
    assert r["devolvidos"] == 3 and r["descartados"] == 0 and (carts / "sub" / "quebrado.p8.png").is_file()
    c.put("/api/admin/pequenos", json={"min": 0}, headers=H)
    assert {g["title"]: g["id"] for g in c.get("/api/games").get_json()["games"]} == ids
    assert not any(p.is_file() for p in (tmp / "data" / "descartados").rglob("*"))
    # apagar de vez
    c.put("/api/admin/pequenos", json={"min": 500}, headers=H)
    c.post("/api/admin/pequenos/descartar", headers=H)
    r = c.post("/api/admin/descartados/apagar", headers=H).get_json()
    assert r["apagados"] == 3 and r["descartados"] == 0 and not (tmp / "data" / "descartados").exists()


def test_descartar_nao_sobrescreve_e_so_admin(peq):
    app, c, tmp = peq
    (tmp / "data" / "descartados").mkdir(parents=True)
    (tmp / "data" / "descartados" / "rascunho.p8").write_text("outro arquivo que ja estava la")
    c.post("/api/admin/pequenos/descartar", headers=H)
    d = tmp / "data" / "descartados"
    assert (d / "rascunho.p8").read_text() == "outro arquivo que ja estava la" and (d / "rascunho-2.p8").is_file()
    c.post("/api/admin/users", json={"username": "bia", "password": "segredo2"}, headers=H)
    c2, _ = login(app, "bia", "segredo2")
    for m, u in (("get", "/api/admin/pequenos"), ("put", "/api/admin/pequenos"), ("post", "/api/admin/pequenos/descartar"),
                 ("post", "/api/admin/descartados/devolver"), ("post", "/api/admin/descartados/apagar")):
        assert getattr(c2, m)(u, json={"min": 0}, headers=H).status_code == 403


def test_envio_de_cartucho_pequeno_avisa(peq):
    app, c, _ = peq
    import io
    r = c.post("/api/admin/upload", data={"files": [(io.BytesIO(_p8n("mini", "Mini", 5).encode()), "mini.p8")]},
               headers=H, content_type="multipart/form-data").get_json()
    assert r["added"] == 1 and r["results"][0]["status"] == "pequeno" and r["results"][0]["tokens"] == 15
    assert "Mini" not in _titulos(c)


def test_escolha_do_dia_e_musica_sem_pequenos(peq):
    app, c, _ = peq
    for _ in range(3):
        assert c.get("/api/lobby").get_json()["daily_pick"]["title"] == "Jogo Grande"
    c.put("/api/admin/pequenos", json={"min": 8192}, headers=H)
    assert c.get("/api/lobby").get_json()["daily_pick"] is None


def test_lista_grande_vai_comprimida(peq):
    import gzip as _gz
    app, c, tmp = peq
    c.put("/api/admin/pequenos", json={"min": 0}, headers=H)
    for i in range(150):
        (tmp / "carts" / ("j%03d.p8" % i)).write_text(_p8n("j", "Jogo %03d com um nome comprido" % i, 1 + i))
    c.post("/api/admin/scan", headers=H)
    r = c.get("/api/games", headers={"Accept-Encoding": "gzip, br"})
    assert r.headers["Content-Encoding"] == "gzip" and "Accept-Encoding" in r.headers["Vary"]
    assert len(json.loads(_gz.decompress(r.data))["games"]) == 154
    r2 = c.get("/api/games")
    assert "Content-Encoding" not in r2.headers and len(r2.get_json()["games"]) == 154
    assert "Content-Encoding" not in c.get("/api/state", headers={"Accept-Encoding": "gzip"}).headers   # pequeno: nao comprime


def test_musica_todas_do_cartucho_sorteio_e_repeticao(env):
    """Pedido do Igor: todas as musicas do cartucho entram; o sorteio evita os jogos tocados ha pouco; repetir 1x..5x/sem parar."""
    app, c, tmp = env
    setup_admin(c)
    for i in range(3):
        (tmp / "carts" / ("duas%d.p8" % i)).write_text(DUAS % i)
    c.post("/api/admin/scan", headers=H)
    gs = {x["id"] for x in c.get("/api/games").get_json()["games"] if x["title"].startswith("Duas Musicas")}
    assert len(gs) == 3
    a = c.get("/api/games/%s/audio" % sorted(gs)[0]).get_json()
    assert [s["start"] for s in a["songs"]] == [3, 0] and a["song"]["start"] == 3
    a, b, d = sorted(gs)
    for _ in range(20):    # o atual e os recentes ficam de fora enquanto houver outro
        assert c.get("/api/music/pick?not=%s,%s" % (a, b)).get_json()["game"]["id"] == d
    got = {c.get("/api/music/pick?not=%s,%s,%s" % (a, b, d)).get_json()["game"]["id"] for _ in range(20)}
    assert got == {d}                                  # todos recentes: volta o que tocou ha mais tempo (o ultimo da lista)
    assert c.get("/api/music/pick?not=%s" % a).get_json()["game"]["id"] in (b, d)
    assert c.put("/api/me/prefs", json={"music_repeat": 3}, headers=H).get_json()["music_repeat"] == 3
    assert c.put("/api/me/prefs", json={"music_repeat": 0}, headers=H).get_json()["music_repeat"] == 0
    for bad in (4, -1, "2", 99):
        assert c.put("/api/me/prefs", json={"music_repeat": bad}, headers=H).status_code == 400


def test_apk_do_app_android(env):
    """/app.apk: endereco curto para o Downloader da TV box; sem login."""
    app, c, _ = env
    r = app.test_client().get("/app.apk")
    assert r.status_code == 200 and r.mimetype == "application/vnd.android.package-archive"
    assert "PicoCluster.apk" in r.headers["Content-Disposition"] and r.data[:2] == b"PK"
    r = app.test_client().get("/tv.apk")
    assert r.status_code == 200 and "PicoClusterTV.apk" in r.headers["Content-Disposition"]
    z = __import__("zipfile").ZipFile(__import__("io").BytesIO(r.data)); n = z.namelist()
    assert "lib/armeabi-v7a/libfake08.so" in n and not [x for x in n if "pico8" in x.lower() or x.endswith((".p8", ".png.p8", ".dat"))]      # nada do PICO-8 dentro


def test_css_navegador_antigo():
    """O WebView do tablet Huawei do Igor e antigo: nao conhece svh (Chrome 108), :has (105), linear() (113) nem color-mix (111)."""
    import re
    d = Path(__file__).resolve().parent.parent / "static" / "css"
    antigo = (d / "antigo.css").read_text("utf-8")
    fora = []
    for f in sorted(d.glob("*.css")):
        t = re.sub(r"/\*.*?\*/", "", f.read_text("utf-8"), flags=re.S)
        for m in re.finditer(r"([\w-]+): ([^;{}]*\d)[sd]vh([^;{}]*);", t):
            assert "%s: %svh%s;" % m.groups() in t[max(0, m.start() - 120):m.start()], "%s: %s sem a versao em vh antes" % (f.name, m.group(0))
        assert ":has(" not in t and "linear(0" not in t, f.name
        if f.name == "antigo.css":
            continue
        for sel, corpo in re.findall(r"([^{};]+)\{([^{}]*)\}", t):
            if "color-mix(" in corpo and "moz-range" not in sel:
                fora += ["%s: %s" % (f.name, s.strip()) for s in re.split(r",(?![^(]*\))", sel) if not any(k in antigo for k in (s.strip(), s.strip().replace(":focus-visible", ""), "@keyframes pwpulse" if s.strip() == "50%" else s.strip()))]
    assert fora == [], "color-mix sem versao em antigo.css"
    assert "/static/css/antigo.css" in (d.parent / "index.html").read_text("utf-8") and "/static/css/antigo.css" in (d.parent / "sw.js").read_text("utf-8")
