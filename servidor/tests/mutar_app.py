"""Mutacao: estraga UM ponto do servidor (app.py e pc/*.py) por vez; a bateria de testes tem de falhar."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = [ROOT / "app.py"] + sorted((ROOT / "pc").glob("*.py"))
MUTS = [
    ('                if r is not None and r["id"] not in claimed:\n                    e["row"] = r; claimed.add(r["id"])\n            # 3)', '                if False:\n                    e["row"] = r; claimed.add(r["id"])\n            # 3)'),
    ('                if len(cands) == 1 and rest_n.get(t) == 1:', '                if len(cands) >= 1:'),
    ('                if len(cands) == 1 and rest_n.get(t) == 1:', '                if len(cands) == 1:'),
    ('                if not t or t == key(pretty_title(e["p"].name)):', '                if not t:'),
    ('                    if changed:   # conteudo novo', '                    if False:   # conteudo novo'),
    ('                    while gid in used_ids:', '                    while False:'),
    ('abort(400, "Nenhum arquivo enviado.")\n        known = {r["sha"] or r["id"] for r in', 'abort(400, "Nenhum arquivo enviado.")\n        known = {r["id"] for r in'),
    ('"code": 502}), 502\n        known = {r["sha"] or r["id"] for r in', '"code": 502}), 502\n        known = {r["id"] for r in'),
    ('                if sha in seen_sha:\n                    continue', '                if False:\n                    continue'),
    ('        if not (u["is_admin"] or u["curator"]):\n            abort(403)', '        if False:\n            abort(403)'),
    ('        u = need_rater()\n        game_row(gid)', '        u = need_user()\n        game_row(gid)'),
    ('        if level == "nao_testado":\n            db().execute("DELETE FROM compat', '        if False:\n            db().execute("DELETE FROM compat'),
    ('core = j.get("core", "nativo")\n        if core not in CORES:', 'core = j.get("core", "nativo")\n        if False:'),
    ('or "nativo")\n        if core not in CORES:', 'or "nativo")\n        if False:'),
    ('.strip()[:200]', '.strip()'),
    ('new_cur = bool(j["curator"]) if "curator" in j else bool(u["curator"])', 'new_cur = bool(u["curator"])'),
    ('"tags": [t for t in (r["tags"] or "").split(",") if t],', '"tags": [],'),
    ('r = db().execute("SELECT * FROM collections WHERE id=? AND user_id=?", (cid, uid)).fetchone()', 'r = db().execute("SELECT * FROM collections WHERE id=?", (cid,)).fetchone()'),
    ('INSERT OR IGNORE INTO collection_games', 'INSERT OR REPLACE INTO collection_games'),
    ('SELECT 1 FROM collections WHERE user_id=? AND name=? COLLATE NOCASE", (u["id"], name)', 'SELECT 1 FROM collections WHERE user_id=? AND name=?", (u["id"], name)'),
    ('if not name or len(name) > 40:', 'if not name:'),
    ('        while final.exists():', '        while False:'),
    ('        if gid in known_ids:\n            return "repetido", name', '        if False:\n            return "repetido", name'),
    ('return "png" if im.format == "PNG" and im.size == (160, 205) else None', 'return "png"'),
    ('base = re.sub(r"[^A-Za-z0-9 ._-]", "_", Path(name.replace("\\\\", "/")).name).strip(" .")', 'base = name'),
    ('        need_admin()\n        root = Path(app.config["CARTS"])\n        if not root.is_dir() or not os.access', '        need_user()\n        root = Path(app.config["CARTS"])\n        if not root.is_dir() or not os.access'),
    ('        if sig == watch_state["sig"]:\n            return False', '        if True:\n            return False'),
    # (o teste do tamanho declarado no zip e so protecao contra zip-bomba; o store_cart ja recusa > 1 MB: mutacao equivalente)
    ('                        if r["title_manual"]:   # nome', '                        if False:   # nome'),
    ('db().execute("UPDATE games SET title=?, author=?, title_manual=1 WHERE id=?"', 'db().execute("UPDATE games SET title=?, author=?, title_manual=0 WHERE id=?"'),
    ('if len(title) > 80 or len(author) > 60:', 'if False:'),
    ('        need_admin()\n        r = game_row(gid)\n        j = body()\n        title', '        need_user()\n        r = game_row(gid)\n        j = body()\n        title'),
    ('return (t or pretty_title(p.name)), a', 'return pretty_title(p.name), a'),
    ('                    if r["meta_v"] < META_V or changed:', '                    if changed:'),
    ('"author": r["author"], ', ''),
    ('        if "author" not in cols:', '        if False:'),
    ('fut = ["-accept_future", "1"]', 'fut = []'),
    ('if "future version" in log:', 'if False:'),
    ('inject = FRAME_CSS + FRAME_JS', 'inject = FRAME_JS'),
    ('if request.method in ("POST", "PUT", "PATCH", "DELETE") and request.headers.get("X-PC") != "1":', 'if False:'),
    ('if user_count() > 0:\n            abort(403, "O PicoCluster', 'if False:\n            abort(403, "O PicoCluster'),
    ('and admins_left(excluding=uid) == 0', 'and False'),
    ('if not u["active"]:\n            abort(403, "Conta inativa', 'if False:\n            abort(403, "Conta inativa'),
    ('if u is None or not u["active"]:', 'if u is None:'),
    ('and not j.get("force")', 'and False'),
    ('LIMIT ?)",', 'LIMIT 99)",'),
    ('sec = max(0, min(sec, 600))', 'sec = max(0, sec)'),
    ('need_admin()\n        j = body()\n        uid = make_user', 'need_user()\n        j = body()\n        uid = make_user'),
    ('"SELECT * FROM saves WHERE user_id=? AND game_id=?", (u["id"], gid)).fetchone()\n        if r is None:\n            return jsonify({"exists": False})', '"SELECT * FROM saves WHERE game_id=?", (gid,)).fetchone()\n        if r is None:\n            return jsonify({"exists": False})'),
    ('n >= 5 else 0', 'n >= 500 else 0'),
    ('len(pw) < 6', 'len(pw) < 1'),
    ('need_user()\n        gid = request.args.get("g", "")\n        game_row(gid)\n        if not export_ready(gid):\n            abort(404, "Jogo ainda', 'gid = request.args.get("g", "")\n        game_row(gid)\n        if not export_ready(gid):\n            abort(404, "Jogo ainda'),
    # pequenos demais para ser jogo (16 mil cartuchos), lista comprimida, save reenviado igual
    ('return t is not None and 0 <= t < mn', 'return t is not None and 0 <= t <= mn'),
    ('return t is not None and 0 <= t < mn', 'return t is not None and t < mn'),
    ('                if r["id"] not in keep:\n                    continue', '                if True:\n                    continue'),
    ('w, a = ("", ()) if uid is None else (" AND user_id=?", (uid,))', 'w, a = ("", ())'),
    ('alvo = [r for r in rows if pequeno(r, mn) and r["id"] not in prot]', 'alvo = [r for r in rows if pequeno(r, mn)]'),
    ('        if not p.exists():\n            return p', '        if True:\n            return p'),
    ('if hashlib.sha1(p.read_bytes()).hexdigest()[:12] in peq_sha:', 'if False:'),
    ('mover(p, root / p.relative_to(base))', 'mover(p, root / p.name)'),
    ('shutil.rmtree(descartados_dir(), ignore_errors=True)', 'pass'),
    ('        need_admin()\n        mn = ler_min(request.args', '        need_user()\n        mn = ler_min(request.args'),
    ('        need_admin()\n        mn = ler_min(body()', '        need_user()\n        mn = ler_min(body()'),
    ('        need_admin()\n        root = Path(app.config["CARTS"])\n        if not root.is_dir() or not os.access(root, os.W_OK):\n            abort(409, "A pasta de cartuchos esta somente leitura. Rode o instalador novo para liberar.")\n        mn', '        need_user()\n        root = Path(app.config["CARTS"])\n        if not root.is_dir() or not os.access(root, os.W_OK):\n            abort(409, "A pasta de cartuchos esta somente leitura. Rode o instalador novo para liberar.")\n        mn'),
    ('        need_admin()\n        n = len(arquivos_descartados())', '        need_user()\n        n = len(arquivos_descartados())'),
    ('if v < 0 or v > 8192:', 'if False:'),
    ('set_setting("min_tokens", str(mn))', 'pass'),
    ('t, a, tags, tokens = "", "", [], 0', 't, a, tags, tokens = "", "", [], -1'),
    ('rows = ctx.visiveis(db().execute("SELECT * FROM games WHERE present=1 ORDER BY title COLLATE NOCASE").fetchall(), u["id"])', 'rows = db().execute("SELECT * FROM games WHERE present=1 ORDER BY title COLLATE NOCASE").fetchall()'),
    ('ids = sorted(r["id"] for r in ctx.visiveis(rows.values(), uid))', 'ids = sorted(rows)'),
    ('if g2 is not None and ctx.pequeno(g2, mn):', 'if False:'),
    ('if len(raw) >= 16384:', 'if len(raw) >= 0:'),
    ('and "gzip" in request.headers.get("Accept-Encoding", "")', ''),
    ('        if cur is not None and cur["data"] == raw:\n            # mesmo', '        if False:\n            # mesmo'),
    ('"UPDATE games SET title=?, author=?, tags=?, tokens=?, meta_v=? WHERE id=?"', '"UPDATE games SET title=?, author=?, tags=?, meta_v=? WHERE id=? AND ?>-9"'),
    # musica: todas do cartucho, sorteio que evita as recentes, repeticao
    ('            if j["music_repeat"] not in (0, 1, 2, 3, 5):', '            if False:'),
    ('            prefs["music_repeat"] = j["music_repeat"]', '            pass'),
    ('        rows = [r for r in todos if r["id"] not in evitar]', '        rows = list(todos)'),
    ('        while not rows and k > 1:', '        while not rows and k > 0:'),
    ('                a["songs"] = cartinfo.songs(a)', '                a["songs"] = []'),
]
# python tests/mutar_app.py 50  -> so da 50a em diante;  python tests/mutar_app.py 1:3  -> so a 1a e a 2a
_ini, _, _fim = (sys.argv[1] if len(sys.argv) > 1 else "0").partition(":")
FAIXA = slice(int(_ini), int(_fim) if _fim else None)
orig = {f: f.read_text() for f in FILES}
survivors = []
try:
    for old, new in MUTS[FAIXA]:
        onde = [f for f in FILES if orig[f].count(old) == 1]
        if len(onde) != 1 or sum(orig[f].count(old) for f in FILES) != 1:
            print("TRECHO NAO ACHADO (ajuste a mutacao):", old[:60].replace("\n", " "))
            survivors.append(old)
            continue
        f = onde[0]
        f.write_text(orig[f].replace(old, new))
        try:
            r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", str(ROOT / "tests" / "test_app.py")],
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        finally:
            f.write_text(orig[f])
        if r.returncode == 0:
            print("SOBREVIVEU:", old[:70].replace("\n", " "))
            survivors.append(old)
        else:
            print("pega:", old[:70].replace("\n", " "), "(" + f.name + ")")
finally:
    for f in FILES:
        f.write_text(orig[f])
sys.exit(1 if survivors else 0)
