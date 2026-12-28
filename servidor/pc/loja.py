"""PicoCluster - Loja da Lexaloffle: Melhores, Novos, instalar, cartuchos extras e procura de atualizacoes (diaria as 3h).
Parte do servidor (antes tudo no create_app do app.py). registrar(ctx) cria as rotas e funcoes desta parte;
no comeco, os nomes que ela usa das partes registradas ANTES (ctx.nome); ctx.nome no meio do codigo = parte registrada DEPOIS.
No fim, ctx.nome = nome para o que as outras partes usam."""
from .comum import *  # noqa: F401,F403


def registrar(ctx):
    app = ctx.app
    body = ctx.body
    cart_meta = ctx.cart_meta
    check_cart = ctx.check_cart
    compat_map = ctx.compat_map
    data = ctx.data
    db = ctx.db
    game_json = ctx.game_json
    game_row = ctx.game_row
    need_admin = ctx.need_admin
    need_store = ctx.need_store
    need_user = ctx.need_user
    remember_store_name = ctx.remember_store_name
    scan_library = ctx.scan_library
    scan_lock = ctx.scan_lock
    store_cart = ctx.store_cart
    user_games_map = ctx.user_games_map

    # ---------------- filtro "Melhores": jogos da biblioteca que estao no top 50 dos destaques da Lexaloffle ----------------
    # Pedido do Igor: so os 50 primeiros (2 paginas da lista "featured"). Guardado em data/melhores.json e buscado de novo a cada
    # 12 h, em segundo plano (quem abre a biblioteca nao espera). Casamento: nome do arquivo igual ao id da Lexaloffle; senao mesmo
    # nome-base em qualquer versao (driftmania-5 x driftmania-6); senao titulo igual, so se for um unico jogo com esse titulo.
    TOP_N = 50
    top = {"running": False, "checked_at": 0, "items": []}
    top_lock = threading.Lock()
    top_file = data / "melhores.json"
    try:
        top.update({k: v for k, v in json.loads(top_file.read_text("utf-8")).items() if k in ("checked_at", "items")})
    except Exception:
        pass

    def refresh_top(fetch):
        try:
            items = []
            for page in (1, 2):
                items += bbs.list_carts("melhores", page, "", fetch=fetch)
                if len(items) >= TOP_N:
                    break
            items = [{"rank": i + 1, "lid": it["lid"], "title": it["title"]} for i, it in enumerate(items[:TOP_N])]
            with top_lock:
                top.update(items=items, checked_at=int(time.time()))
            tmpt = data / ".melhores.tmp"
            tmpt.write_text(json.dumps({"checked_at": top["checked_at"], "items": items}, ensure_ascii=False), "utf-8")
            os.replace(tmpt, top_file)
        except Exception as e:
            app.logger.warning("melhores: %s", e)
            with top_lock:
                top["checked_at"] = max(top["checked_at"], int(time.time()) - app.config["TOP_MAX_AGE"] + 1800)  # tenta de novo em 30 min
        finally:
            with top_lock:
                top["running"] = False

    def top_ranks(rows):
        start = False
        with top_lock:
            if not top["running"] and time.time() - top["checked_at"] > app.config["TOP_MAX_AGE"]:
                top["running"] = start = True
            items = list(top["items"])
        if start:
            if app.config["TOP_SYNC"]:
                refresh_top(bbs_fetch())
                with top_lock:
                    items = list(top["items"])
            else:
                threading.Thread(target=refresh_top, args=(bbs_fetch(),), daemon=True).start()
        if not items:
            return {}
        by_stem, by_base, by_title = {}, {}, {}
        for r in rows:
            stem = re.sub(r"\.p8(\.png)?$", "", Path(r["relpath"]).name, flags=re.I).lower()
            by_stem[stem] = r["id"]
            by_base.setdefault(bbs.base_lid(stem), []).append((lid_version(stem), r["id"]))
            by_title.setdefault(norm_title(r["title"]), []).append(r["id"])
        ranks = {}
        for it in items:
            gid = by_stem.get(it["lid"])
            if gid is None and by_base.get(bbs.base_lid(it["lid"])):
                gid = max(by_base[bbs.base_lid(it["lid"])])[1]
            if gid is None and norm_title(it["title"]) and len(by_title.get(norm_title(it["title"]), [])) == 1:
                gid = by_title[norm_title(it["title"])][0]
            if gid is not None and gid not in ranks:
                ranks[gid] = it["rank"]
        return ranks

    def lista_marca(rows, cm):
        """Marca da biblioteca como este usuario a ve: mudou a marca, a lista guardada na pagina da TV esta velha."""
        h = hashlib.sha1()
        for r in sorted(rows, key=lambda r: r["id"]):
            h.update(("%s|%s|%s|%s|%s|%s|%s\n" % (r["id"], r["sha"], r["title"], r["author"], r["tags"], r["kind"], r["title_manual"])).encode("utf-8", "replace"))
        h.update(json.dumps(cm, sort_keys=True).encode())
        with top_lock:
            h.update(str(top["checked_at"]).encode())
        return h.hexdigest()[:16]

    def lista_meus(ug):
        """O que e do usuario em cada jogo que ele usou: {id: [favorito, status, segundos, ultima vez, anotacoes, emulador]}."""
        return {i: [int(bool(v["favorite"])), v["status"] or "", v["seconds"] or 0, v["last_played"] or 0, v["notes"] or "", v["core"] or ""] for i, v in ug.items()}
    ctx.lista_marca, ctx.lista_meus, ctx.top_ranks = lista_marca, lista_meus, top_ranks

    @app.get("/api/games")
    def games_list():
        """A biblioteca inteira. Com ?leve=1 (TV box) vai sem repetir os nomes dos campos nem os valores vazios: com 16 mil jogos, 4 vezes
        menos texto para a TV ler. A pagina monta os mesmos jogos com isso (casca.js, montaLeve)."""
        u = need_user()
        ug = user_games_map(u["id"])
        rows = ctx.visiveis(db().execute("SELECT * FROM games WHERE present=1 ORDER BY title COLLATE NOCASE").fetchall(), u["id"])
        cm = compat_map()
        ranks = top_ranks(rows)
        if request.args.get("leve") == "1":
            with top_lock:
                meta = {"checked_at": top["checked_at"], "running": top["running"]}
            return jsonify({"marca": lista_marca(rows, cm), "top": meta, "compat": cm, "meus": lista_meus(ug), "ranks": ranks,
                            "jogos": [[r["id"], r["title"], r["author"] or "", r["sha"] or "", r["tags"] or "", r["kind"], int(bool(r["title_manual"])), r["added_at"]] for r in rows]})
        games = []
        for r in rows:
            j = game_json(r, ug.get(r["id"]), cm)
            j["top"] = ranks.get(r["id"])
            games.append(j)
        with top_lock:
            meta = {"checked_at": top["checked_at"], "running": top["running"]}
        return jsonify({"games": games, "top": meta})

    @app.get("/api/games/<gid>")
    def game_get(gid):
        u = need_user()
        r = game_row(gid)
        ug = user_games_map(u["id"]).get(gid)
        j = game_json(r, ug, compat_map())
        j["exported"] = ctx.export_ready(gid, ctx.versao_de(j["core"]))
        j["top"] = top_ranks(db().execute("SELECT id, relpath, title FROM games WHERE present=1").fetchall()).get(gid)
        return jsonify(j)

    @app.patch("/api/admin/games/<gid>")
    def admin_rename(gid):
        """Renomeia (titulo e autor). Titulo vazio = volta ao nome automatico (lido do cartucho ou do arquivo)."""
        need_admin()
        r = game_row(gid)
        j = body()
        title = re.sub(r"\s+", " ", str(j.get("title") or "")).strip()
        author = re.sub(r"\s+", " ", str(j.get("author") or "")).strip()
        if len(title) > 80 or len(author) > 60:
            abort(400, "Nome grande demais (titulo ate 80, autor ate 60 caracteres).")
        if title:
            db().execute("UPDATE games SET title=?, author=?, title_manual=1 WHERE id=?", (title, author, gid))
        else:
            t, a, tg, tk = cart_meta(Path(app.config["CARTS"]) / r["relpath"])
            db().execute("UPDATE games SET title=?, author=?, tags=?, tokens=?, title_manual=0, meta_v=? WHERE id=?",
                         (t, a, tg, tk, META_V, gid))
        db().commit()
        g2 = db().execute("SELECT * FROM games WHERE id=?", (gid,)).fetchone()
        return jsonify({"ok": True, "title": g2["title"], "author": g2["author"], "manual": bool(g2["title_manual"])})

    # ---------------- Loja (Lexaloffle) e cartuchos extras ----------------
    def lib_index():
        """{nome-do-arquivo-sem-extensao: id} e {nome-base-sem-versao: [(versao, nome, id)]} da biblioteca."""
        by_stem, by_base = {}, {}
        for r in db().execute("SELECT id, relpath FROM games WHERE present=1"):
            stem = re.sub(r"\.p8(\.png)?$", "", Path(r["relpath"]).name, flags=re.I).lower()
            by_stem[stem] = r["id"]
            m = re.search(r"-(\d+)$", stem)
            by_base.setdefault(bbs.base_lid(stem), []).append((int(m.group(1)) if m else -1, stem, r["id"]))
        return by_stem, by_base

    def lid_version(lid):
        m = re.search(r"-(\d+)$", lid)
        return int(m.group(1)) if m else -1

    def bbs_fetch():
        return app.config["BBS_FETCH"]

    @app.get("/api/store")
    def store_list():
        need_store()
        kind = request.args.get("kind", "melhores")
        if kind not in bbs.ORDERS:
            abort(400, "Lista desconhecida.")
        try:
            page = int(request.args.get("page", "1"))
        except ValueError:
            page = 1
        q = re.sub(r"\s+", " ", request.args.get("q", "")).strip()
        try:
            items = bbs.list_carts(kind, page, q, fetch=bbs_fetch())
        except Exception as e:
            app.logger.warning("loja: %s", e)
            return jsonify({"error": "Nao consegui falar com a Lexaloffle agora. Tente de novo em instantes.", "code": 502}), 502
        by_stem, by_base = lib_index()
        out = []
        for it in items:
            it = dict(it)
            if it["lid"] in by_stem:
                it["status"], it["game_id"] = "na_biblioteca", by_stem[it["lid"]]
            elif bbs.base_lid(it["lid"]) in by_base:
                top = sorted(by_base[bbs.base_lid(it["lid"])])[-1]
                it["status"] = "atualizar" if lid_version(it["lid"]) > top[0] else "na_biblioteca"
                it["game_id"] = top[2]
            else:
                it["status"], it["game_id"] = "novo", None
            out.append(it)
        return jsonify({"items": out, "page": page, "more": len(items) >= 30})

    @app.post("/api/store/install")
    def store_install():
        need_store()
        lid = str(body().get("lid") or "").lower()
        if not bbs.LID_RE.match(lid):
            abort(400, "Cartucho invalido.")
        root = Path(app.config["CARTS"])
        if not root.is_dir() or not os.access(root, os.W_OK):
            abort(409, "A pasta de cartuchos esta somente leitura. Rode o instalador novo.")
        try:
            data_ = bbs.download_cart(lid, fetch=bbs_fetch())
        except Exception as e:
            app.logger.warning("loja: download %s: %s", lid, e)
            return jsonify({"error": "Nao consegui baixar o cartucho da Lexaloffle.", "code": 502}), 502
        # trava da varredura: o vigia da pasta nao pode varrer no meio da troca (arquivo novo ja na pasta, registro ainda
        # apontando para o antigo) -- senao o jogo atualizado podia virar um jogo novo (outro id)
        with scan_lock:
            known = {r["sha"] or r["id"] for r in db().execute("SELECT id, sha FROM games WHERE present=1")}
            _, by_base = lib_index()
            older = [x for x in by_base.get(bbs.base_lid(lid), []) if x[0] < lid_version(lid)]
            st, final = store_cart(lid + ".p8.png", data_, known)
            if st == "invalido":
                return jsonify({"error": "A Lexaloffle devolveu algo que nao e um cartucho.", "code": 502}), 502
            info = bbs.known_item(lid)
            if st == "adicionado" and info and info["title"]:
                remember_store_name(re.sub(r"\.p8(\.png)?$", "", final, flags=re.I), info["title"], info["author"])
            if st == "adicionado" and older:
                # Atualizar: a versao antiga sai da pasta (guardada em data/substituidos) e o jogo continua o MESMO
                # (mesmo id: tempo de jogo, favoritos, colecoes e saves), porque o registro passa a apontar para o arquivo novo.
                keep = data / "substituidos"
                keep.mkdir(exist_ok=True)
                for _v, _stem, oid in older:
                    r = game_row(oid)
                    src = root / r["relpath"]
                    if src.is_file() and src.resolve().is_relative_to(root.resolve()):
                        shutil.move(str(src), str(keep / ("%d-%s" % (int(time.time()), src.name))))
                db().execute("UPDATE games SET relpath=? WHERE id=?", (final, max(older)[2]))
                db().commit()
            scan_library()
        sha = hashlib.sha1(data_).hexdigest()[:12]
        row = db().execute("SELECT id, title FROM games WHERE present=1 AND (sha=? OR id=?)", (sha, sha)).fetchone()
        return jsonify({"ok": True, "status": st, "game_id": row["id"] if row else None, "title": row["title"] if row else lid})

    # ---------------- Loja: jogos da biblioteca com versao nova na Lexaloffle ----------------
    # Para cada jogo cujo arquivo tem cara de id da Lexaloffle (ex. driftmania-5.p8.png), pergunta a versao mais nova (o mesmo
    # pedido "nfo" que o player faz). Arquivo com versao no nome: atualizacao se o numero da Lexaloffle for maior. Arquivo sem versao
    # (celeste.p8.png, 15133.p8.png): so conta se o titulo bater E o conteudo for diferente (evita trocar por outro jogo de mesmo nome).
    upd = {"running": False, "done": 0, "total": 0, "checked_at": 0, "items": {}}
    upd_lock = threading.Lock()
    upd_file = data / "atualizacoes.json"
    try:
        upd.update({k: v for k, v in json.loads(upd_file.read_text("utf-8")).items() if k in ("checked_at", "items")})
    except Exception:
        pass

    def norm_title(t):
        return re.sub(r"[^a-z0-9]+", "", (t or "").lower())

    def check_updates(fetch):
        c = sqlite3.connect(str(data / "picocluster.db"), timeout=15)
        c.row_factory = sqlite3.Row
        try:
            newest = {}
            for r in c.execute("SELECT id, relpath, title, sha FROM games WHERE present=1"):
                stem = re.sub(r"\.p8(\.png)?$", "", Path(r["relpath"]).name, flags=re.I).lower()
                if not bbs.LID_RE.match(stem):
                    continue
                base, v = bbs.base_lid(stem), lid_version(stem)
                if base not in newest or v > newest[base][0]:
                    newest[base] = (v, stem, r["id"], r["title"], r["sha"] or r["id"])
        finally:
            c.close()
        with upd_lock:
            upd.update(done=0, total=len(newest))
        found = {}
        for base, (v, stem, gid, title, sha) in sorted(newest.items()):
            try:
                d = bbs.fetch_nfo(base, fetch=fetch)
                new = d["lid"]
                if bbs.base_lid(new) == base and new != stem:
                    ok = False
                    if v >= 0:
                        ok = lid_version(new) > v
                    elif norm_title(d.get("title")) and norm_title(d.get("title")) == norm_title(title):
                        ok = hashlib.sha1(bbs.download_cart(new, fetch=fetch)).hexdigest()[:12] != sha
                    if ok:
                        found[gid] = {"game_id": gid, "lid_old": stem, "lid_new": new, "title": d.get("title") or title,
                                      "author": d.get("author", ""), "ts": d.get("ts", "")}
            except Exception as e:
                app.logger.info("atualizacoes: %s: %s", base, e)
            with upd_lock:
                upd["done"] += 1
            if app.config["UPDATES_PAUSE"]:
                time.sleep(app.config["UPDATES_PAUSE"])
        with upd_lock:
            upd.update(items=found, checked_at=int(time.time()), running=False)
            try:
                tmpu = data / ".atualizacoes.tmp"
                tmpu.write_text(json.dumps({"checked_at": upd["checked_at"], "items": found}), "utf-8")
                os.replace(tmpu, upd_file)
            except Exception:
                pass

    def run_check(fetch):
        try:
            check_updates(fetch)
        except Exception as e:
            app.logger.warning("atualizacoes: %s", e)
            with upd_lock:
                upd["running"] = False

    def start_daily_check():
        """Procura de atualizacoes das 3h: so comeca se nao houver outra rodando. Devolve True se comecou."""
        with upd_lock:
            if upd["running"]:
                return False
            upd.update(running=True, done=0, total=0)
        app.logger.info("atualizacoes: procura diaria comecou")
        run_check(bbs_fetch())
        return True

    @app.get("/api/store/updates")
    def store_updates():
        need_store()
        force = request.args.get("force") == "1"
        peek = request.args.get("peek") == "1"            # so olhar (selo na aba Busca): nunca comeca uma procura
        start = False
        with upd_lock:
            if not peek and not upd["running"] and (force or time.time() - upd["checked_at"] > app.config["UPDATES_MAX_AGE"]):
                upd.update(running=True, done=0, total=0)
                start = True
        if start:
            if app.config["UPDATES_SYNC"]:
                run_check(bbs_fetch())
            else:
                threading.Thread(target=run_check, args=(bbs_fetch(),), daemon=True).start()
        by_stem, _ = lib_index()
        rows = {r["id"]: r for r in db().execute("SELECT id, relpath, title, author, sha FROM games WHERE present=1")}
        with upd_lock:
            items = []
            for it in upd["items"].values():
                r = rows.get(it["game_id"])
                if r is None or by_stem.get(it["lid_new"]):          # jogo saiu ou ja foi atualizado
                    continue
                stem = re.sub(r"\.p8(\.png)?$", "", Path(r["relpath"]).name, flags=re.I).lower()
                if stem != it["lid_old"]:
                    continue
                items.append(dict(it, title=r["title"], author=r["author"] or it["author"], v=r["sha"] or r["id"]))
            out = {"running": upd["running"], "done": upd["done"], "total": upd["total"], "checked_at": upd["checked_at"]}
        items.sort(key=lambda x: x["title"].lower())
        return jsonify(dict(out, items=items))

    @app.get("/api/bbs/cart")
    def bbs_cart():
        """Cartucho extra pedido por um jogo de varios cartuchos (o player chama get_cart.php; o frame desvia para ca)."""
        u = need_user()
        lid = (request.args.get("lid") or "").lower()
        if not bbs.LID_RE.match(lid):
            abort(404)
        root = Path(app.config["CARTS"])
        by_stem, by_base = lib_index()
        gid = by_stem.get(lid)
        if gid is None and bbs.base_lid(lid) in by_base:
            gid = sorted(by_base[bbs.base_lid(lid)])[-1][2]     # sem versao: a mais nova da pasta
        if gid is not None:
            r = game_row(gid)
            app.logger.info("bbs cart %s -> pasta %s", lid, r["relpath"])
            return send_file(root / r["relpath"], mimetype="image/png" if r["kind"] == "png" else "text/plain", max_age=0)
        cache = data / "bbscache"
        cache.mkdir(exist_ok=True)
        f = cache / (lid + ".p8.png")
        app.logger.info("bbs cart %s -> %s", lid, "cache" if f.is_file() else "baixar da lexaloffle")
        if not f.is_file():
            if not (u["is_admin"] or u["store"]):
                abort(404, "Cartucho extra nao esta na pasta.")
            try:
                data_ = bbs.download_cart(lid, fetch=bbs_fetch())
            except Exception:
                abort(404, "Nao consegui baixar o cartucho extra.")
            if check_cart("x.p8.png", data_) != "png":
                abort(404)
            tmpf = cache / (".tmp-" + secrets.token_hex(4))
            tmpf.write_bytes(data_)
            os.replace(tmpf, f)
        return send_file(f, mimetype="image/png", max_age=0)

    @app.get("/api/bbs/nfo")
    def bbs_nfo():
        """'Qual a versao mais nova de <lid>?' (pedido do player antes do get_cart.php). Pasta > Lexaloffle (com Loja) > cache."""
        u = need_user()
        lid = (request.args.get("lid") or "").lower()
        if not bbs.LID_RE.match(lid):
            abort(404)
        by_stem, by_base = lib_index()
        gid = by_stem.get(lid)
        if gid is None and bbs.base_lid(lid) in by_base:
            gid = sorted(by_base[bbs.base_lid(lid)])[-1][2]
        if gid is not None:
            r = game_row(gid)
            stem = re.sub(r"\.p8(\.png)?$", "", Path(r["relpath"]).name, flags=re.I).lower()
            if bbs.LID_RE.match(stem):
                d = {"lid": stem, "mid": bbs.base_lid(stem), "title": r["title"], "author": r["author"] or "",
                     "ts": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(r["mtime"] or 0)), "catsub": "1792"}
                app.logger.info("bbs nfo %s -> pasta %s", lid, stem)
                return Response(bbs.make_nfo(d), mimetype="text/plain")
        cache = data / "bbscache"
        cache.mkdir(exist_ok=True)
        f = cache / (lid + ".nfo")
        if (u["is_admin"] or u["store"]) and not (f.is_file() and time.time() - f.stat().st_mtime < 600):
            try:
                d = bbs.fetch_nfo(lid, fetch=bbs_fetch())
                tmpf = cache / (".tmp-" + secrets.token_hex(4))
                tmpf.write_text(bbs.make_nfo(d), "utf-8")
                os.replace(tmpf, f)
            except Exception as e:
                app.logger.warning("bbs nfo %s: %s", lid, e)
        if f.is_file():
            app.logger.info("bbs nfo %s -> lexaloffle/cache", lid)
            return Response(f.read_text("utf-8"), mimetype="text/plain")
        app.logger.info("bbs nfo %s -> nao achei", lid)
        abort(404, "Cartucho extra nao esta na pasta.")

    ctx.start_daily_check = start_daily_check
