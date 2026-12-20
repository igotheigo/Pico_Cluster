"""PicoCluster - servidor. Biblioteca, usuarios, saves e exportacao do PICO-8 nativo.

O jogo roda no NAVEGADOR (HTML exportado pelo PICO-8 oficial). O servidor cuida de
login, biblioteca, exportacao (cache) e saves por usuario e por jogo.
Nenhum arquivo do PICO-8 e versionado: o binario e os cartuchos ficam so na VM.
"""
import base64
import hashlib
import io
import json
import os
import random
import re
import secrets
import shutil
import sqlite3
import subprocess
import tempfile
import threading
import time
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from flask import Flask, Response, abort, g, jsonify, request, send_file, send_from_directory, session
from werkzeug.security import check_password_hash, generate_password_hash

import bbs
import cartinfo

HERE = Path(__file__).resolve().parent
COMPAT_LEVELS = ("nao_funciona", "falhas", "perfeito")   # "nao testado" = sem registro
CORES = ("nativo", "fake08", "retro8")                              # emuladores (avaliacao de compatibilidade e por emulador)
STATUSES = ("jogando", "concluido", "quero_jogar")
THEMES = ("branco", "preto", "picocluster", "candy", "sun", "aurora", "1996")
USER_RE = re.compile(r"^[a-z0-9_.-]{3,32}$")
MAX_SAVE_BYTES = 4 * 1024 * 1024
KEEP_BACKUPS = 5
META_V = 4  # versao da leitura de titulo/autor/tags; subir para reler todos os cartuchos (2 = tags, 3 = tag musica, 4 = so musica longa)
# Jogos de varios cartuchos: para load("#nome") o player do PICO-8 pergunta a Lexaloffle a versao mais nova
# (.../bbs/cpost_lister3.php?nfo=1&...&lid=nome) e depois baixa (.../bbs/get_cart.php?...&lid=nome-7). No navegador isso falha
# ("DOWNLOAD FAILED"). Este script, posto antes do game.js, desvia os dois pedidos (XHR e fetch) para o PicoCluster
# (/api/bbs/nfo e /api/bbs/cart), que responde com o arquivo da pasta ou baixa da Lexaloffle (se o usuario tiver a Loja).
FRAME_JS = ("<script id=\"pc-bbs\">(function(){function m(u){try{var s=String(u),l=(s.match(/[?&]lid=([^&#]*)/)||[])[1]||'';"
            "if(s.indexOf('/bbs/get_cart.php')>=0){window.__pcBbs=(window.__pcBbs||[]).concat(['cart:'+l]);return '/api/bbs/cart?lid='+l;}"
            "if(s.indexOf('/bbs/cpost_lister3.php')>=0&&/[?&]nfo=1/.test(s)){window.__pcBbs=(window.__pcBbs||[]).concat(['nfo:'+l]);"
            "return '/api/bbs/nfo?lid='+l;}}catch(e){}return null;}"
            "var o=XMLHttpRequest.prototype.open;XMLHttpRequest.prototype.open=function(a,u){var n=m(u);if(n)arguments[1]=n;"
            "return o.apply(this,arguments);};if(window.fetch){var f=window.fetch;window.fetch=function(r,i){var n=m(typeof r==='string'?r:"
            "(r&&r.url));return f.call(this,n||r,i);};}"
            # o jogo nao le o controle sozinho: o PicoCluster le (com os botoes remapeados) e escreve em pico8_buttons por jogador
            "try{Object.defineProperty(navigator,'getGamepads',{value:function(){return [];},configurable:true});}catch(e){}"
            "})();</script>")
FRAME_CSS = ("<style id=\"pc-frame\">html,body{margin:0 !important;padding:0 !important;width:100%;height:100%;overflow:hidden !important;"
             "background:#000 !important}body *{visibility:hidden !important}"
             "#canvas{visibility:visible !important;position:fixed !important;inset:0 !important;margin:auto !important;"
             "width:min(100vw,100vh) !important;height:min(100vw,100vh) !important;max-width:none !important;max-height:none !important;"
             "border:0 !important;image-rendering:pixelated;image-rendering:crisp-edges;image-rendering:pixelated;z-index:1}</style>")

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, pw_hash TEXT NOT NULL,
  is_admin INTEGER NOT NULL DEFAULT 0, active INTEGER NOT NULL DEFAULT 1,
  prefs TEXT NOT NULL DEFAULT '{}', created_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS games(
  id TEXT PRIMARY KEY, title TEXT NOT NULL, relpath TEXT NOT NULL, kind TEXT NOT NULL,
  size INTEGER NOT NULL, mtime REAL NOT NULL, present INTEGER NOT NULL DEFAULT 1, added_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS user_games(
  user_id INTEGER NOT NULL, game_id TEXT NOT NULL, favorite INTEGER NOT NULL DEFAULT 0,
  status TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL DEFAULT '', seconds INTEGER NOT NULL DEFAULT 0,
  last_played REAL NOT NULL DEFAULT 0, PRIMARY KEY(user_id, game_id));
CREATE TABLE IF NOT EXISTS play_days(
  user_id INTEGER NOT NULL, game_id TEXT NOT NULL, day TEXT NOT NULL, seconds INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY(user_id, game_id, day));
CREATE TABLE IF NOT EXISTS saves(
  user_id INTEGER NOT NULL, game_id TEXT NOT NULL, updated_at REAL NOT NULL, data TEXT NOT NULL,
  PRIMARY KEY(user_id, game_id));
CREATE TABLE IF NOT EXISTS save_backups(
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, game_id TEXT NOT NULL, updated_at REAL NOT NULL, data TEXT NOT NULL);
"""


def local_tz(name):
    """Fuso pelo nome (zoneinfo/tzdata); sem os dados de fuso, usa UTC-3 (o fuso do Igor nao tem horario de verao)."""
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(name)
    except Exception:
        return timezone(timedelta(hours=-3))


def next_daily(now_ts, hhmm, tz):
    """Proximo horario hh:mm (no fuso tz) depois de now_ts, em segundos desde 1970."""
    h, m = (int(x) for x in hhmm.split(":"))
    now = datetime.fromtimestamp(now_ts, tz)
    t = now.replace(hour=h, minute=m, second=0, microsecond=0)
    if t <= now:
        t = (t + timedelta(days=1)).replace(hour=h, minute=m)
    return t.timestamp()


def create_app(config=None):
    app = Flask(__name__, static_folder=None)
    cfg = {
        "DATA": os.environ.get("PICO_DATA", "/data"),
        "CARTS": os.environ.get("PICO_CARTS", "/carts"),
        "BIN": os.environ.get("PICO_BIN", "/pico8"),
        "EXPORT_TIMEOUT": 120,
        "SCAN_ON_START": True,
        "BBS_FETCH": None,                                       # testes trocam a funcao que busca na Lexaloffle
        "UPDATES_SYNC": False,                                   # testes: procurar atualizacoes sem thread
        "UPDATES_PAUSE": 0.3,                                    # pausa entre perguntas a Lexaloffle (gentileza com o site)
        "UPDATES_MAX_AGE": 26 * 3600,                            # abrir a Loja refaz a procura se a das 3h nao rodou (VM desligada)
        "UPDATES_DAILY": os.environ.get("PICO_UPDATES_DAILY", "0") == "1",   # procura diaria (ligada na imagem Docker)
        "UPDATES_AT": os.environ.get("PICO_UPDATES_AT", "03:00"),           # hora da procura diaria (pedido do Igor: 3h)
        "TZ": os.environ.get("PICO_TZ", "America/Bahia"),                   # fuso do Igor (UTC-3, sem horario de verao)
        "TOP_SYNC": False,                                       # testes: buscar o ranking "Melhores" sem thread
        "TOP_MAX_AGE": 12 * 3600,                                # ranking "Melhores" da Lexaloffle e buscado de novo depois disso
        "WATCH": os.environ.get("PICO_WATCH", "0") == "1",       # vigia a pasta de cartuchos (ligado na imagem Docker)
        "WATCH_INTERVAL": float(os.environ.get("PICO_WATCH_INTERVAL", "30")),
    }
    cfg.update(config or {})
    app.config.update(cfg)
    data = Path(cfg["DATA"])
    for sub in ("exports", "tmp"):
        (data / sub).mkdir(parents=True, exist_ok=True)
    key_file = data / "secret.key"
    if not key_file.exists():
        key_file.write_text(secrets.token_hex(32))
        os.chmod(key_file, 0o600)
    app.secret_key = key_file.read_text().strip()
    app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                      PERMANENT_SESSION_LIFETIME=60 * 60 * 24 * 30, MAX_CONTENT_LENGTH=64 * 1024 * 1024)
    locks = {}
    fails = {}
    glock = threading.Lock()

    # ---------------- banco ----------------
    def db():
        if "db" not in g:
            g.db = sqlite3.connect(str(data / "picocluster.db"), timeout=15)
            g.db.row_factory = sqlite3.Row
            g.db.execute("PRAGMA foreign_keys=ON")
        return g.db

    @app.teardown_appcontext
    def close_db(_exc):
        d = g.pop("db", None)
        if d is not None:
            d.close()

    with sqlite3.connect(str(data / "picocluster.db")) as c0:
        c0.executescript(SCHEMA)
        c0.execute("PRAGMA journal_mode=WAL")
        cols = {r[1] for r in c0.execute("PRAGMA table_info(games)")}
        if "author" not in cols:
            c0.execute("ALTER TABLE games ADD COLUMN author TEXT NOT NULL DEFAULT ''")
        if "meta_v" not in cols:
            c0.execute("ALTER TABLE games ADD COLUMN meta_v INTEGER NOT NULL DEFAULT 0")
        if "title_manual" not in cols:  # 1 = nome dado pelo admin; a varredura nao sobrescreve
            c0.execute("ALTER TABLE games ADD COLUMN title_manual INTEGER NOT NULL DEFAULT 0")
        if "tags" not in cols:          # tags automaticas lidas do codigo: "mouse,2p,save"
            c0.execute("ALTER TABLE games ADD COLUMN tags TEXT NOT NULL DEFAULT ''")
        if "sha" not in cols:           # conteudo do arquivo; o id do jogo fica estavel mesmo se o arquivo mudar
            c0.execute("ALTER TABLE games ADD COLUMN sha TEXT NOT NULL DEFAULT ''")
            c0.execute("UPDATE games SET sha=id")
        ucols = {r[1] for r in c0.execute("PRAGMA table_info(users)")}
        if "curator" not in ucols:      # Curador: avalia compatibilidade, sem poderes de admin
            c0.execute("ALTER TABLE users ADD COLUMN curator INTEGER NOT NULL DEFAULT 0")
        if "store" not in ucols:        # Loja: pode baixar cartuchos da Lexaloffle (dada pelo admin; admin sempre pode)
            c0.execute("ALTER TABLE users ADD COLUMN store INTEGER NOT NULL DEFAULT 0")
        gcols = {r[1] for r in c0.execute("PRAGMA table_info(user_games)")}
        if "core" not in gcols:         # emulador escolhido por usuario e jogo ('' = PICO-8 nativo)
            c0.execute("ALTER TABLE user_games ADD COLUMN core TEXT NOT NULL DEFAULT ''")
        c0.executescript("""
CREATE TABLE IF NOT EXISTS compat(game_id TEXT NOT NULL, core TEXT NOT NULL, level TEXT NOT NULL, note TEXT NOT NULL DEFAULT '',
  updated_by INTEGER, updated_at REAL NOT NULL, PRIMARY KEY(game_id, core));
CREATE TABLE IF NOT EXISTS collections(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, name TEXT NOT NULL, created_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS collection_games(collection_id INTEGER NOT NULL, game_id TEXT NOT NULL, added_at REAL NOT NULL,
  PRIMARY KEY(collection_id, game_id));""")

    def setting(key, default=""):
        r = db().execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return r["value"] if r else default

    def set_setting(key, value):
        db().execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                     (key, str(value)))
        db().commit()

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
        """Versao do PICO-8 instalado (o instalador grava VERSAO.txt ao lado do binario, tirada do nome do zip)."""
        try:
            v = (Path(app.config["BIN"]) / "VERSAO.txt").read_text("ascii", "replace").strip()
        except OSError:
            return None
        return v if re.fullmatch(r"[0-9][0-9a-z.]{0,15}", v) else None

    @app.get("/api/state")
    def state():
        u = current_user()
        return jsonify({"setup_needed": user_count() == 0, "signup_open": setting("signup_open") == "1",
                        "user": public_user(u) if u else None, "pico8_version": pico8_version() if u else None})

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
        for k in ("reduce_transparency", "reduce_motion", "music"):
            if k in j:
                prefs[k] = bool(j[k])
        db().execute("UPDATE users SET prefs=? WHERE id=?", (json.dumps(prefs), u["id"]))
        db().commit()
        return jsonify(prefs)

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
        return jsonify({"pico8": (binp / "pico8").is_file(), "pico8_dat": (binp / "pico8.dat").is_file(), "pico8_version": pico8_version(),
                        "carts_dir": str(app.config["CARTS"]), "carts_dir_ok": Path(app.config["CARTS"]).is_dir(),
                        "games": db().execute("SELECT COUNT(*) c FROM games WHERE present=1").fetchone()["c"],
                        "exports": len([d for d in ex.iterdir() if d.is_dir()]), "exports_bytes": size})

    @app.post("/api/admin/clear-cache")
    def admin_clear_cache():
        need_admin()
        ex = data / "exports"
        for d in list(ex.iterdir()):
            shutil.rmtree(d, ignore_errors=True)
        return jsonify({"ok": True})

    # ---------------- biblioteca ----------------
    def pretty_title(stem):
        t = re.sub(r"\.p8(\.png)?$", "", stem, flags=re.I)
        t = re.sub(r"[_]+", " ", t)
        t = re.sub(r"(?<=\w)-(?=\w)", " ", t).strip()
        return t.title() if t == t.lower() else t

    def cart_meta(p):
        """Titulo, autor e tags lidos de dentro do cartucho; sem titulo, vem do nome do arquivo."""
        try:
            t, a, tags = cartinfo.read_full(p)
        except Exception:  # cartucho estranho/corrompido: nao derruba a varredura
            t, a, tags = "", "", []
        try:
            if cartinfo.has_music(cartinfo.read_audio(p)):
                tags = list(tags) + ["musica"]   # tag interna: o leitor de musicas do lobby sorteia entre estes
        except Exception:
            pass
        if not t:   # sem titulo dentro: se veio da Loja, usa o nome e o autor que estao na Lexaloffle
            n = store_names().get(re.sub(r"\.p8(\.png)?$", "", p.name, flags=re.I).lower())
            if n:
                t, a = n[0], a or n[1]
        return (t or pretty_title(p.name)), a, ",".join(tags)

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

    scan_lock = threading.Lock()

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
            for e in rest:
                t = key(e["meta"][0])
                if not t or t == key(pretty_title(e["p"].name)):   # titulo veio do nome do arquivo: nao serve de pista
                    continue
                cands = [r for r in orphans if key(r["title"]) == t and r["id"] not in claimed]
                twins = [x for x in rest if x["meta"] and key(x["meta"][0]) == t]
                if len(cands) == 1 and len(twins) == 1:
                    e["row"] = cands[0]; claimed.add(cands[0]["id"])
            # 5) gravar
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
                        shutil.rmtree(export_dir(gid), ignore_errors=True)
                    if r["meta_v"] < META_V or changed:
                        title, author, tags = e["meta"] or cart_meta(p)
                        if r["title_manual"]:   # nome dado pelo admin fica; so as tags atualizam
                            c.execute("UPDATE games SET tags=?, meta_v=? WHERE id=?", (tags, META_V, gid))
                        else:
                            c.execute("UPDATE games SET title=?, author=?, tags=?, meta_v=? WHERE id=?", (title, author, tags, META_V, gid))
                else:
                    gid = sha
                    while gid in used_ids:   # o id antigo pode pertencer a um jogo que mudou de conteudo
                        gid = secrets.token_hex(6)
                    used_ids.add(gid)
                    title, author, tags = e["meta"] or cart_meta(p)
                    c.execute("INSERT INTO games(id,sha,title,author,tags,meta_v,relpath,kind,size,mtime,added_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                              (gid, sha, title, author, tags, META_V, rel, kind, st.st_size, st.st_mtime, time.time()))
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
        titles = {r["relpath"]: r["title"] for r in db().execute("SELECT relpath, title FROM games WHERE present=1")}
        for r in results:
            if r["status"] == "adicionado":
                r["title"] = titles.get(r["file"], r["file"])
        return jsonify({"results": results, "added": sum(1 for r in results if r["status"] == "adicionado")})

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

    @app.get("/api/games")
    def games_list():
        u = need_user()
        ug = user_games_map(u["id"])
        rows = db().execute("SELECT * FROM games WHERE present=1 ORDER BY title COLLATE NOCASE").fetchall()
        cm = compat_map()
        ranks = top_ranks(rows)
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
        j["exported"] = export_ready(gid)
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
            t, a, tg = cart_meta(Path(app.config["CARTS"]) / r["relpath"])
            db().execute("UPDATE games SET title=?, author=?, tags=?, title_manual=0, meta_v=? WHERE id=?", (t, a, tg, META_V, gid))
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
                a["song"] = cartinfo.best_song(a)   # qual musica tocar (a mais longa); None = nenhuma serve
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
        need_user()
        avoid = request.args.get("not", "")
        rows = [r for r in db().execute("SELECT id, title, author, tags FROM games WHERE present=1")
                if "musica" in (r["tags"] or "").split(",") and r["id"] != avoid]
        if not rows:
            return jsonify({"game": None})
        r = random.choice(rows)
        return jsonify({"game": {"id": r["id"], "title": r["title"], "author": r["author"]}})

    # ---------------- compatibilidade (admin ou curador avalia; todos veem) ----------------
    @app.put("/api/games/<gid>/compat")
    def game_compat(gid):
        u = need_rater()
        game_row(gid)
        j = body()
        core = j.get("core", "nativo")
        if core not in CORES:
            abort(400, "Emulador desconhecido.")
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
        if core not in CORES:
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

        def pack(ids):
            return [game_json(rows[i], ug.get(i)) for i in ids if i in rows]
        playing = sorted([i for i, v in ug.items() if v["status"] == "jogando"], key=lambda i: -ug[i]["last_played"])
        done = [i for i, v in ug.items() if v["status"] == "concluido"]
        backlog = [i for i, v in ug.items() if v["status"] == "quero_jogar"]
        recent = sorted([i for i, v in ug.items() if v["last_played"] > 0], key=lambda i: -ug[i]["last_played"])[:10]
        pick = None
        if rows:
            ids = sorted(rows)
            pick = random.Random("%s:%s" % (date.today().isoformat(), uid)).choice(ids)
        today = db().execute("SELECT COALESCE(SUM(seconds),0) s FROM play_days WHERE user_id=? AND day=?",
                             (uid, date.today().isoformat())).fetchone()["s"]
        week = db().execute("SELECT COALESCE(SUM(seconds),0) s FROM play_days WHERE user_id=? AND day>=date('now','-6 days')",
                            (uid,)).fetchone()["s"]
        total = sum(v["seconds"] for v in ug.values())
        top = sorted(ug, key=lambda i: -ug[i]["seconds"])[:5]
        return jsonify({"playing": pack(playing), "done": pack(done), "backlog": pack(backlog), "recent": pack(recent),
                        "daily_pick": pack([pick])[0] if pick else None,
                        "stats": {"today": today, "week": week, "total": total, "games_played": len([1 for v in ug.values() if v["seconds"] > 0]),
                                  "top": pack(top)}})

    # ---------------- exportacao (PICO-8 nativo, sem tela) ----------------
    def export_dir(gid):
        return data / "exports" / gid

    def export_ready(gid):
        d = export_dir(gid)
        return (d / "game.html").is_file() and (d / "game.js").is_file()

    def do_export(r):
        gid = r["id"]
        if export_ready(gid):
            return None
        with glock:
            lk = locks.setdefault(gid, threading.Lock())
        with lk:
            if export_ready(gid):
                return None
            binp = Path(app.config["BIN"])
            exe = binp / "pico8"
            if not exe.is_file():
                return "Binario do PICO-8 nao encontrado em %s." % binp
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
                log = ""
                for v in variants:
                    for f in list(work.glob("*.html")) + list(work.glob("*.js")):
                        f.unlink()
                    try:
                        p = subprocess.run([str(exe), "-home", str(home), "-root_path", str(work)] + v, cwd=str(work), env=env,
                                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=app.config["EXPORT_TIMEOUT"])
                        log = p.stdout.decode("utf8", "replace")[-400:]
                    except subprocess.TimeoutExpired:
                        log = "tempo esgotado"
                    if (work / "game.html").is_file() and (work / "game.js").is_file():
                        out = export_dir(gid)
                        tmpo = out.with_name(gid + ".part")
                        shutil.rmtree(tmpo, ignore_errors=True)
                        tmpo.mkdir(parents=True)
                        shutil.copy(work / "game.html", tmpo / "game.html")
                        shutil.copy(work / "game.js", tmpo / "game.js")
                        shutil.rmtree(out, ignore_errors=True)
                        tmpo.rename(out)
                        return None
                if "future version" in log:
                    return ("Este cartucho foi feito numa versao mais nova do PICO-8 do que a instalada no servidor. "
                            "Atualize o PICO-8 (baixe o zip amd64 mais novo na sua conta da Lexaloffle) e rode o instalador de novo.")
                return "A exportacao falhou. %s" % log
            finally:
                shutil.rmtree(work, ignore_errors=True)

    @app.post("/api/games/<gid>/export")
    def game_export(gid):
        need_user()
        r = game_row(gid)
        e = do_export(r)
        if e:
            abort(500, e)
        return jsonify({"ok": True})

    @app.errorhandler(500)
    def err500(e):
        return jsonify({"error": getattr(e, "description", "Erro interno."), "code": 500}), 500

    @app.get("/frame/game.html")
    def frame_html():
        """Caminho FIXO para todos os jogos: o IndexedDB do Emscripten depende do caminho da pagina."""
        need_user()
        gid = request.args.get("g", "")
        game_row(gid)
        if not export_ready(gid):
            abort(404, "Jogo ainda nao exportado.")
        html = (export_dir(gid) / "game.html").read_text("utf8", "replace")
        html = re.sub(r"""(["'])(?:\./)?game\.js\1""", lambda m: m.group(1) + "/frame/game.js?g=" + gid + m.group(1), html)
        # Mostra so a tela do jogo: esconde a moldura cinza, a coluna de botoes e os controles de toque do proprio PICO-8
        # (os controles sao os nossos, de vidro) e tira as barras de rolagem.
        inject = FRAME_CSS + FRAME_JS
        html = inject + html if "<head" not in html.lower() else re.sub(r"(<head[^>]*>)", lambda m: m.group(1) + inject, html, count=1, flags=re.I)
        return Response(html, mimetype="text/html", headers={"Cache-Control": "no-store"})

    # ---------------- emuladores alternativos (FAKE-08...): frame proprio com o nucleo em WebAssembly ----------------
    CORE_JS = {"fake08": "fake08.js", "retro8": "retro8.js"}

    @app.get("/frame/core.html")
    def frame_core():
        """Mesmo papel do /frame/game.html, mas com um nucleo de codigo aberto (static/cores) e o corehost.js.
        Caminho fixo para todos os jogos (o IndexedDB dos saves e o mesmo)."""
        need_user()
        gid, core = request.args.get("g", ""), request.args.get("core", "")
        game_row(gid)
        if core not in CORE_JS:
            abort(404, "Emulador desconhecido.")
        html = ("<!doctype html><html lang=\"pt-BR\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width\">"
                "<style>html,body{margin:0;width:100%;height:100%;overflow:hidden;background:#000}"
                "#canvas{display:block;width:100%;height:100%;object-fit:contain;image-rendering:pixelated;image-rendering:crisp-edges}"
                ".pc-err{position:fixed;inset:0;display:grid;place-items:center;padding:1rem;text-align:center;color:#fff;font:600 15px system-ui;white-space:pre-line}</style>"
                "</head><body><canvas id=\"canvas\" width=\"128\" height=\"128\"></canvas>"
                "<script>window.pico8_buttons=[0,0,0,0,0,0,0,0];window.pico8_mouse=[0,0,0];</script>"
                "<script src=\"/static/cores/" + CORE_JS[core] + "\"></script><script src=\"/static/corehost.js\"></script></body></html>")
        return Response(html, mimetype="text/html", headers={"Cache-Control": "no-store"})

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
        need_user()
        gid = request.args.get("g", "")
        game_row(gid)
        if not export_ready(gid):
            abort(404)
        return send_file(export_dir(gid) / "game.js", mimetype="text/javascript", max_age=3600)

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
        if cur is not None and cur["updated_at"] > float(base) + 1e-6 and not j.get("force"):
            return jsonify({"error": "O servidor tem um save mais novo.", "code": 409, "server_updated_at": cur["updated_at"]}), 409
        if cur is not None:
            if cur["data"] == raw:
                return jsonify({"ok": True, "updated_at": cur["updated_at"], "unchanged": True})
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

    @app.get("/static/<path:name>")
    def static_files(name):
        if name.endswith(".wasm"):   # o navegador so compila WebAssembly em streaming com o tipo certo
            return send_from_directory(HERE / "static", name, max_age=0, mimetype="application/wasm")
        return send_from_directory(HERE / "static", name, max_age=0)

    @app.get("/healthz")
    def healthz():
        return jsonify({"ok": True})

    if app.config["SCAN_ON_START"]:
        try:
            scan_library()
        except Exception as e:  # nao impedir o servidor de subir
            app.logger.warning("varredura inicial falhou: %s", e)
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
    return app


app = None


def get_app():
    global app
    if app is None:
        app = create_app()
        import logging
        app.logger.setLevel(logging.INFO)   # "docker logs picocluster" mostra os pedidos de cartuchos extras (diagnostico)
    return app


if __name__ == "__main__":
    get_app().run(host="0.0.0.0", port=int(os.environ.get("PORT", "8090")))
