"""PicoCluster - cartuchos pequenos demais para serem jogo (rascunho, desenho, tweetcart, cartucho quebrado).
Pedido do Igor (16 mil cartuchos): um tamanho minimo para considerar jogo, medido em tokens (a conta do editor do PICO-8, de 8192).
- Abaixo do minimo: some da biblioteca de todo mundo (Jogos, Busca, Favoritos, escolha do dia, musica do lobby).
  Fica visivel para quem ja jogou, favoritou, marcou status ou pos numa colecao (nada que a pessoa usou some).
- Admin > Biblioteca: escolhe o minimo vendo quantos ficam abaixo, e "Descartar" tira os arquivos da pasta de cartuchos:
  vao para data/descartados (mesmos caminhos). "Devolver" traz de volta (mesmos ids: saves etc. continuam);
  "Apagar de vez" apaga a pasta descartados. Jogo que alguem usou nunca e descartado.
Parte do servidor. registrar(ctx) cria as rotas e funcoes desta parte; no comeco, os nomes das partes registradas ANTES."""
from .comum import *  # noqa: F401,F403

# minimo padrao (config MIN_TOKENS, 500): os jogos reais medidos tinham de 2.300 a 8.192 tokens; tweetcart (280 letras) ~100


def registrar(ctx):
    app = ctx.app
    data = ctx.data
    db = ctx.db
    body = ctx.body
    need_admin = ctx.need_admin
    scan_library = ctx.scan_library
    scan_lock = ctx.scan_lock
    set_setting = ctx.set_setting
    setting = ctx.setting

    def min_tokens():
        padrao = int(app.config.get("MIN_TOKENS", 500))
        try:
            return max(0, min(8192, int(setting("min_tokens", str(padrao)))))
        except ValueError:
            return padrao

    def pequeno(r, mn):
        t = r["tokens"]
        return t is not None and 0 <= t < mn          # -1 = ainda nao lido: nao esconde

    def usados(uid=None):
        """Ids de jogos que alguem (ou o usuario uid) jogou, favoritou, marcou, salvou ou pos numa colecao."""
        w, a = ("", ()) if uid is None else (" AND user_id=?", (uid,))
        ids = {r[0] for r in db().execute(
            "SELECT game_id FROM user_games WHERE (seconds>0 OR favorite=1 OR status<>'' OR notes<>'')" + w, a)}
        ids |= {r[0] for r in db().execute("SELECT game_id FROM saves WHERE 1=1" + w, a)}
        cw = "" if uid is None else " WHERE c.user_id=?"
        ids |= {r[0] for r in db().execute("SELECT cg.game_id FROM collection_games cg JOIN collections c ON c.id=cg.collection_id" + cw, a)}
        return ids

    def visiveis(rows, uid):
        """Tira da lista os pequenos demais, menos os que este usuario usou."""
        mn = min_tokens()
        if mn <= 0:
            return list(rows)
        keep = None
        out = []
        for r in rows:
            if pequeno(r, mn):
                if keep is None:
                    keep = usados(uid)
                if r["id"] not in keep:
                    continue
            out.append(r)
        return out

    def descartados_dir():
        return data / "descartados"

    def arquivos_descartados():
        d = descartados_dir()
        if not d.is_dir():
            return []
        return [p for p in d.rglob("*") if p.is_file() and p.name.lower().endswith((".p8", ".p8.png"))]

    def lendo():
        if scan_lock.acquire(blocking=False):
            scan_lock.release()
            return False
        return True

    def resumo(mn):
        rows = db().execute("SELECT id, title, author, tokens, relpath FROM games WHERE present=1").fetchall()
        prot = usados()
        peq = [r for r in rows if pequeno(r, mn)]
        livres = [r for r in peq if r["id"] not in prot]
        livres.sort(key=lambda r: (r["tokens"], r["title"].lower()))
        hist = [0] * 6        # quantos cartuchos em cada faixa (ajuda a escolher o minimo)
        faixas = (0, 100, 300, 500, 1000, 2000)
        for r in rows:
            t = r["tokens"]
            if t is None or t < 0:
                continue
            i = 0
            while i + 1 < len(faixas) and t >= faixas[i + 1]:
                i += 1
            hist[i] += 1
        return {"min": min_tokens(), "preview_min": mn, "total": len(rows),
                "lidos": sum(1 for r in rows if r["tokens"] is not None and r["tokens"] >= 0),
                "lendo": lendo(), "pequenos": len(peq), "protegidos": len(peq) - len(livres),
                "exemplos": [{"id": r["id"], "title": r["title"], "author": r["author"], "tokens": r["tokens"]} for r in livres[:12]],
                "faixas": [{"de": faixas[i], "ate": (faixas[i + 1] if i + 1 < len(faixas) else None), "n": hist[i]} for i in range(len(faixas))],
                "descartados": len(arquivos_descartados())}

    def ler_min(v):
        try:
            v = int(v)
        except (TypeError, ValueError):
            abort(400, "Minimo invalido.")
        if v < 0 or v > 8192:
            abort(400, "O minimo vai de 0 a 8192 tokens.")
        return v

    @app.get("/api/admin/pequenos")
    def admin_pequenos():
        need_admin()
        mn = ler_min(request.args.get("min", min_tokens()))
        return jsonify(resumo(mn))

    @app.put("/api/admin/pequenos")
    def admin_pequenos_min():
        need_admin()
        mn = ler_min(body().get("min"))
        set_setting("min_tokens", str(mn))
        return jsonify(resumo(mn))

    def destino_livre(p):
        """Nao sobrescreve nada: se ja existe um arquivo com o mesmo nome, poe -2, -3..."""
        if not p.exists():
            return p
        n = p.name
        low = n.lower()
        ext = ".p8.png" if low.endswith(".p8.png") else ".p8"
        stem = n[: -len(ext)]
        k = 2
        while True:
            q = p.with_name("%s-%d%s" % (stem, k, ext))
            if not q.exists():
                return q
            k += 1

    def mover(src, dst):
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst = destino_livre(dst)
        shutil.move(str(src), str(dst))
        return dst

    @app.post("/api/admin/pequenos/descartar")
    def admin_pequenos_descartar():
        need_admin()
        root = Path(app.config["CARTS"])
        if not root.is_dir() or not os.access(root, os.W_OK):
            abort(409, "A pasta de cartuchos esta somente leitura. Rode o instalador novo para liberar.")
        mn = min_tokens()
        movidos, falhas = 0, 0
        with scan_lock:   # a vigia da pasta e os envios esperam: ninguem varre no meio da mudanca
            prot = usados()
            rows = db().execute("SELECT id, relpath, tokens FROM games WHERE present=1").fetchall()
            alvo = [r for r in rows if pequeno(r, mn) and r["id"] not in prot]
            base = descartados_dir()
            for r in alvo:
                src = root / r["relpath"]
                try:
                    if src.is_file():
                        mover(src, base / r["relpath"])
                        movidos += 1
                except OSError as e:
                    falhas += 1
                    app.logger.warning("descartar %s: %s", r["relpath"], e)
            # copias identicas do mesmo cartucho (a biblioteca guarda so uma) tambem saem, senao o jogo voltaria na varredura
            shas = {r["id"]: None for r in alvo}
            if shas and root.is_dir():
                peq_sha = {x["sha"] or x["id"] for x in db().execute("SELECT id, sha FROM games WHERE present=1").fetchall()
                           if x["id"] in shas}
                for p in list(root.rglob("*")):
                    nl = p.name.lower()
                    if p.is_file() and (nl.endswith(".p8.png") or nl.endswith(".p8")) and p.stat().st_size <= 2 * 1024 * 1024:
                        try:
                            if hashlib.sha1(p.read_bytes()).hexdigest()[:12] in peq_sha:
                                mover(p, base / str(p.relative_to(root)))
                                movidos += 1
                        except OSError as e:
                            falhas += 1
                            app.logger.warning("descartar copia %s: %s", p, e)
            scan_library()
        out = resumo(mn)
        out.update({"movidos": movidos, "falhas": falhas})
        return jsonify(out)

    @app.post("/api/admin/descartados/devolver")
    def admin_descartados_devolver():
        need_admin()
        root = Path(app.config["CARTS"])
        if not root.is_dir() or not os.access(root, os.W_OK):
            abort(409, "A pasta de cartuchos esta somente leitura. Rode o instalador novo para liberar.")
        base = descartados_dir()
        n = 0
        with scan_lock:
            for p in arquivos_descartados():
                mover(p, root / p.relative_to(base))
                n += 1
            if base.is_dir():
                for d in sorted((x for x in base.rglob("*") if x.is_dir()), key=lambda x: -len(x.parts)):
                    try:
                        d.rmdir()
                    except OSError:
                        pass
            scan_library()
        out = resumo(min_tokens())
        out["devolvidos"] = n
        return jsonify(out)

    @app.post("/api/admin/descartados/apagar")
    def admin_descartados_apagar():
        need_admin()
        n = len(arquivos_descartados())
        shutil.rmtree(descartados_dir(), ignore_errors=True)
        out = resumo(min_tokens())
        out["apagados"] = n
        return jsonify(out)

    ctx.min_tokens = min_tokens
    ctx.pequeno = pequeno
    ctx.visiveis = visiveis
