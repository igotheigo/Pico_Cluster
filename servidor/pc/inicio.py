"""PicoCluster - pagina do app, arquivos da tela, healthz e o que liga ao subir (varredura, vigia, procura das 3h).
Parte do servidor (antes tudo no create_app do app.py). registrar(ctx) cria as rotas e funcoes desta parte;
no comeco, os nomes que ela usa das partes registradas ANTES (ctx.nome); ctx.nome no meio do codigo = parte registrada DEPOIS.
No fim, ctx.nome = nome para o que as outras partes usam."""
from .comum import *  # noqa: F401,F403


def registrar(ctx):
    app = ctx.app
    check_folder = ctx.check_folder
    scan_library = ctx.scan_library
    start_daily_check = ctx.start_daily_check

    # ---------------- front-end ----------------
    @app.get("/")
    def index():
        return send_from_directory(HERE / "static", "index.html", max_age=0)

    @app.get("/manifest.webmanifest")
    def manifest():   # modo offline: o navegador le isto para "instalar como app"
        return send_from_directory(HERE / "static", "manifest.webmanifest", max_age=0, mimetype="application/manifest+json")

    @app.get("/sw.js")
    def service_worker():   # na raiz para valer para o site todo (escopo "/")
        r = send_from_directory(HERE / "static", "sw.js", max_age=0, mimetype="text/javascript")
        r.headers["Cache-Control"] = "no-cache"
        return r

    # app Android (pasta android/ do projeto): endereco curto para baixar na TV box pelo app Downloader. Sem login: o APK
    # e so a "casca" que abre o servidor (nada do PICO-8 nem da conta), e o servidor so e visto pelo Tailscale.
    @app.get("/app.apk")
    def app_apk():
        p = HERE / "static" / "PicoCluster.apk"
        if not p.is_file():
            abort(404)
        return send_file(p, mimetype="application/vnd.android.package-archive", as_attachment=True,
                         download_name="PicoCluster.apk", max_age=0)

    @app.get("/static/<path:name>")
    def static_files(name):
        if name.endswith(".wasm"):   # o navegador so compila WebAssembly em streaming com o tipo certo
            return send_from_directory(HERE / "static", name, max_age=0, mimetype="application/wasm")
        return send_from_directory(HERE / "static", name, max_age=0)

    @app.get("/healthz")
    def healthz():
        return jsonify({"ok": True})

    # lista de jogos com milhares de cartuchos passa de 1 MB: comprimida fica ~10x menor (celular pelo Tailscale)
    @app.after_request
    def comprimir(resp):
        if (resp.status_code == 200 and resp.mimetype == "application/json" and not resp.direct_passthrough
                and "Content-Encoding" not in resp.headers and "gzip" in request.headers.get("Accept-Encoding", "")):
            raw = resp.get_data()
            if len(raw) >= 16384:
                resp.set_data(gzip.compress(raw, 5))
                resp.headers["Content-Encoding"] = "gzip"
                resp.headers["Content-Length"] = str(len(resp.get_data()))
        if resp.mimetype == "application/json":
            resp.vary.add("Accept-Encoding")
        return resp

    if app.config["SCAN_ON_START"]:
        def varredura_inicial():
            try:
                scan_library()
            except Exception as e:  # nao impedir o servidor de subir
                app.logger.warning("varredura inicial falhou: %s", e)
        if app.config.get("SCAN_BG"):
            # na imagem Docker: com milhares de cartuchos (ou depois de mudar a leitura de nomes) a 1a varredura pode levar
            # minutos; em segundo plano o servidor ja responde (o instalador espera o /healthz) e a biblioteca completa chega depois
            threading.Thread(target=varredura_inicial, name="varredura-inicial", daemon=True).start()
        else:
            varredura_inicial()
    if app.config["WATCH"]:
        def watcher():
            while True:
                try:
                    check_folder()
                except Exception as e:  # pasta sumiu por um instante, etc.: tenta de novo depois
                    app.logger.warning("vigia da pasta: %s", e)
                time.sleep(app.config["WATCH_INTERVAL"])
        threading.Thread(target=watcher, name="vigia-cartuchos", daemon=True).start()
    if app.config["UPDATES_DAILY"]:
        def daily():
            tz = local_tz(app.config["TZ"])
            while True:
                alvo = next_daily(time.time(), app.config["UPDATES_AT"], tz)
                while time.time() < alvo:                  # dorme em pedacos: aguenta o relogio da VM sendo acertado
                    time.sleep(min(300, max(1, alvo - time.time())))
                try:
                    start_daily_check()
                except Exception as e:
                    app.logger.warning("atualizacoes (diaria): %s", e)
        threading.Thread(target=daily, name="atualizacoes-3h", daemon=True).start()
    app.start_daily_check = start_daily_check          # testes
    return
