"""Bateria do bloco de senha nova: cola o bloco num bash interativo (pty), normal e colado, com docker de mentira que roda
o script de verdade num banco criado pelo PicoCluster; confere entrar, desfazer, conta inativa, sem admin e conteiner parado."""
import os, pty, re, select, shutil, subprocess, sys, time, tempfile, sqlite3
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "servidor"))
os.environ["PICO_MIN_TOKENS"] = "0"
from app import create_app
BLK = (HERE / "senha-bloco.txt").read_text()
H = {"X-PC": "1"}

def preparar(cenario):
    t = Path(tempfile.mkdtemp(prefix="sn-")); data = t / "data"; (t / "carts").mkdir()
    app = create_app({"DATA": str(data), "CARTS": str(t / "carts"), "BIN": str(t), "SCAN_ON_START": False})
    c = app.test_client()
    if cenario != "sem_admin":
        c.post("/api/setup", json={"username": "igor", "password": "segredo1"}, headers=H)
        c.post("/api/admin/users", json={"username": "bia", "password": "segredo2", "is_admin": True}, headers=H)
    else:
        c.post("/api/setup", json={"username": "igor", "password": "segredo1"}, headers=H)
        with sqlite3.connect(str(data / "picocluster.db")) as k: k.execute("UPDATE users SET is_admin=0")
    if cenario == "inativo":
        with sqlite3.connect(str(data / "picocluster.db")) as k: k.execute("UPDATE users SET active=0 WHERE username='igor'")
    fb = t / "bin"; fb.mkdir()
    (fb / "docker").write_text(f"""#!/bin/bash
echo "$*" >> {t}/docker.log
if [ "$1" = ps ]; then [ "$FAKE_DOWN" = 1 ] || echo picocluster; exit 0; fi
if [ "$1" = exec ]; then
  shift; [ "$1" = -i ] && shift; shift; shift
  if [ "$1" = - ]; then sed 's#"/data/#"{data}/#g' > {t}/s.py; exec python3 {t}/s.py; fi
  exec python3 "$1"
fi
exit 9
""")
    (fb / "docker").chmod(0o755)
    for x in ("bash", "grep", "sed", "echo", "cat", "python3", "env", "sh"):
        w = shutil.which(x)
        if w: os.symlink(w, fb / x) if not (fb / x).exists() else None
    return t, data, app, fb

def colar(fb, texto, bracket, down=False):
    pid, fd = pty.fork()
    if pid == 0:
        env = {"PATH": str(fb), "HOME": "/tmp", "TERM": "xterm", "PS1": "$ "}
        if down: env["FAKE_DOWN"] = "1"
        os.execve(str(fb / "bash"), ["bash", "--norc", "--noprofile", "-i"], env)
    out = b""; time.sleep(0.3)
    data = texto.encode()
    if bracket: data = b"\x1b[200~" + data + b"\x1b[201~"
    os.write(fd, data + b"\r" if bracket else data)
    t0 = time.time()
    while time.time() - t0 < 20:
        r, _, _ = select.select([fd], [], [], 0.5)
        if r:
            try: chunk = os.read(fd, 65536)
            except OSError: break
            out += chunk
            if b"Para desfazer" in out and out.rstrip().endswith(b"$") or b"Nada foi alterado" in out and out.rstrip().endswith(b"$") or b"ATENCAO" in out and out.rstrip().endswith(b"$"):
                break
    os.write(fd, b"exit\n"); time.sleep(0.2)
    try: os.kill(pid, 9)
    except Exception: pass
    os.waitpid(pid, 0)
    out = out.decode("utf-8", "replace").replace("\r", "")
    i = out.rfind("INSTALAR\n")      # so o que o bloco escreveu (antes disso e o eco do que foi colado)
    return out[i:] if i >= 0 else out

ok = 0; falhas = []
def check(c, m):
    global ok
    if c: ok += 1
    else: falhas.append(m); print("FALHA", m)

for bracket in (False, True):
    t, data, app, fb = preparar("normal")
    out = colar(fb, BLK, bracket)
    m = re.search(r"Senha:\s+(\S+)", out); u = re.search(r"Usuario:\s+(\S+)", out)
    check(m and u and u.group(1) == "igor", "normal: mostra usuario igor e senha (%s)" % bracket)
    check("bia" in out and "nao mexi" in out, "avisa outro admin")
    if m:
        c = app.test_client()
        check(c.post("/api/login", json={"username": "igor", "password": m.group(1)}, headers=H).status_code == 200, "entra com a senha nova")
        check(app.test_client().post("/api/login", json={"username": "bia", "password": "segredo2"}, headers=H).status_code == 200, "bia intacta")
        d = re.search(r"python (\S*desfazer-senha-\S+\.py)", out)
        check(d is not None, "mostra comando de desfazer")
        r = subprocess.run([str(fb / "docker"), "exec", "picocluster", "python", d.group(1)], capture_output=True, text=True, env={"PATH": str(fb)})
        check("Senha antiga de volta" in r.stdout, "desfazer roda")
        check(app.test_client().post("/api/login", json={"username": "igor", "password": "segredo1"}, headers=H).status_code == 200, "desfazer: senha antiga volta")
        check(app.test_client().post("/api/login", json={"username": "igor", "password": m.group(1)}, headers=H).status_code != 200, "desfazer: senha nova deixa de valer")
    check("PRONTO" in out and "Traceback" not in out and "command not found" not in out, "sem erro na colagem (%s)" % bracket)
t, data, app, fb = preparar("inativo")
out = colar(fb, BLK, True)
m = re.search(r"Senha:\s+(\S+)", out)
check(m and "reativada" in out and app.test_client().post("/api/login", json={"username": "igor", "password": m.group(1)}, headers=H).status_code == 200, "conta inativa: reativa e entra")
t, data, app, fb = preparar("sem_admin")
out = colar(fb, BLK, True)
check("nenhuma conta admin" in out and "Nada foi alterado" in out and "PRONTO" not in out, "sem admin: nao mexe")
check(not list(data.glob("desfazer-*")), "sem admin: nenhum arquivo de desfazer")
t, data, app, fb = preparar("normal")
h0 = sqlite3.connect(str(data / "picocluster.db")).execute("SELECT pw_hash FROM users").fetchall()
out = colar(fb, BLK, True, down=True)
check("nao esta rodando" in out and "PRONTO" not in out, "conteiner parado: avisa")
check(sqlite3.connect(str(data / "picocluster.db")).execute("SELECT pw_hash FROM users").fetchall() == h0, "conteiner parado: nada mudou")
print("OK", ok, "FALHAS", len(falhas))
