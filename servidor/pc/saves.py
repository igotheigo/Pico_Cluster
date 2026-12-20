"""PicoCluster - saves por usuario e jogo (com copias de seguranca e conflito).
Parte do servidor (antes tudo no create_app do app.py). registrar(ctx) cria as rotas e funcoes desta parte;
no comeco, os nomes que ela usa das partes registradas ANTES (ctx.nome); ctx.nome no meio do codigo = parte registrada DEPOIS.
No fim, ctx.nome = nome para o que as outras partes usam."""
from .comum import *  # noqa: F401,F403


def registrar(ctx):
    app = ctx.app
    body = ctx.body
    db = ctx.db
    game_row = ctx.game_row
    need_user = ctx.need_user

    # ---------------- saves por usuario e jogo ----------------
    def valid_save(j):
        files = j.get("files")
        if not isinstance(files, list) or len(files) > 500:
            abort(400, "Save invalido.")
        for f in files:
            if not isinstance(f, dict) or not isinstance(f.get("path"), str):
                abort(400, "Save invalido.")
        return {"db": str(j.get("db", ""))[:200], "files": files}

    @app.get("/api/games/<gid>/save")
    def save_get(gid):
        u = need_user()
        game_row(gid)
        r = db().execute("SELECT * FROM saves WHERE user_id=? AND game_id=?", (u["id"], gid)).fetchone()
        if r is None:
            return jsonify({"exists": False})
        d = json.loads(r["data"])
        return jsonify({"exists": True, "updated_at": r["updated_at"], "db": d["db"], "files": d["files"]})

    @app.put("/api/games/<gid>/save")
    def save_put(gid):
        u = need_user()
        game_row(gid)
        j = body()
        d = valid_save(j)
        raw = json.dumps(d)
        if len(raw) > MAX_SAVE_BYTES:
            abort(413, "Save grande demais.")
        cur = db().execute("SELECT * FROM saves WHERE user_id=? AND game_id=?", (u["id"], gid)).fetchone()
        base = j.get("base_updated_at") or 0
        if cur is not None and cur["data"] == raw:
            # mesmo conteudo do servidor: nao e conflito (ex.: o aparelho reenviou um save que ja tinha chegado, porque o app
            # fechou antes da resposta) -- responde ok e o aparelho tira da fila sem perguntar nada
            return jsonify({"ok": True, "updated_at": cur["updated_at"], "unchanged": True})
        if cur is not None and cur["updated_at"] > float(base) + 1e-6 and not j.get("force"):
            return jsonify({"error": "O servidor tem um save mais novo.", "code": 409, "server_updated_at": cur["updated_at"]}), 409
        if cur is not None:
            db().execute("INSERT INTO save_backups(user_id,game_id,updated_at,data) VALUES(?,?,?,?)",
                         (u["id"], gid, cur["updated_at"], cur["data"]))
            db().execute("DELETE FROM save_backups WHERE user_id=? AND game_id=? AND id NOT IN "
                         "(SELECT id FROM save_backups WHERE user_id=? AND game_id=? ORDER BY id DESC LIMIT ?)",
                         (u["id"], gid, u["id"], gid, KEEP_BACKUPS))
        now = time.time()
        db().execute("INSERT INTO saves(user_id,game_id,updated_at,data) VALUES(?,?,?,?) "
                     "ON CONFLICT(user_id,game_id) DO UPDATE SET updated_at=excluded.updated_at,data=excluded.data",
                     (u["id"], gid, now, raw))
        db().commit()
        return jsonify({"ok": True, "updated_at": now})

    @app.get("/api/games/<gid>/save/backups")
    def save_backups(gid):
        u = need_user()
        game_row(gid)
        rows = db().execute("SELECT id,updated_at,length(data) size FROM save_backups WHERE user_id=? AND game_id=? ORDER BY id DESC",
                            (u["id"], gid)).fetchall()
        return jsonify({"backups": [dict(r) for r in rows]})

    @app.post("/api/games/<gid>/save/restore/<int:bid>")
    def save_restore(gid, bid):
        u = need_user()
        game_row(gid)
        b = db().execute("SELECT * FROM save_backups WHERE id=? AND user_id=? AND game_id=?", (bid, u["id"], gid)).fetchone()
        if b is None:
            abort(404)
        cur = db().execute("SELECT * FROM saves WHERE user_id=? AND game_id=?", (u["id"], gid)).fetchone()
        if cur is not None:
            db().execute("INSERT INTO save_backups(user_id,game_id,updated_at,data) VALUES(?,?,?,?)",
                         (u["id"], gid, cur["updated_at"], cur["data"]))
        now = time.time()
        db().execute("INSERT INTO saves(user_id,game_id,updated_at,data) VALUES(?,?,?,?) "
                     "ON CONFLICT(user_id,game_id) DO UPDATE SET updated_at=excluded.updated_at,data=excluded.data",
                     (u["id"], gid, now, b["data"]))
        db().commit()
        return jsonify({"ok": True, "updated_at": now})

    @app.get("/api/me/saves.zip")
    def saves_zip():
        u = need_user()
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            rows = db().execute("SELECT s.game_id, s.data, g.title FROM saves s JOIN games g ON g.id=s.game_id WHERE s.user_id=?",
                                (u["id"],)).fetchall()
            for r in rows:
                d = json.loads(r["data"])
                safe = re.sub(r"[^A-Za-z0-9 ._-]", "_", r["title"]) or r["game_id"]
                for f in d["files"]:
                    if f.get("b64") is None:
                        continue
                    p = re.sub(r"[^A-Za-z0-9 ._/-]", "_", f["path"]).strip("/").replace("..", "_")
                    z.writestr("%s/%s" % (safe, p), base64.b64decode(f["b64"]))
        buf.seek(0)
        return send_file(buf, mimetype="application/zip", as_attachment=True, download_name="picocluster-saves.zip")
    return
