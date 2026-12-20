"""Mutacao: estraga UM ponto do servidor (app.py e pc/*.py) por vez; a bateria de testes tem de falhar."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = [ROOT / "app.py"] + sorted((ROOT / "pc").glob("*.py"))
MUTS = [
    ('                if r is not None and r["id"] not in claimed:\n                    e["row"] = r; claimed.add(r["id"])\n            # 3)', '                if False:\n                    e["row"] = r; claimed.add(r["id"])\n            # 3)'),
    ('                if len(cands) == 1 and len(twins) == 1:', '                if len(cands) >= 1:'),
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
]
orig = {f: f.read_text() for f in FILES}
survivors = []
try:
    for old, new in MUTS:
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
