"""PicoCluster - o que so o app da TV (android-tv/) usa: a biblioteca em paginas, ja filtrada e em ordem, e as colecoes com capa.
A TV nunca recebe os milhares de jogos de uma vez. Parte do servidor: registrar(ctx) cria as rotas (ver ESTRUTURA.md)."""
from .comum import *  # noqa: F401,F403
from .jogos import ordem_az


def registrar(ctx):
    app, db, need_user, game_json = ctx.app, ctx.db, ctx.need_user, ctx.game_json

    def jogos_do(u):
        return ctx.visiveis(db().execute("SELECT * FROM games WHERE present=1").fetchall(), u["id"])

    @app.get("/api/tv/jogos")
    def tv_jogos():
        """?de=0&n=60&q=texto&f=filtro. Filtros: fav, top, tag:mouse|2p|save|multi, cmp:perfeito|falhas|nao_funciona, st:<status>, col:<id>."""
        u = need_user()
        try:
            de, n = max(0, int(request.args.get("de", 0))), max(1, min(200, int(request.args.get("n", 60))))
        except ValueError:
            abort(400)
        q, f = request.args.get("q", "").strip().lower(), request.args.get("f", "")
        ug, cm, rows = ctx.user_games_map(u["id"]), ctx.compat_map(), jogos_do(u)
        tipo, _, val = f.partition(":")
        ranks = {}
        if tipo == "fav":
            rows = [r for r in rows if (ug.get(r["id"]) or {}).get("favorite")]
        elif tipo == "top":
            ranks = ctx.top_ranks(rows)
            rows = [r for r in rows if r["id"] in ranks]
        elif tipo == "tag":
            rows = [r for r in rows if val in (r["tags"] or "").split(",")]
        elif tipo == "cmp":
            rows = [r for r in rows if any(c["level"] == val for c in cm.get(r["id"], {}).values())]
        elif tipo == "st":
            rows = [r for r in rows if (ug.get(r["id"]) or {}).get("status") == val]
        elif tipo == "col":
            ids = {x["game_id"] for x in db().execute("SELECT cg.game_id FROM collection_games cg JOIN collections c ON c.id=cg.collection_id WHERE c.user_id=? AND c.id=?", (u["id"], val))}
            rows = [r for r in rows if r["id"] in ids]
        elif f:
            abort(400, "Filtro desconhecido.")
        if q:
            limpa = lambda s: "".join(c for _, c in ordem_az(s))      # noqa: E731  (sem acento nem maiuscula: "agua" acha "Água")
            q = limpa(q)
            rows = [r for r in rows if q in limpa(r["title"] + " " + (r["author"] or ""))]
        rows = sorted(rows, key=(lambda r: ranks[r["id"]]) if ranks else (lambda r: ordem_az(r["title"])))
        out = {"total": len(rows), "jogos": [dict(game_json(r, ug.get(r["id"]), cm), top=ranks.get(r["id"])) for r in rows[de:de + n]]}
        if de == 0 and not ranks:      # letra -> posicao do primeiro jogo com ela
            ix = {}
            for i, r in enumerate(rows):
                k = (ordem_az(r["title"]) or [(0, "#")])[0]
                ix.setdefault(k[1].upper() if k[0] == 2 and k[1] < "{" else "#", i)
            out["indice"] = ix
        return jsonify(out)

    @app.get("/api/tv/colecoes")
    def tv_colecoes():
        """[{id, nome, jogos, capa: {id, v}}]: a capa e a do primeiro jogo da colecao."""
        u = need_user()
        vis = {r["id"]: r for r in jogos_do(u)}
        out = []
        for c in db().execute("SELECT * FROM collections WHERE user_id=? ORDER BY name COLLATE NOCASE", (u["id"],)).fetchall():
            ids = [x["game_id"] for x in db().execute("SELECT game_id FROM collection_games WHERE collection_id=? ORDER BY added_at", (c["id"],)) if x["game_id"] in vis]
            r = vis[ids[0]] if ids else None
            out.append({"id": c["id"], "nome": c["name"], "jogos": len(ids), "ids": ids, "capa": {"id": r["id"], "v": r["sha"] or r["id"]} if r else None})
        return jsonify({"colecoes": out})

    @app.get("/tv.apk")
    def tv_apk():
        """App da TV (pasta android-tv/): endereco curto para o Downloader. Sem login, como o /app.apk: nao tem nada do PICO-8 nem da conta."""
        p = HERE / "static" / "PicoClusterTV.apk"
        if not p.is_file():
            abort(404)
        return send_file(p, mimetype="application/vnd.android.package-archive", as_attachment=True, download_name="PicoClusterTV.apk", max_age=0)
