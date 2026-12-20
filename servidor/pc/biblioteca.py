"""PicoCluster - biblioteca: ler cartuchos (titulo, autor, tags), lista de jogos, enviar cartuchos, vigia da pasta.
Parte do servidor (antes tudo no create_app do app.py). registrar(ctx) cria as rotas e funcoes desta parte;
no comeco, os nomes que ela usa das partes registradas ANTES (ctx.nome); ctx.nome no meio do codigo = parte registrada DEPOIS.
No fim, ctx.nome = nome para o que as outras partes usam."""
from .comum import *  # noqa: F401,F403


def registrar(ctx):
    app = ctx.app
    data = ctx.data
    db = ctx.db
    need_admin = ctx.need_admin

    # ---------------- biblioteca ----------------
    def pretty_title(stem):
        t = re.sub(r"\.p8(\.png)?$", "", stem, flags=re.I)
        t = re.sub(r"[_]+", " ", t)
        t = re.sub(r"(?<=\w)-(?=\w)", " ", t).strip()
        return t.title() if t == t.lower() else t

    def cart_meta(p):
        """(titulo, autor, tags, tokens) lidos de dentro do cartucho; sem titulo, vem do nome do arquivo.
        Cartucho que nao da para ler fica com 0 tokens (vai para os pequenos/quebrados)."""
        try:
            t, a, tags, tokens = cartinfo.read_meta(p)
        except Exception:  # cartucho estranho/corrompido: nao derruba a varredura
            t, a, tags, tokens = "", "", [], 0
        try:
            if cartinfo.has_music(cartinfo.read_audio(p)):
                tags = list(tags) + ["musica"]   # tag interna: o leitor de musicas do lobby sorteia entre estes
        except Exception:
            pass
        if not t:   # sem titulo dentro: se veio da Loja, usa o nome e o autor que estao na Lexaloffle
            n = store_names().get(re.sub(r"\.p8(\.png)?$", "", p.name, flags=re.I).lower())
            if n:
                t, a = n[0], a or n[1]
        return (t or pretty_title(p.name)), a, ",".join(tags), tokens

    def store_names():
        try:
            return json.loads((data / "loja-nomes.json").read_text("utf-8"))
        except Exception:
            return {}

    def remember_store_name(stem, title, author):
        names = store_names()
        names[stem.lower()] = [title[:80], author[:60]]
        tmpn = data / ".loja-nomes.tmp"
        tmpn.write_text(json.dumps(names, ensure_ascii=False), "utf-8")
        os.replace(tmpn, data / "loja-nomes.json")

    scan_lock = threading.RLock()   # RLock: a Loja segura a trava durante a troca de versao e chama scan_library dentro

    def scan_library():
        with scan_lock:  # envio, vigia da pasta e botao "Atualizar" nunca varrem ao mesmo tempo
            return _scan_library()

    def _scan_library():
        """Varre a pasta e casa cada arquivo com um jogo. A identidade do jogo (games.id) e estavel; o conteudo (games.sha) pode mudar.
        Ordem: mesmo caminho (o arquivo pode ter sido substituido por versao nova) > mesmo conteudo (arquivo movido/renomeado)
        > mesmo titulo lido de dentro, com o arquivo antigo sumido (versao nova com outro nome; so se for o unico casamento) > jogo novo.
        Assim saves, favoritos, colecoes, tempo de jogo e avaliacoes continuam quando um cartucho e atualizado."""
        root = Path(app.config["CARTS"])
        found = 0
        c = sqlite3.connect(str(data / "picocluster.db"), timeout=15)
        c.row_factory = sqlite3.Row
        try:
            rows = c.execute("SELECT * FROM games ORDER BY present DESC, added_at").fetchall()
            by_path, by_sha = {}, {}
            for r in rows:
                by_path.setdefault(r["relpath"], r)
                by_sha.setdefault(r["sha"] or r["id"], r)
            files = []
            if root.is_dir():
                for p in root.rglob("*"):
                    n = p.name.lower()
                    if p.is_file() and (n.endswith(".p8.png") or n.endswith(".p8")):
                        files.append(p)
            # 1) um registro por conteudo (copias identicas nao duplicam)
            entries, seen_sha = [], set()
            for p in sorted(files):
                rel = str(p.relative_to(root))
                st = p.stat()
                k = by_path.get(rel)
                if k and k["size"] == st.st_size and abs(k["mtime"] - st.st_mtime) < 1e-3:
                    sha = k["sha"] or k["id"]
                else:
                    sha = hashlib.sha1(p.read_bytes()).hexdigest()[:12]
                if sha in seen_sha:
                    continue
                seen_sha.add(sha)
                entries.append({"p": p, "rel": rel, "st": st, "sha": sha, "row": None, "meta": None})
            current = {e["rel"] for e in entries}
            claimed = set()
            # 2) mesmo caminho
            for e in entries:
                r = by_path.get(e["rel"])
                if r is not None and r["id"] not in claimed:
                    e["row"] = r; claimed.add(r["id"])
            # 3) mesmo conteudo em outro caminho (movido/renomeado)
            for e in entries:
                if e["row"] is None:
                    r = by_sha.get(e["sha"])
                    if r is not None and r["id"] not in claimed:
                        e["row"] = r; claimed.add(r["id"])
            # 4) versao nova com outro nome: mesmo titulo lido de dentro e o arquivo antigo sumiu (so casamento unico)
            orphans = [r for r in rows if r["id"] not in claimed and r["relpath"] not in current and not r["title_manual"]]
            rest = [e for e in entries if e["row"] is None]
            for e in rest:
                e["meta"] = cart_meta(e["p"])
            def key(t):
                return re.sub(r"\s+", " ", (t or "").strip().lower())
            # indices por titulo (com 16 mil cartuchos novos, comparar cada um com todos levava minutos)
            orf_by_t, rest_n = {}, {}
            for r in orphans:
                orf_by_t.setdefault(key(r["title"]), []).append(r)
            for x in rest:
                k = key(x["meta"][0])
                rest_n[k] = rest_n.get(k, 0) + 1
            for e in rest:
                t = key(e["meta"][0])
                if not t or t == key(pretty_title(e["p"].name)):   # titulo veio do nome do arquivo: nao serve de pista
                    continue
                cands = [r for r in orf_by_t.get(t, ()) if r["id"] not in claimed]
                if len(cands) == 1 and rest_n.get(t) == 1:
                    e["row"] = cands[0]; claimed.add(cands[0]["id"])
            # 5) ler nome/autor/tags de quem precisa ANTES de gravar: assim a gravacao e rapida e nao segura o banco por minutos
            #    (com 16 mil cartuchos novos, saves e tempo de jogo de quem esta jogando continuam gravando durante a leitura)
            for e in entries:
                r = e["row"]
                if e["meta"] is None and (r is None or r["meta_v"] < META_V or (r["sha"] or r["id"]) != e["sha"]):
                    e["meta"] = cart_meta(e["p"])
            # 6) gravar
            used_ids = {r["id"] for r in rows}
            for e in entries:
                p, rel, st, sha, r = e["p"], e["rel"], e["st"], e["sha"], e["row"]
                kind = "png" if p.name.lower().endswith(".png") else "p8"
                if r is not None:
                    gid = r["id"]
                    changed = (r["sha"] or r["id"]) != sha
                    c.execute("UPDATE games SET relpath=?, kind=?, size=?, mtime=?, sha=?, present=1 WHERE id=?",
                              (rel, kind, st.st_size, st.st_mtime, sha, gid))
                    if changed:   # conteudo novo: o HTML exportado antigo nao serve mais
                        ctx.export_clear(gid)
                    if r["meta_v"] < META_V or changed:
                        title, author, tags, tokens = e["meta"] or cart_meta(p)
                        if r["title_manual"]:   # nome dado pelo admin fica; so as tags atualizam
                            c.execute("UPDATE games SET tags=?, tokens=?, meta_v=? WHERE id=?", (tags, tokens, META_V, gid))
                        else:
                            c.execute("UPDATE games SET title=?, author=?, tags=?, tokens=?, meta_v=? WHERE id=?",
                                      (title, author, tags, tokens, META_V, gid))
                else:
                    gid = sha
                    while gid in used_ids:   # o id antigo pode pertencer a um jogo que mudou de conteudo
                        gid = secrets.token_hex(6)
                    used_ids.add(gid)
                    title, author, tags, tokens = e["meta"] or cart_meta(p)
                    c.execute("INSERT INTO games(id,sha,title,author,tags,tokens,meta_v,relpath,kind,size,mtime,added_at) "
                              "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                              (gid, sha, title, author, tags, tokens, META_V, rel, kind, st.st_size, st.st_mtime, time.time()))
                    claimed.add(gid)
                    found += 1
            if claimed:
                c.execute("UPDATE games SET present=0 WHERE id NOT IN (%s)" % ",".join("?" * len(claimed)), tuple(claimed))
            else:
                c.execute("UPDATE games SET present=0")
            c.commit()
        finally:
            c.close()
        return found

    # ---------------- envio de cartuchos pelo navegador (so admin) ----------------
    MAX_CART = 1024 * 1024

    def check_cart(name, data):
        """Devolve 'png' ou 'p8' se for um cartucho de verdade; None se nao for."""
        low = name.lower()
        if low.endswith(".p8.png"):
            try:
                from PIL import Image
                with Image.open(io.BytesIO(data)) as im:
                    return "png" if im.format == "PNG" and im.size == (160, 205) else None
            except Exception:
                return None
        if low.endswith(".p8"):
            return "p8" if data[:200].lstrip().lower().startswith(b"pico-8 cartridge") else None
        return None

    def clean_name(name):
        base = re.sub(r"[^A-Za-z0-9 ._-]", "_", Path(name.replace("\\", "/")).name).strip(" .")
        return base or "cartucho.p8.png"

    def store_cart(name, data, known_ids):
        """Grava na pasta de cartuchos sem sobrescrever nada. Devolve (status, nome_final)."""
        kind = check_cart(name, data) if len(data) <= MAX_CART else None
        if kind is None:
            return "invalido", name
        gid = hashlib.sha1(data).hexdigest()[:12]   # aqui e o conteudo (sha), comparado com o conteudo dos jogos
        if gid in known_ids:
            return "repetido", name
        root = Path(app.config["CARTS"])
        base = clean_name(name)
        ext = ".p8.png" if kind == "png" else ".p8"
        stem = base[: -len(ext)] if base.lower().endswith(ext) else base
        final, n = root / (stem + ext), 2
        while final.exists():
            final = root / ("%s-%d%s" % (stem, n, ext)); n += 1
        tmpf = root / (".pc-envio-%s.tmp" % secrets.token_hex(6))
        tmpf.write_bytes(data)
        os.replace(tmpf, final)
        known_ids.add(gid)
        return "adicionado", final.name

    @app.post("/api/admin/upload")
    def admin_upload():
        need_admin()
        root = Path(app.config["CARTS"])
        if not root.is_dir() or not os.access(root, os.W_OK):
            abort(409, "A pasta de cartuchos esta somente leitura. Rode o instalador novo para liberar o envio.")
        files = request.files.getlist("files")
        if not files:
            abort(400, "Nenhum arquivo enviado.")
        known = {r["sha"] or r["id"] for r in db().execute("SELECT id, sha FROM games WHERE present=1")}
        results = []
        for f in files[:200]:
            name = f.filename or "arquivo"
            data = f.read(MAX_CART * 64 + 1)
            if name.lower().endswith(".zip"):
                try:
                    z = zipfile.ZipFile(io.BytesIO(data))
                    members = [m for m in z.infolist() if not m.is_dir()][:500]
                except zipfile.BadZipFile:
                    results.append({"name": name, "status": "invalido"}); continue
                for m in members:
                    inner = m.filename
                    if not inner.lower().endswith((".p8", ".p8.png")):
                        continue
                    if m.file_size > MAX_CART:
                        results.append({"name": inner, "status": "invalido"}); continue
                    st, final = store_cart(Path(inner).name, z.read(m), known)
                    results.append({"name": Path(inner).name, "status": st, "file": final})
            else:
                st, final = store_cart(name, data, known)
                results.append({"name": name, "status": st, "file": final})
        scan_library()
        titles = {r["relpath"]: r for r in db().execute("SELECT relpath, title, tokens FROM games WHERE present=1")}
        mn = ctx.min_tokens()
        for r in results:
            if r["status"] == "adicionado":
                g2 = titles.get(r["file"])
                r["title"] = g2["title"] if g2 else r["file"]
                if g2 is not None and ctx.pequeno(g2, mn):   # entrou, mas fica escondido: pequeno demais para ser jogo
                    r["status"] = "pequeno"; r["tokens"] = g2["tokens"]
        return jsonify({"results": results, "added": sum(1 for r in results if r["status"] in ("adicionado", "pequeno"))})

    @app.get("/api/admin/can-upload")
    def admin_can_upload():
        need_admin()
        root = Path(app.config["CARTS"])
        return jsonify({"ok": root.is_dir() and os.access(root, os.W_OK)})

    # ---------------- vigia da pasta: percebe cartuchos novos sozinho ----------------
    def folder_signature():
        sig = []
        root = Path(app.config["CARTS"])
        if root.is_dir():
            for dp, _dn, fn in os.walk(root):
                for n in fn:
                    low = n.lower()
                    if low.endswith(".p8") or low.endswith(".p8.png"):
                        try:
                            st = os.stat(os.path.join(dp, n))
                        except OSError:
                            continue
                        sig.append((os.path.join(dp, n), st.st_size, int(st.st_mtime)))
        return hash(tuple(sorted(sig)))

    watch_state = {"sig": None}

    def check_folder():
        """Varre de novo se algo mudou na pasta. Devolve True se varreu."""
        sig = folder_signature()
        if sig == watch_state["sig"]:
            return False
        first = watch_state["sig"] is None
        watch_state["sig"] = sig
        if first and app.config["SCAN_ON_START"]:
            return False  # a varredura inicial ja cobriu
        scan_library()
        return True

    app.check_folder = check_folder

    @app.post("/api/admin/scan")
    def admin_scan():
        need_admin()
        return jsonify({"ok": True, "novos": scan_library()})

    def game_row(gid):
        r = db().execute("SELECT * FROM games WHERE id=? AND present=1", (gid,)).fetchone()
        if r is None:
            abort(404, "Jogo nao encontrado.")
        return r

    def compat_map():
        out = {}
        for c in db().execute("SELECT c.*, u.username FROM compat c LEFT JOIN users u ON u.id=c.updated_by"):
            out.setdefault(c["game_id"], {})[c["core"]] = {"level": c["level"], "note": c["note"], "by": c["username"] or "", "at": c["updated_at"]}
        return out

    def game_json(r, ug=None, cm=None):
        ug = ug or {}
        return {"id": r["id"], "title": r["title"], "author": r["author"], "manual": bool(r["title_manual"]), "kind": r["kind"],
                "tags": [t for t in (r["tags"] or "").split(",") if t], "v": r["sha"] or r["id"],
                "compat": (cm or {}).get(r["id"], {}), "favorite": bool(ug.get("favorite")),
                "status": ug.get("status") or "", "seconds": ug.get("seconds") or 0,
                "last_played": ug.get("last_played") or 0, "notes": ug.get("notes") or "",
                "core": ug.get("core") or "nativo",
                "added_at": r["added_at"]}

    def user_games_map(uid):
        return {r["game_id"]: dict(r) for r in db().execute("SELECT * FROM user_games WHERE user_id=?", (uid,))}

    ctx.cart_meta = cart_meta
    ctx.check_cart = check_cart
    ctx.check_folder = check_folder
    ctx.compat_map = compat_map
    ctx.game_json = game_json
    ctx.game_row = game_row
    ctx.remember_store_name = remember_store_name
    ctx.scan_library = scan_library
    ctx.scan_lock = scan_lock
    ctx.store_cart = store_cart
    ctx.user_games_map = user_games_map
