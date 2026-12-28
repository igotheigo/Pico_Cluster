"""PicoCluster - servidor. Biblioteca, usuarios, saves e exportacao do PICO-8 nativo.

O jogo roda no NAVEGADOR (HTML exportado pelo PICO-8 oficial). O servidor cuida de
login, biblioteca, exportacao (cache) e saves por usuario e por jogo.
Nenhum arquivo do PICO-8 e versionado: o binario e os cartuchos ficam so na VM.

As rotas ficam em pc/<parte>.py (ver ESTRUTURA.md); aqui so a configuracao e a ordem das partes.
"""
from types import SimpleNamespace

from pc.comum import *  # noqa: F401,F403  (testes e o gunicorn importam create_app, local_tz, next_daily daqui)
from pc import admin, banco, biblioteca, contas, inicio, jogar, jogos, loja, pequenos, pico8, saves, tv

# ordem de registro (cada parte pode usar o que as anteriores ja deixaram em ctx)
PARTES = (banco, pico8, contas, admin, biblioteca, pequenos, loja, jogos, jogar, saves, tv, inicio)


def create_app(config=None):
    app = Flask(__name__, static_folder=None)
    cfg = {
        "DATA": os.environ.get("PICO_DATA", "/data"),
        "CARTS": os.environ.get("PICO_CARTS", "/carts"),
        "BIN": os.environ.get("PICO_BIN", "/pico8"),
        "EXPORT_TIMEOUT": 120,
        "SCAN_ON_START": True,
        "SCAN_BG": os.environ.get("PICO_SCAN_BG", "0") == "1",          # 1a varredura em segundo plano (ligado na imagem Docker)
        "BBS_FETCH": None,                                       # testes trocam a funcao que busca na Lexaloffle
        "UPDATES_SYNC": False,                                   # testes: procurar atualizacoes sem thread
        "UPDATES_PAUSE": 0.3,                                    # pausa entre perguntas a Lexaloffle (gentileza com o site)
        "UPDATES_MAX_AGE": 26 * 3600,                            # abrir a Loja refaz a procura se a das 3h nao rodou (VM desligada)
        "UPDATES_DAILY": os.environ.get("PICO_UPDATES_DAILY", "0") == "1",   # procura diaria (ligada na imagem Docker)
        "UPDATES_AT": os.environ.get("PICO_UPDATES_AT", "03:00"),           # hora da procura diaria (pedido do Igor: 3h)
        "TZ": os.environ.get("PICO_TZ", "America/Bahia"),                   # fuso do Igor (UTC-3, sem horario de verao)
        "TOP_SYNC": False,                                       # testes: buscar o ranking "Melhores" sem thread
        "TOP_MAX_AGE": 12 * 3600,                                # ranking "Melhores" da Lexaloffle e buscado de novo depois disso
        "MIN_TOKENS": int(os.environ.get("PICO_MIN_TOKENS", "500")),   # minimo para ser jogo, ate o admin escolher outro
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
    ctx = SimpleNamespace(app=app, data=data, fails=fails, glock=glock, locks=locks)
    for parte in PARTES:
        parte.registrar(ctx)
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
