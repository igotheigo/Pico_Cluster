"""PicoCluster - jogar: exportar com o PICO-8, paginas do jogo (nativo e emuladores) e save states.
Parte do servidor (antes tudo no create_app do app.py). registrar(ctx) cria as rotas e funcoes desta parte;
no comeco, os nomes que ela usa das partes registradas ANTES (ctx.nome); ctx.nome no meio do codigo = parte registrada DEPOIS.
No fim, ctx.nome = nome para o que as outras partes usam."""
from .comum import *  # noqa: F401,F403


def registrar(ctx):
    app = ctx.app
    body = ctx.body
    data = ctx.data
    db = ctx.db
    game_row = ctx.game_row
    glock = ctx.glock
    locks = ctx.locks
    need_user = ctx.need_user
    need_admin = ctx.need_admin

    # ---------------- exportacao (PICO-8 nativo, sem tela) ----------------
    # Cada versao do PICO-8 exporta para a sua pasta: data/exports/<versao>/<jogo>.
    # rapido=True: exportacao em WebAssembly (export -w), mais leve para aparelho fraco; so a TV pede. Fica a parte, em
    # data/exports/<versao>-w/<jogo>. Se o PICO-8 nao conseguir, fica um arquivo "sem-wasm" la e o jogo abre pelo normal.
    def export_dir(gid, v=None, rapido=False):
        v = v or ctx.versao_de("nativo")
        return data / "exports" / ((v["ver"] if v else "nenhuma") + ("-w" if rapido else "")) / gid

    def export_ready(gid, v=None, rapido=False):
        d = export_dir(gid, v, rapido)
        return (d / "game.html").is_file() and (d / "game.js").is_file() and (not rapido or (d / "game.wasm").is_file())

    def export_clear(gid):
        """Conteudo novo do cartucho: os HTML exportados antigos (de todas as versoes) nao servem mais."""
        ex = data / "exports"
        for d in list(ex.glob("*/" + gid)) + [ex / gid]:
            shutil.rmtree(d, ignore_errors=True)

    def versao_do_usuario(u, gid):
        r = db().execute("SELECT core FROM user_games WHERE user_id=? AND game_id=?", (u["id"], gid)).fetchone()
        return ctx.versao_de((r["core"] if r else "") or "nativo")

    def do_export(r, v=None, rapido=False):
        gid = r["id"]
        v = v or ctx.versao_de("nativo")
        if v is None:
            return "Binario do PICO-8 nao encontrado em %s." % app.config["BIN"]
        if export_ready(gid, v, rapido):
            return None
        marca = export_dir(gid, v, True) / "sem-wasm"
        if rapido and marca.is_file():
            return "Este jogo nao tem a versao em WebAssembly."
        with glock:
            lk = locks.setdefault((gid, v["ver"]), threading.Lock())
        with lk:
            if export_ready(gid, v, rapido):
                return None
            cmd = ctx.comando_pico8(v)
            if not cmd:
                return ("O PICO-8 %s e de ARM e precisa do tradutor qemu-arm, que nao esta instalado. Rode o instalador de novo." % v["ver"])
            src = Path(app.config["CARTS"]) / r["relpath"]
            if not src.is_file():
                return "Cartucho nao encontrado."
            work = Path(tempfile.mkdtemp(dir=str(data / "tmp")))
            try:
                cart = "cart.p8.png" if r["kind"] == "png" else "cart.p8"
                shutil.copy(src, work / cart)
                home = work / "home"
                home.mkdir()
                env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
                # -accept_future 1: aceita cartuchos feitos em versoes mais novas do PICO-8 (existe desde a 0.1.12)
                fut = ["-accept_future", "1"]
                variants = [fut + ["-x", str(work / cart), "-export", "game.html"],
                            fut + [str(work / cart), "-export", "game.html"],
                            fut + ["-x", str(work / cart), "-export", str(work / "game.html")]]
                if rapido:   # os parametros do export vao numa palavra so (manual do PICO-8: -export "-w game.html")
                    variants = [fut + ["-x", str(work / cart), "-export", "-w game.html"], fut + [str(work / cart), "-export", "-w game.html"]]
                log = ""
                for va in variants:
                    for f in list(work.glob("*.html")) + list(work.glob("*.js")) + list(work.glob("*.wasm")):
                        f.unlink()
                    try:
                        p = subprocess.run(cmd + ["-home", str(home), "-root_path", str(work)] + va, cwd=str(work), env=env,
                                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=app.config["EXPORT_TIMEOUT"])
                        log = p.stdout.decode("utf8", "replace")[-400:]
                    except subprocess.TimeoutExpired:
                        log = "tempo esgotado"
                    wasm = sorted(work.glob("*.wasm")) if rapido else []
                    if (work / "game.html").is_file() and (work / "game.js").is_file() and (wasm or not rapido):
                        out = export_dir(gid, v, rapido)
                        out.parent.mkdir(parents=True, exist_ok=True)
                        tmpo = out.with_name(gid + ".part")
                        shutil.rmtree(tmpo, ignore_errors=True)
                        tmpo.mkdir(parents=True)
                        shutil.copy(work / "game.html", tmpo / "game.html")
                        shutil.copy(work / "game.js", tmpo / "game.js")
                        if wasm:
                            shutil.copy(wasm[0], tmpo / "game.wasm")
                        shutil.rmtree(out, ignore_errors=True)
                        tmpo.rename(out)
                        return None
                if rapido:
                    if log != "tempo esgotado":      # demorou demais = a VM estava ocupada: tenta de novo na proxima vez
                        marca.parent.mkdir(parents=True, exist_ok=True)
                        marca.write_text(log, "utf8")
                    return "A exportacao em WebAssembly falhou. %s" % log
                if "future version" in log:
                    return ("Este cartucho foi feito numa versao mais nova do PICO-8 do que a %s, usada neste jogo. " % v["ver"] +
                            "Escolha outra versao do PICO-8 na pagina do jogo, ou atualize o PICO-8 (baixe o zip amd64 mais novo "
                            "na sua conta da Lexaloffle) e rode o instalador de novo.")
                return "A exportacao falhou. %s" % log
            finally:
                shutil.rmtree(work, ignore_errors=True)

    @app.post("/api/games/<gid>/export")
    def game_export(gid):
        u = need_user()
        r = game_row(gid)
        v = versao_do_usuario(u, gid)
        if request.args.get("w") == "1" and do_export(r, v, True) is None:   # TV: WebAssembly; se nao der, a exportacao normal
            return jsonify({"ok": True, "wasm": True})
        e = do_export(r, v)
        if e:
            abort(500, e)
        return jsonify({"ok": True, "wasm": False})

    @app.errorhandler(500)
    def err500(e):
        return jsonify({"error": getattr(e, "description", "Erro interno."), "code": 500}), 500

    @app.get("/frame/game.html")
    def frame_html():
        """Caminho FIXO para todos os jogos: o IndexedDB do Emscripten depende do caminho da pagina."""
        u = need_user()
        gid = request.args.get("g", "")
        game_row(gid)
        v = versao_do_usuario(u, gid)          # a versao do PICO-8 escolhida para este jogo (o endereco nao muda)
        w = request.args.get("w") == "1" and export_ready(gid, v, True)      # w=1: a versao em WebAssembly (TV)
        if not export_ready(gid, v, w):
            abort(404, "Jogo ainda nao exportado.")
        html = (export_dir(gid, v, w) / "game.html").read_text("utf8", "replace")
        html = re.sub(r"""(["'])(?:\./)?game\.js\1""", lambda m: m.group(1) + "/frame/game.js?g=" + gid + ("&w=1" if w else "") + m.group(1), html)
        # Mostra so a tela do jogo: esconde a moldura cinza, a coluna de botoes e os controles de toque do proprio PICO-8
        # (os controles sao os nossos, de vidro) e tira as barras de rolagem.
        inject = FRAME_CSS + FRAME_JS + (FRAME_WASM % gid if w else "")
        html = inject + html if "<head" not in html.lower() else re.sub(r"(<head[^>]*>)", lambda m: m.group(1) + inject, html, count=1, flags=re.I)
        return Response(html, mimetype="text/html", headers={"Cache-Control": "no-store"})

    # ---------------- emuladores alternativos (FAKE-08...): frame proprio com o nucleo em WebAssembly ----------------
    CORE_JS = ("fake08", "retro8")      # static/cores/<nome>.js e .wasm

    @app.get("/frame/core.html")
    def frame_core():
        """Mesmo papel do /frame/game.html, mas com um nucleo de codigo aberto (static/cores) e o corehost.js.
        Caminho fixo para todos os jogos (o IndexedDB dos saves e o mesmo)."""
        need_user()
        gid, core = request.args.get("g", ""), request.args.get("core", "")
        nat = request.args.get("nat") == "1"      # app Android na TV: quem roda o jogo e o app (static/nativo.js conversa com ele)
        game_row(gid)
        if core not in CORE_JS and not (nat and core == "pico8"):      # pico8 = o PICO-8 oficial rodando no app da TV
            abort(404, "Emulador desconhecido.")
        html = ("<!doctype html><html lang=\"pt-BR\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width\">"
                "<style>html,body{margin:0;width:100%;height:100%;overflow:hidden;background:#000}"
                "#canvas{display:block;width:100%;height:100%;object-fit:contain;image-rendering:pixelated;image-rendering:crisp-edges}"
                ".pc-err{position:fixed;inset:0;display:grid;place-items:center;padding:1rem;text-align:center;color:#fff;font:600 15px system-ui;white-space:pre-line}</style>"
                "</head><body><canvas id=\"canvas\" width=\"128\" height=\"128\"></canvas>"
                "<script>window.pico8_buttons=[0,0,0,0,0,0,0,0];window.pico8_mouse=[0,0,0];</script>"
                + ("<script src=\"/static/nativo.js\"></script></body></html>" if nat else
                "<script src=\"/static/somfila.js\"></script><script src=\"/static/corehost.js\"></script></body></html>"))   # o corehost.js carrega o nucleo (numa linha separada)
        return Response(html, mimetype="text/html", headers={"Cache-Control": "no-store"})

    # ---------------- PICO-8 oficial nativo na TV: o app baixa da VM a versao de ARM que o dono comprou ----------------
    nativo_sha = {}      # (arquivo, tamanho, data) -> sha256

    def arm_de(ver):
        for v in ctx.versoes():
            if v["ver"] == ver and v["arq"] == "armhf" and (v["dir"] / "pico8.dat").is_file():
                return v["dir"]
        abort(404, "Esta versão do PICO-8 não está na VM (ou não é a de ARM).")

    @app.get("/api/nativo/pico8/<ver>")
    def nativo_lista(ver):
        need_user()
        d, out = arm_de(ver), []
        for nome in ("pico8", "pico8.dat"):
            f = d / nome
            st = f.stat()
            k = (str(f), st.st_size, st.st_mtime_ns)
            if k not in nativo_sha:
                nativo_sha[k] = hashlib.sha256(f.read_bytes()).hexdigest()
            out.append({"nome": nome, "tam": st.st_size, "sha256": nativo_sha[k]})
        return jsonify({"ver": ver, "arquivos": out})

    @app.get("/api/nativo/pico8/<ver>/<nome>")
    def nativo_arquivo(ver, nome):
        """So para administrador: o PICO-8 e pago e a licenca e do dono. Uma vez na TV, vale para todas as contas dela."""
        need_admin()
        if nome not in ("pico8", "pico8.dat"):
            abort(404)
        r = send_file(arm_de(ver) / nome, mimetype="application/octet-stream", max_age=0)
        r.headers["Cache-Control"] = "no-store"
        return r

    # ---------------- save state (so nos emuladores que tem: FAKE-08) ----------------
    # 4 espacos + "auto" (gravado ao sair do jogo), por usuario, jogo e emulador. O navegador manda o estado ja comprimido
    # (gzip, base64) e uma miniatura PNG da tela. Fica em data/states/<usuario>/<jogo>/<emulador>-<espaco>.{bin,json}.
    STATE_SLOTS = ("1", "2", "3", "4", "auto")
    STATE_CORES = ("fake08",)

    def state_dir(uid, gid):
        return data / "states" / str(int(uid)) / gid

    def state_args(gid, slot=None):
        u = need_user()
        game_row(gid)
        core = request.args.get("core", "")
        if core not in STATE_CORES:
            abort(400, "Este emulador nao tem save state.")
        if slot is not None and slot not in STATE_SLOTS:
            abort(404)
        return u, core

    @app.get("/api/games/<gid>/states")
    def states_list(gid):
        u, core = state_args(gid)
        out = {}
        d = state_dir(u["id"], gid)
        for sl in STATE_SLOTS:
            m = d / ("%s-%s.json" % (core, sl))
            if m.is_file() and (d / ("%s-%s.bin" % (core, sl))).is_file():
                try:
                    out[sl] = json.loads(m.read_text("utf-8"))
                except ValueError:
                    pass
        return jsonify({"core": core, "slots": out})

    @app.put("/api/games/<gid>/states/<slot>")
    def states_put(gid, slot):
        u, core = state_args(gid, slot)
        j = body()
        try:
            raw = base64.b64decode(str(j.get("data", "")), validate=True)
        except (ValueError, TypeError):
            abort(400, "Estado invalido.")
        if not raw or len(raw) > 8 * 1024 * 1024:
            abort(400, "Estado vazio ou grande demais.")
        thumb = str(j.get("thumb", ""))
        if not thumb.startswith("data:image/png;base64,") or len(thumb) > 60000:
            thumb = ""
        meta = {"at": time.time(), "gz": bool(j.get("gz")), "size": len(raw), "thumb": thumb}
        d = state_dir(u["id"], gid)
        d.mkdir(parents=True, exist_ok=True)
        for name, content in (("%s-%s.bin" % (core, slot), raw), ("%s-%s.json" % (core, slot), json.dumps(meta).encode())):
            tmpf = d / (".tmp-" + secrets.token_hex(4))
            tmpf.write_bytes(content)
            os.replace(tmpf, d / name)
        return jsonify({"ok": True, "slot": slot, "at": meta["at"]})

    @app.get("/api/games/<gid>/states/<slot>")
    def states_get(gid, slot):
        u, core = state_args(gid, slot)
        d = state_dir(u["id"], gid)
        f, m = d / ("%s-%s.bin" % (core, slot)), d / ("%s-%s.json" % (core, slot))
        if not f.is_file() or not m.is_file():
            abort(404, "Espaco vazio.")
        meta = json.loads(m.read_text("utf-8"))
        return jsonify({"slot": slot, "at": meta.get("at"), "gz": meta.get("gz", False), "data": base64.b64encode(f.read_bytes()).decode()})

    @app.delete("/api/games/<gid>/states/<slot>")
    def states_del(gid, slot):
        u, core = state_args(gid, slot)
        d = state_dir(u["id"], gid)
        for ext in ("bin", "json"):
            try:
                (d / ("%s-%s.%s" % (core, slot, ext))).unlink()
            except FileNotFoundError:
                pass
        return jsonify({"ok": True})

    @app.get("/api/games/<gid>/cart")
    def game_cart(gid):
        """O cartucho em si (para os nucleos alternativos, que rodam o cartucho direto, sem exportar)."""
        need_user()
        r = game_row(gid)
        f = Path(app.config["CARTS"]) / r["relpath"]
        if not f.is_file():
            abort(404, "Arquivo do cartucho sumiu da pasta.")
        resp = send_file(f, mimetype="application/octet-stream", max_age=0)
        resp.headers["X-Cart-Name"] = re.sub(r"[^A-Za-z0-9._-]", "_", f.name)[:80]
        return resp

    @app.get("/frame/game.js")
    def frame_js():
        u = need_user()
        gid = request.args.get("g", "")
        game_row(gid)
        v = versao_do_usuario(u, gid)
        w = request.args.get("w") == "1"
        if not export_ready(gid, v, w):
            abort(404)
        # max_age 0: o endereco e o mesmo para todas as versoes; o navegador confere (ETag) e baixa de novo se trocou
        return send_file(export_dir(gid, v, w) / "game.js", mimetype="text/javascript", max_age=0)

    @app.get("/frame/game.wasm")
    def frame_wasm():
        u = need_user()
        gid = request.args.get("g", "")
        game_row(gid)
        v = versao_do_usuario(u, gid)
        if not export_ready(gid, v, True):
            abort(404)
        return send_file(export_dir(gid, v, True) / "game.wasm", mimetype="application/wasm", max_age=0)

    ctx.export_dir = export_dir
    ctx.export_ready = export_ready
    ctx.export_clear = export_clear
