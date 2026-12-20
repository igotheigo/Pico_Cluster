"""PicoCluster - banco de dados (SQLite), usuarios e preferencias basicas.
Parte do servidor (antes tudo no create_app do app.py). registrar(ctx) cria as rotas e funcoes desta parte;
no comeco, os nomes que ela usa das partes registradas ANTES (ctx.nome); ctx.nome no meio do codigo = parte registrada DEPOIS.
No fim, ctx.nome = nome para o que as outras partes usam."""
from .comum import *  # noqa: F401,F403


def registrar(ctx):
    app = ctx.app
    data = ctx.data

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
        if "tokens" not in cols:        # tamanho do codigo em tokens (-1 = ainda nao lido); pequeno demais = nao e jogo
            c0.execute("ALTER TABLE games ADD COLUMN tokens INTEGER NOT NULL DEFAULT -1")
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

    ctx.db = db
    ctx.set_setting = set_setting
    ctx.setting = setting
