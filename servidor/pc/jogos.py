"""PicoCluster - jogos da conta: musicas, compatibilidade, colecoes, favoritos/status/notas, tempo de jogo.
Parte do servidor (antes tudo no create_app do app.py). registrar(ctx) cria as rotas e funcoes desta parte;
no comeco, os nomes que ela usa das partes registradas ANTES (ctx.nome); ctx.nome no meio do codigo = parte registrada DEPOIS.
No fim, ctx.nome = nome para o que as outras partes usam."""
import functools
import unicodedata

from .comum import *  # noqa: F401,F403


@functools.lru_cache(maxsize=65536)      # a TV pede a lista em ordem a cada pagina
def ordem_az(t):
    """Ordem alfabetica como a da pagina (pt-BR): sem ligar para acento nem maiuscula; sinais antes dos numeros, numeros antes das letras."""
    t = "".join(c for c in unicodedata.normalize("NFKD", t or "") if not unicodedata.combining(c)).casefold()
    return tuple((2 if c.isalpha() else 1 if c.isdigit() else 0, c) for c in t)


def registrar(ctx):
    app = ctx.app
    data = ctx.data
    body = ctx.body
    compat_map = ctx.compat_map
    db = ctx.db
    game_json = ctx.game_json
    game_row = ctx.game_row
    need_rater = ctx.need_rater
    need_user = ctx.need_user
    user_games_map = ctx.user_games_map

    # ---------------- musicas dos cartuchos (mini-player do lobby) ----------------
    audio_cache = {}

    @app.get("/api/games/<gid>/audio")
    def game_audio(gid):
        need_user()
        r = game_row(gid)
        key = r["sha"] or r["id"]
        if key not in audio_cache:
            try:
                a = cartinfo.read_audio(Path(app.config["CARTS"]) / r["relpath"])
                a["song"] = cartinfo.best_song(a)   # a mais longa (aparelhos com a versao antiga do app usam esta)
                a["songs"] = cartinfo.songs(a)      # todas as que servem: o mini-player sorteia entre elas
                audio_cache[key] = a
            except Exception:
                abort(404, "Nao consegui ler o som deste cartucho.")
            if len(audio_cache) > 64:
                audio_cache.pop(next(iter(audio_cache)))
        resp = jsonify(audio_cache[key])
        resp.headers["Cache-Control"] = "private, max-age=86400"
        return resp

    @app.get("/api/music/pick")
    def music_pick():
        u = need_user()
        evitar = [x for x in request.args.get("not", "").split(",") if x][:40]   # o atual e os ultimos tocados (o aparelho manda)
        todos = [r for r in ctx.visiveis(db().execute("SELECT id, title, author, tags, tokens FROM games WHERE present=1").fetchall(), u["id"])
                 if "musica" in (r["tags"] or "").split(",")]
        rows = [r for r in todos if r["id"] not in evitar]
        k = len(evitar)
        while not rows and k > 1:   # todos tocaram ha pouco: libera o que tocou ha mais tempo (o atual, evitar[0], nunca)
            k -= 1
            rows = [r for r in todos if r["id"] not in evitar[:k]]
        if not rows:
            return jsonify({"game": None})
        r = random.choice(rows)
        return jsonify({"game": {"id": r["id"], "title": r["title"], "author": r["author"]}})

    # ---------------- compatibilidade (admin ou curador avalia; todos veem) ----------------
    # A avaliacao do PICO-8 oficial fica guardada com a VERSAO ("p8-0.2.6b"), nunca como "nativo": o "nativo" e sempre a
    # versao mais nova instalada e muda quando chega uma versao nova (a avaliacao iria junto, errada).
    def chave_compat(core):
        if core == "nativo":
            v = ctx.versao_de("nativo")
            return "p8-" + v["ver"] if v else "nativo"
        return core

    def migrar_compat_nativo():
        """Uma vez: avaliacoes antigas guardadas como "nativo" passam para a versao que era usada quando foram feitas.
        Inicio de uso de cada versao = a 1a exportacao com ela (pasta data/exports/<versao>/<jogo> mais antiga).
        Avaliacao feita antes disso (ou sem nenhuma exportacao) = a versao mais antiga instalada."""
        vs = ctx.versoes()
        if not vs:
            return
        c = sqlite3.connect(str(data / "picocluster.db"), timeout=15)
        c.row_factory = sqlite3.Row
        try:
            if c.execute("SELECT value FROM settings WHERE key='compat_por_versao'").fetchone():
                return
            inicio = []
            for v in vs:
                dirs = [d for d in (data / "exports" / v["ver"]).glob("*") if d.is_dir()]
                if dirs:
                    inicio.append((min(d.stat().st_mtime for d in dirs), v["ver"]))
            inicio.sort()
            mais_antiga = vs[-1]["ver"]
            for r in c.execute("SELECT * FROM compat WHERE core='nativo'").fetchall():
                ver = mais_antiga
                for t, vv in inicio:
                    if r["updated_at"] >= t:
                        ver = vv
                c.execute("INSERT OR IGNORE INTO compat(game_id,core,level,note,updated_by,updated_at) VALUES(?,?,?,?,?,?)",
                          (r["game_id"], "p8-" + ver, r["level"], r["note"], r["updated_by"], r["updated_at"]))
                c.execute("DELETE FROM compat WHERE game_id=? AND core='nativo'", (r["game_id"],))
            c.execute("INSERT OR REPLACE INTO settings(key,value) VALUES('compat_por_versao','1')")
            c.commit()
        finally:
            c.close()

    try:
        migrar_compat_nativo()
    except Exception as e:  # nao impedir o servidor de subir
        app.logger.warning("compat: migracao: %s", e)
    @app.put("/api/games/<gid>/compat")
    def game_compat(gid):
        u = need_rater()
        game_row(gid)
        j = body()
        core = j.get("core", "nativo")
        if not ctx.core_ok(core):
            abort(400, "Emulador desconhecido.")
        core = chave_compat(core)
        level = j.get("level")
        note = re.sub(r"\s+", " ", str(j.get("note") or "")).strip()[:200]
        if level == "nao_testado":
            db().execute("DELETE FROM compat WHERE game_id=? AND core=?", (gid, core))
        elif level in COMPAT_LEVELS:
            db().execute("INSERT INTO compat(game_id,core,level,note,updated_by,updated_at) VALUES(?,?,?,?,?,?) "
                         "ON CONFLICT(game_id,core) DO UPDATE SET level=excluded.level,note=excluded.note,updated_by=excluded.updated_by,"
                         "updated_at=excluded.updated_at", (gid, core, level, note, u["id"], time.time()))
        else:
            abort(400, "Avaliacao invalida.")
        db().commit()
        return jsonify({"ok": True, "compat": compat_map().get(gid, {})})

    # ---------------- colecoes do usuario ----------------
    def coll_row(cid, uid):
        r = db().execute("SELECT * FROM collections WHERE id=? AND user_id=?", (cid, uid)).fetchone()
        if r is None:
            abort(404, "Colecao nao encontrada.")
        return r

    def coll_name(j):
        name = re.sub(r"\s+", " ", str(j.get("name") or "")).strip()
        if not name or len(name) > 40:
            abort(400, "Nome da colecao: 1 a 40 caracteres.")
        return name

    @app.get("/api/collections")
    def colls_list():
        u = need_user()
        out = []
        for r in db().execute("SELECT * FROM collections WHERE user_id=? ORDER BY name COLLATE NOCASE", (u["id"],)):
            ids = [x["game_id"] for x in db().execute("SELECT game_id FROM collection_games WHERE collection_id=? ORDER BY added_at", (r["id"],))]
            out.append({"id": r["id"], "name": r["name"], "games": ids})
        return jsonify({"collections": out})

    @app.post("/api/collections")
    def colls_create():
        u = need_user()
        name = coll_name(body())
        if db().execute("SELECT 1 FROM collections WHERE user_id=? AND name=? COLLATE NOCASE", (u["id"], name)).fetchone():
            abort(409, "Voce ja tem uma colecao com esse nome.")
        if db().execute("SELECT COUNT(*) c FROM collections WHERE user_id=?", (u["id"],)).fetchone()["c"] >= 100:
            abort(400, "Limite de 100 colecoes.")
        cur = db().execute("INSERT INTO collections(user_id,name,created_at) VALUES(?,?,?)", (u["id"], name, time.time()))
        db().commit()
        return jsonify({"ok": True, "id": cur.lastrowid, "name": name})

    @app.patch("/api/collections/<int:cid>")
    def colls_rename(cid):
        u = need_user()
        coll_row(cid, u["id"])
        name = coll_name(body())
        if db().execute("SELECT 1 FROM collections WHERE user_id=? AND name=? COLLATE NOCASE AND id<>?", (u["id"], name, cid)).fetchone():
            abort(409, "Voce ja tem uma colecao com esse nome.")
        db().execute("UPDATE collections SET name=? WHERE id=?", (name, cid))
        db().commit()
        return jsonify({"ok": True})

    @app.delete("/api/collections/<int:cid>")
    def colls_delete(cid):
        u = need_user()
        coll_row(cid, u["id"])
        db().execute("DELETE FROM collection_games WHERE collection_id=?", (cid,))
        db().execute("DELETE FROM collections WHERE id=?", (cid,))
        db().commit()
        return jsonify({"ok": True})

    @app.put("/api/collections/<int:cid>/games/<gid>")
    def colls_add(cid, gid):
        u = need_user()
        coll_row(cid, u["id"]); game_row(gid)
        db().execute("INSERT OR IGNORE INTO collection_games(collection_id,game_id,added_at) VALUES(?,?,?)", (cid, gid, time.time()))
        db().commit()
        return jsonify({"ok": True})

    @app.delete("/api/collections/<int:cid>/games/<gid>")
    def colls_remove(cid, gid):
        u = need_user()
        coll_row(cid, u["id"])
        db().execute("DELETE FROM collection_games WHERE collection_id=? AND game_id=?", (cid, gid))
        db().commit()
        return jsonify({"ok": True})

    @app.get("/api/games/<gid>/cover")
    def game_cover(gid):
        need_user()
        r = game_row(gid)
        if r["kind"] == "png":
            f = Path(app.config["CARTS"]) / r["relpath"]
            if f.is_file():
                resp = send_file(f, mimetype="image/png", max_age=86400)
                return resp
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 160 205" shape-rendering="crispEdges">'
               '<rect width="160" height="205" fill="#1d2b53"/><rect x="16" y="16" width="128" height="128" fill="#000"/>'
               '<rect x="24" y="24" width="16" height="16" fill="#ff004d"/><rect x="120" y="120" width="16" height="16" fill="#29adff"/>'
               '</svg>')
        return Response(svg, mimetype="image/svg+xml", headers={"Cache-Control": "max-age=86400"})

    @app.get("/api/games/<gid>/download")
    def game_download(gid):
        need_user()
        r = game_row(gid)
        f = Path(app.config["CARTS"]) / r["relpath"]
        if not f.is_file():
            abort(404)
        return send_file(f, as_attachment=True, download_name=Path(r["relpath"]).name)

    @app.put("/api/games/<gid>/state")
    def game_state(gid):
        u = need_user()
        game_row(gid)
        j = body()
        cur = db().execute("SELECT * FROM user_games WHERE user_id=? AND game_id=?", (u["id"], gid)).fetchone()
        fav = int(bool(j["favorite"])) if "favorite" in j else (cur["favorite"] if cur else 0)
        st = j["status"] if "status" in j else (cur["status"] if cur else "")
        if st not in STATUSES + ("",):
            abort(400, "Status invalido.")
        notes = str(j["notes"])[:2000] if "notes" in j else (cur["notes"] if cur else "")
        core = j["core"] if "core" in j else ((cur["core"] if cur else "") or "nativo")
        if not ctx.core_ok(core):
            abort(400, "Emulador invalido.")
        db().execute("INSERT INTO user_games(user_id,game_id,favorite,status,notes,core) VALUES(?,?,?,?,?,?) "
                     "ON CONFLICT(user_id,game_id) DO UPDATE SET favorite=excluded.favorite,status=excluded.status,notes=excluded.notes,"
                     "core=excluded.core", (u["id"], gid, fav, st, notes, "" if core == "nativo" else core))
        db().commit()
        return jsonify({"ok": True})

    @app.post("/api/games/<gid>/playtime")
    def game_playtime(gid):
        u = need_user()
        game_row(gid)
        try:
            sec = int(body().get("seconds", 0))
        except (TypeError, ValueError):
            abort(400)
        sec = max(0, min(sec, 600))
        today = date.today().isoformat()
        db().execute("INSERT INTO user_games(user_id,game_id,seconds,last_played,status) VALUES(?,?,?,?,'jogando') "
                     "ON CONFLICT(user_id,game_id) DO UPDATE SET seconds=seconds+excluded.seconds,last_played=excluded.last_played,"
                     "status=CASE WHEN status='' THEN 'jogando' ELSE status END",
                     (u["id"], gid, sec, time.time()))
        db().execute("INSERT INTO play_days(user_id,game_id,day,seconds) VALUES(?,?,?,?) "
                     "ON CONFLICT(user_id,game_id,day) DO UPDATE SET seconds=seconds+excluded.seconds",
                     (u["id"], gid, today, sec))
        db().commit()
        return jsonify({"ok": True})

    @app.get("/api/lobby")
    def lobby():
        u = need_user()
        uid = u["id"]
        ug = user_games_map(uid)
        rows = {r["id"]: r for r in db().execute("SELECT * FROM games WHERE present=1")}
        tv = request.args.get("tv") == "1"
        cm = compat_map() if tv else None      # na TV a ficha abre com estes mesmos dados: precisa das avaliacoes

        def pack(ids):
            return [game_json(rows[i], ug.get(i), cm) for i in ids if i in rows]
        playing = sorted([i for i, v in ug.items() if v["status"] == "jogando"], key=lambda i: -ug[i]["last_played"])
        done = [i for i, v in ug.items() if v["status"] == "concluido"]
        backlog = [i for i, v in ug.items() if v["status"] == "quero_jogar"]
        recent = sorted([i for i, v in ug.items() if v["last_played"] > 0], key=lambda i: -ug[i]["last_played"])[:10]
        pick = None
        if rows:
            ids = sorted(r["id"] for r in ctx.visiveis(rows.values(), uid))
            if ids:
                pick = random.Random("%s:%s" % (date.today().isoformat(), uid)).choice(ids)
        today = db().execute("SELECT COALESCE(SUM(seconds),0) s FROM play_days WHERE user_id=? AND day=?",
                             (uid, date.today().isoformat())).fetchone()["s"]
        week = db().execute("SELECT COALESCE(SUM(seconds),0) s FROM play_days WHERE user_id=? AND day>=date('now','-6 days')",
                            (uid,)).fetchone()["s"]
        total = sum(v["seconds"] for v in ug.values())
        top = sorted(ug, key=lambda i: -ug[i]["seconds"])[:5]
        extra = {}
        if tv:      # Lobby da TV: tudo o que ele mostra, para a TV nao precisar da biblioteca inteira
            vis = ctx.visiveis(rows.values(), uid)
            az = sorted(vis, key=lambda r: ordem_az(r["title"]))[:30]
            extra = {"favoritos": pack([r["id"] for r in sorted((rows[i] for i, v in ug.items() if v["favorite"] and i in rows), key=lambda r: r["title"].lower())]),
                     "az": pack([r["id"] for r in az]), "jogos": len(vis), "meus": ctx.lista_meus(ug),
                     "marca": ctx.lista_marca(vis, cm)}
        return jsonify({**extra, "playing": pack(playing), "done": pack(done), "backlog": pack(backlog), "recent": pack(recent),
                        "daily_pick": pack([pick])[0] if pick else None,
                        "stats": {"today": today, "week": week, "total": total, "games_played": len([1 for v in ug.values() if v["seconds"] > 0]),
                                  "top": pack(top)}})
    return
