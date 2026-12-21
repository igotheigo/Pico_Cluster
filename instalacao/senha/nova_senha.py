"""PicoCluster: senha nova para a conta admin (a senha antiga nao da para ver: so a "impressao" dela fica guardada).
Roda dentro do conteiner. Guarda a impressao antiga em /data/senha-antiga-<data>.txt para poder desfazer."""
import secrets
import sqlite3
import sys
import time
from werkzeug.security import check_password_hash, generate_password_hash

DB = "/data/picocluster.db"
c = sqlite3.connect(DB, timeout=15)
admins = c.execute("SELECT id, username, active, pw_hash FROM users WHERE is_admin=1 ORDER BY id").fetchall()
if not admins:
    print("ERRO: nenhuma conta admin no banco. Nada foi alterado.")
    sys.exit(2)
uid, nome, ativo, velho = admins[0]
ts = time.strftime("%Y%m%d-%H%M%S")
bak = "/data/desfazer-senha-%s.py" % ts      # rodar este arquivo volta a senha antiga
with open(bak, "w") as f:
    f.write("import sqlite3\nc = sqlite3.connect(%r)\nc.execute(%r, (%r, %d, %d))\nc.commit()\nprint(%r)\n" % (
        DB, "UPDATE users SET pw_hash=?, active=? WHERE id=?", velho, ativo, uid, "Senha antiga de volta."))
alfa = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"   # sem l, 1, O, 0 (faceis de confundir)
senha = "".join(secrets.choice(alfa) for _ in range(10))
c.execute("UPDATE users SET pw_hash=?, active=1 WHERE id=?", (generate_password_hash(senha), uid))
c.commit()
h = c.execute("SELECT pw_hash, active FROM users WHERE id=?", (uid,)).fetchone()
if not (check_password_hash(h[0], senha) and h[1] == 1):
    c.execute("UPDATE users SET pw_hash=?, active=? WHERE id=?", (velho, ativo, uid))
    c.commit()
    print("ERRO: a senha nova nao conferiu. Deixei a conta como estava.")
    sys.exit(3)
print("USUARIO=%s" % nome)
print("SENHA=%s" % senha)
print("BACKUP=%s" % bak)
if ativo == 0:
    print("OBS=a conta estava inativa e foi reativada")
outros = [a[1] for a in admins[1:]]
if outros:
    print("OUTROS_ADMINS=%s" % ", ".join(outros))
