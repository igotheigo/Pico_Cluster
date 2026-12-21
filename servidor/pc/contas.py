"""PicoCluster - contas: entrar, sair, primeiro acesso, preferencias e usuario atual.
Parte do servidor (antes tudo no create_app do app.py). registrar(ctx) cria as rotas e funcoes desta parte;
no comeco, os nomes que ela usa das partes registradas ANTES (ctx.nome); ctx.nome no meio do codigo = parte registrada DEPOIS.
No fim, ctx.nome = nome para o que as outras partes usam."""
from .comum import *  # noqa: F401,F403


def registrar(ctx):
    app = ctx.app
    db = ctx.db
    fails = ctx.fails
    glock = ctx.glock
    setting = ctx.setting

    # ---------------- auth ----------------
    def current_user():
        uid = session.get("uid")
        if not uid:
            return None
        u = db().execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        if u is None or not u["active"]:
            session.clear()
            return None
        return u

    def public_user(u):
        return {"id": u["id"], "username": u["username"], "is_admin": bool(u["is_admin"]), "curator": bool(u["curator"]),
                "can_rate": bool(u["is_admin"] or u["curator"]), "store": bool(u["store"]), "can_store": bool(u["is_admin"] or u["store"]),
                "active": bool(u["active"]), "prefs": json.loads(u["prefs"] or "{}")}

    def need_user():
        u = current_user()
        if u is None:
            abort(401)
        return u

    def need_store():
        """Admin ou usuario com a permissao da Loja."""
        u = need_user()
        if not (u["is_admin"] or u["store"]):
            abort(403, "Voce nao tem permissao para usar a Loja.")
        return u

    def need_rater():
        """Admin ou Curador (avaliar compatibilidade)."""
        u = need_user()
        if not (u["is_admin"] or u["curator"]):
            abort(403)
        return u

    def need_admin():
        u = need_user()
        if not u["is_admin"]:
            abort(403)
        return u

    @app.before_request
    def csrf():
        if request.method in ("POST", "PUT", "PATCH", "DELETE") and request.headers.get("X-PC") != "1":
            abort(403)

    @app.errorhandler(400)
    @app.errorhandler(401)
    @app.errorhandler(403)
    @app.errorhandler(404)
    @app.errorhandler(409)
    @app.errorhandler(413)
    def err(e):
        return jsonify({"error": getattr(e, "description", str(e)), "code": e.code}), e.code

    def body():
        j = request.get_json(silent=True)
        if not isinstance(j, dict):
            abort(400, "JSON invalido")
        return j

    def clean_user(name):
        name = (name or "").strip().lower()
        if not USER_RE.match(name):
            abort(400, "Usuario: 3 a 32 caracteres (letras, numeros, ponto, hifen, sublinhado).")
        return name

    def clean_pw(pw):
        if not isinstance(pw, str) or len(pw) < 6:
            abort(400, "A senha precisa ter pelo menos 6 caracteres.")
        if len(pw) > 200:
            abort(400, "Senha longa demais.")
        return pw

    def user_count():
        return db().execute("SELECT COUNT(*) c FROM users").fetchone()["c"]

    def make_user(name, pw, admin=False):
        name, pw = clean_user(name), clean_pw(pw)
        if db().execute("SELECT 1 FROM users WHERE username=?", (name,)).fetchone():
            abort(409, "Esse usuario ja existe.")
        cur = db().execute("INSERT INTO users(username,pw_hash,is_admin,created_at) VALUES(?,?,?,?)",
                           (name, generate_password_hash(pw), 1 if admin else 0, time.time()))
        db().commit()
        return cur.lastrowid

    def login_as(uid):
        session.clear()
        session["uid"] = uid
        session.permanent = True

    def pico8_version():
        """Versao do PICO-8 usada por padrao (a mais nova instalada; o instalador tira o nome do zip)."""
        v = ctx.versao_de("nativo")
        return v["ver"] if v and v["ver"] != "local" else None

    @app.get("/api/state")
    def state():
        u = current_user()
        return jsonify({"setup_needed": user_count() == 0, "signup_open": setting("signup_open") == "1",
                        "user": public_user(u) if u else None, "pico8_version": pico8_version() if u else None,
                        "pico8_versions": ctx.lista_cores() if u else []})

    @app.post("/api/setup")
    def setup():
        if user_count() > 0:
            abort(403, "O PicoCluster ja foi configurado.")
        j = body()
        uid = make_user(j.get("username"), j.get("password"), admin=True)
        login_as(uid)
        return jsonify({"ok": True})

    @app.post("/api/login")
    def login():
        j = body()
        name = (j.get("username") or "").strip().lower()
        key = (request.remote_addr or "?", name)
        with glock:
            n, until = fails.get(key, (0, 0))
            if until > time.time():
                abort(403, "Muitas tentativas. Espere alguns minutos.")
        u = db().execute("SELECT * FROM users WHERE username=?", (name,)).fetchone()
        ok = u is not None and check_password_hash(u["pw_hash"], j.get("password") or "")
        if not ok:
            with glock:
                n, _ = fails.get(key, (0, 0))
                n += 1
                fails[key] = (n, time.time() + 300 if n >= 5 else 0)
            abort(401, "Usuario ou senha incorretos.")
        if not u["active"]:
            abort(403, "Conta inativa. Fale com o administrador.")
        with glock:
            fails.pop(key, None)
        login_as(u["id"])
        return jsonify({"ok": True})

    @app.post("/api/logout")
    def logout():
        session.clear()
        return jsonify({"ok": True})

    @app.post("/api/signup")
    def signup():
        if setting("signup_open") != "1":
            abort(403, "O cadastro aberto esta desligado.")
        j = body()
        login_as(make_user(j.get("username"), j.get("password")))
        return jsonify({"ok": True})

    @app.post("/api/me/password")
    def my_password():
        u = need_user()
        j = body()
        if not check_password_hash(u["pw_hash"], j.get("old") or ""):
            abort(401, "Senha atual incorreta.")
        db().execute("UPDATE users SET pw_hash=? WHERE id=?", (generate_password_hash(clean_pw(j.get("new"))), u["id"]))
        db().commit()
        return jsonify({"ok": True})

    @app.get("/api/me/prefs")
    def get_prefs():
        return jsonify(json.loads(need_user()["prefs"] or "{}"))

    @app.put("/api/me/prefs")
    def put_prefs():
        u = need_user()
        j = body()
        prefs = json.loads(u["prefs"] or "{}")
        if "theme" in j:
            if j["theme"] not in THEMES:
                abort(400, "Tema invalido.")
            prefs["theme"] = j["theme"]
        if "library_size" in j:
            if j["library_size"] not in ("P", "M", "G"):
                abort(400, "Tamanho invalido.")
            prefs["library_size"] = j["library_size"]
        if "music_repeat" in j:   # quantas voltas cada musica que repete toca antes de trocar (0 = sem parar)
            if j["music_repeat"] not in (0, 1, 2, 3, 5):
                abort(400, "Repeticao invalida.")
            prefs["music_repeat"] = j["music_repeat"]
        for k in ("reduce_transparency", "reduce_motion", "music"):
            if k in j:
                prefs[k] = bool(j[k])
        db().execute("UPDATE users SET prefs=? WHERE id=?", (json.dumps(prefs), u["id"]))
        db().commit()
        return jsonify(prefs)

    ctx.body = body
    ctx.clean_pw = clean_pw
    ctx.make_user = make_user
    ctx.need_admin = need_admin
    ctx.need_rater = need_rater
    ctx.need_store = need_store
    ctx.need_user = need_user
    ctx.pico8_version = pico8_version
    ctx.public_user = public_user
