"""PicoCluster - versoes do PICO-8 instaladas na VM (pode haver mais de uma) e como rodar cada uma.
Formato do instalador: BIN/<versao>/pico8 (+ pico8.dat e ARQ = "amd64" ou "armhf").
Formato antigo (e dos testes): BIN/pico8 com VERSAO.txt ao lado.
A versao de ARM (ex.: a do PocketCHIP) roda por um tradutor de processador (qemu-arm), so na hora de exportar o jogo:
depois quem roda o jogo e o navegador, e o HTML exportado e igual ao das outras versoes.
Emulador de cada jogo (por usuario): "nativo" = a versao mais nova instalada; "p8-<versao>" = uma versao escolhida;
"fake08" e "retro8" = emuladores abertos. registrar(ctx) deixa estas funcoes em ctx para as outras partes."""
from .comum import *  # noqa: F401,F403

VER_RE = re.compile(r"[0-9][0-9a-z.]{0,15}$")
OUTROS = ("fake08", "retro8")   # emuladores abertos (WebAssembly)


def chave(v):
    """Ordena versoes: 0.2.5g < 0.2.6 < 0.2.6b < 0.2.7 < 0.2.10."""
    return [(1, int(p), "") if p.isdigit() else (0, 0, p) for p in re.findall(r"\d+|[a-z]+", v)]


def registrar(ctx):
    app = ctx.app

    def le(p, padrao=""):
        try:
            return p.read_text("ascii", "replace").strip()
        except OSError:
            return padrao

    def versoes():
        """Versoes instaladas, da mais nova para a mais velha: [{"ver", "dir", "arq"}]."""
        b = Path(app.config["BIN"])
        out = []
        if (b / "pico8").is_file():
            v = le(b / "VERSAO.txt")
            out.append({"ver": v if VER_RE.match(v) else "local", "dir": b, "arq": le(b / "ARQ", "amd64") or "amd64"})
        if b.is_dir():
            for d in sorted(b.iterdir()):
                if d.is_dir() and VER_RE.match(d.name) and (d / "pico8").is_file() and all(x["ver"] != d.name for x in out):
                    out.append({"ver": d.name, "dir": d, "arq": le(d / "ARQ", "amd64") or "amd64"})
        out.sort(key=lambda x: chave(x["ver"]), reverse=True)
        return out

    def versao_de(core):
        """Versao usada por um emulador escolhido ("nativo", "p8-0.2.5g"...); None se nao ha PICO-8 instalado."""
        vs = versoes()
        if core and core.startswith("p8-"):
            for v in vs:
                if v["ver"] == core[3:]:
                    return v
        return vs[0] if vs else None

    def e_nativo(core):
        return not core or core == "nativo" or core.startswith("p8-")

    def core_ok(core):
        if core in ("nativo",) + OUTROS:
            return True
        return bool(core) and core.startswith("p8-") and any(v["ver"] == core[3:] for v in versoes())

    def lista_cores():
        """Para a tela: [{"id", "ver", "arq"}] das versoes do PICO-8 (a 1a e "nativo", a mais nova)."""
        vs = versoes()
        return [{"id": "nativo" if i == 0 else "p8-" + v["ver"], "ver": v["ver"], "arq": v["arq"]} for i, v in enumerate(vs)]

    def comando(v):
        """Comando para rodar o pico8 desta versao (com o tradutor qemu-arm se for de ARM)."""
        exe = str(v["dir"] / "pico8")
        if v["arq"] != "armhf":
            return [exe]
        q = app.config.get("QEMU_ARM") or shutil.which("qemu-arm") or shutil.which("qemu-arm-static")
        if not q:
            return None
        return q.split() + ["-L", app.config.get("ARM_ROOT", "/usr/arm-linux-gnueabihf"), exe]

    ctx.versoes = versoes
    ctx.versao_de = versao_de
    ctx.e_nativo = e_nativo
    ctx.core_ok = core_ok
    ctx.lista_cores = lista_cores
    ctx.comando_pico8 = comando
