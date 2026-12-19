"""Cola o bloco num bash interativo de verdade (pty): digitado e com bracketed paste, fim de linha LF e CR."""
import os
import pty
import select
import subprocess
import time
from pathlib import Path

import pytest

from test_instalar import env  # noqa: F401  (fixture)

BLOCK = (Path(__file__).resolve().parent.parent / "picocluster-bloco.txt").read_text()


def paste(env, bracketed, eol):
    tmp, e = env
    e = dict(e, PS1="$ ", TERM="xterm")
    m, s = pty.openpty()
    p = subprocess.Popen(["bash", "--norc", "--noprofile", "-i"], stdin=s, stdout=s, stderr=s, env=e, cwd=str(tmp), start_new_session=True)
    os.close(s)
    out = b""

    def pump(t):
        nonlocal out
        end = time.time() + t
        while time.time() < end:
            r, _, _ = select.select([m], [], [], 0.1)
            if r:
                try:
                    out += os.read(m, 65536)
                except OSError:
                    return
    pump(0.5)
    data = BLOCK.replace("\n", eol)
    if bracketed:
        os.write(m, b"\x1b[200~" + data.encode() + b"\x1b[201~")
    else:
        for i in range(0, len(data), 256):
            os.write(m, data[i:i + 256].encode()); pump(0.02)
    end = time.time() + 60
    while time.time() < end and b"Para desfazer" not in out and b"ERRO" not in out:
        pump(0.3)
    pump(1.0)
    os.write(m, b"echo FIM-$((40+2))\r"); pump(1.5)
    os.write(m, b"exit\r"); pump(0.5)
    p.kill()
    return out.decode("utf8", "replace")


@pytest.mark.parametrize("bracketed", [False, True])
@pytest.mark.parametrize("eol", ["\n", "\r"])
def test_paste(env, bracketed, eol):  # noqa: F811
    out = paste(env, bracketed, eol)
    tmp = env[0]
    assert "PRONTO: PicoCluster no ar" in out, out[-1500:]
    assert "FIM-42" in out, "a sessao do terminal nao sobreviveu"
    assert (tmp / "pc" / "app" / "app.py").is_file()
