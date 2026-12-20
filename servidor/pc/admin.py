"""PicoCluster - Admin: usuarios, cadastro aberto, status do PICO-8, limpar cache.
Parte do servidor (antes tudo no create_app do app.py). registrar(ctx) cria as rotas e funcoes desta parte;
no comeco, os nomes que ela usa das partes registradas ANTES (ctx.nome); ctx.nome no meio do codigo = parte registrada DEPOIS.
No fim, ctx.nome = nome para o que as outras partes usam."""
from .comum import *  # noqa: F401,F403


def registrar(ctx):
    app = ctx.app
    body = ctx.body
    clean_pw = ctx.clean_pw
    data = ctx.data
    db = ctx.db
    make_user = ctx.make_user
    need_admin = ctx.need_admin
    pico8_version = ctx.pico8_version
    public_user = ctx.public_user
    set_setting = ctx.set_setting
    setting = ctx.setting

    # ---------------- admin ----------------
    def admins_left(excluding=None):
        q = "SELECT COUNT(*) c FROM users WHERE is_admin=1 AND active=1"
        a = ()
        if excluding is not None:
            q += " AND id<>?"
            a = (excluding,)
        return db().execute(q, a).fetchone()["c"]

    @app.get("/api/admin/users")
    def admin_users():
        need_admin()
        rows = db().execute("SELECT * FROM users ORDER BY username").fetchall()
        return jsonify({"users": [public_user(r) for r in rows], "signup_open": setting("signup_open") == "1"})

    @app.post("/api/admin/users")
    def admin_create_user():
        need_admin()
        j = body()
        uid = make_user(j.get("username"), j.get("password"), admin=bool(j.get("is_admin")))
        if j.get("curator"):
            db().execute("UPDATE users SET curator=1 WHERE id=?", (uid,)); db().commit()
        if j.get("store"):
            db().execute("UPDATE users SET store=1 WHERE id=?", (uid,)); db().commit()
        return jsonify({"ok": True, "id": uid})

    @app.patch("/api/admin/users/<int:uid>")
    def admin_patch_user(uid):
        me = need_admin()
        u = db().execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        if u is None:
            abort(404)
        j = body()
        new_admin = bool(j["is_admin"]) if "is_admin" in j else bool(u["is_admin"])
        new_active = bool(j["active"]) if "active" in j else bool(u["active"])
        if (not (new_admin and new_active)) and u["is_admin"] and u["active"] and admins_left(excluding=uid) == 0:
            abort(409, "Precisa sobrar pelo menos um administrador ativo.")
        new_cur = bool(j["curator"]) if "curator" in j else bool(u["curator"])
        new_store = bool(j["store"]) if "store" in j else bool(u["store"])
        db().execute("UPDATE users SET is_admin=?, active=?, curator=?, store=? WHERE id=?",
                     (int(new_admin), int(new_active), int(new_cur), int(new_store), uid))
        if j.get("password"):
            db().execute("UPDATE users SET pw_hash=? WHERE id=?", (generate_password_hash(clean_pw(j["password"])), uid))
        db().commit()
        return jsonify({"ok": True})

    @app.put("/api/admin/settings")
    def admin_settings():
        need_admin()
        j = body()
        if "signup_open" in j:
            set_setting("signup_open", "1" if j["signup_open"] else "0")
        return jsonify({"ok": True, "signup_open": setting("signup_open") == "1"})

    @app.get("/api/admin/status")
    def admin_status():
        need_admin()
        binp = Path(app.config["BIN"])
        ex = data / "exports"
        size = sum(f.stat().st_size for f in ex.rglob("*") if f.is_file())
        vs = ctx.versoes()
        return jsonify({"pico8": bool(vs), "pico8_dat": bool(vs) and all((v["dir"] / "pico8.dat").is_file() for v in vs), "pico8_version": pico8_version(),
                        "pico8_versions": [{"ver": v["ver"], "arq": v["arq"], "dat": (v["dir"] / "pico8.dat").is_file(),
                                            "pronto": ctx.comando_pico8(v) is not None} for v in vs],
                        "carts_dir": str(app.config["CARTS"]), "carts_dir_ok": Path(app.config["CARTS"]).is_dir(),
                        "games": db().execute("SELECT COUNT(*) c FROM games WHERE present=1").fetchone()["c"],
                        "games_small": db().execute("SELECT COUNT(*) c FROM games WHERE present=1 AND tokens>=0 AND tokens<?",
                                                    (ctx.min_tokens(),)).fetchone()["c"],
                        "exports": len(list(ex.rglob("game.html"))), "exports_bytes": size})

    @app.post("/api/admin/clear-cache")
    def admin_clear_cache():
        need_admin()
        ex = data / "exports"
        for d in list(ex.iterdir()):
            shutil.rmtree(d, ignore_errors=True)
        return jsonify({"ok": True})
    return
