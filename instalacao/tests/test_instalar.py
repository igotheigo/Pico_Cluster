"""Testes do instalador com fakes. Cada cenario confere arquivos finais, mensagens e o que NAO pode mudar."""
import os
import subprocess
import tarfile
import zipfile
from pathlib import Path

import pytest

import fakes

HERE = Path(__file__).resolve().parent
SCRIPT = (HERE.parent / "instalar.sh").read_text()
REPO = HERE.parent.parent
REV = [l.split("=", 1)[1] for l in SCRIPT.splitlines() if l.startswith("REV=")][0]


@pytest.fixture()
def env(tmp_path):
    fakes.install(tmp_path / "bin")
    st = tmp_path / "state"; st.mkdir()
    media = tmp_path / "media"; carts = media / "roms" / "roms" / "pico"; carts.mkdir(parents=True)
    (carts / "jogo.p8.png").write_bytes(b"png")
    with zipfile.ZipFile(media / "pico-8_0.2.5g_amd64.zip", "w") as z:
        z.writestr("pico-8/pico8", "#!/bin/sh\n"); z.writestr("pico-8/pico8.dat", "dat"); z.writestr("pico-8/license.txt", "l")
    tgz = tmp_path / "src.tgz"
    with open(tgz, "wb") as f:
        subprocess.run(["git", "-C", str(REPO), "archive", "--format=tar.gz", "--prefix=Pico_Cluster-%s/" % REV, REV], stdout=f, check=True)
    e = dict(os.environ, PATH="%s:%s" % (tmp_path / "bin", os.environ["PATH"]), FAKE_STATE=str(st), FAKE_TGZ=str(tgz),
             PC_BASE=str(tmp_path / "pc"), PC_CARTS=str(carts), PC_MEDIA=str(media), TMPDIR=str(tmp_path / "tmp"))
    (tmp_path / "tmp").mkdir()
    return tmp_path, e


def run(env, **extra):
    e = dict(env[1]); e.update(extra)
    p = subprocess.run(["bash"], input=SCRIPT, env=e, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=120)
    return p.stdout


def leftovers(tmp):
    return list((tmp / "tmp").iterdir())


def test_fresh_install(env):
    tmp, _ = env
    out = run(env)
    assert "PRONTO" in out and "exportacao de um cartucho real" in out, out
    assert "modo leve para a TV: funciona no PICO-8 0.2.5g" in out and "LEVE_" not in out
    pc = tmp / "pc"
    assert (pc / "app" / "app.py").is_file() and (pc / "app" / "static" / "player.js").is_file()
    v = pc / "pico8" / "0.2.5g"                                   # uma pasta por versao do PICO-8
    assert (v / "pico8").stat().st_mode & 0o111 and (v / "pico8.dat").is_file() and (v / "ARQ").read_text().strip() == "amd64"
    comp = (pc / "app" / "docker-compose.yml").read_text()
    assert 'P8_ARM: "0"' in comp and "Versoes do PICO-8: 0.2.5g" in out
    assert "network_mode: bridge" in comp  # sem rede nova: a VM esgotou as faixas do Docker
    assert '"100.80.17.50:8097:8090"' in comp and ":/carts:ro" not in comp and ":/carts " in comp and ":/pico8:ro" in comp
    assert "rm -rf %s" % pc in out and "apaga tambem usuarios e saves" in out
    assert leftovers(tmp) == []
    assert not list(pc.glob("*.bak-*"))


def test_second_run_nothing_to_do(env):
    tmp, _ = env
    run(env)
    calls_before = (tmp / "state" / "calls").read_text().count(" up ")
    out = run(env)
    assert "Nada a fazer" in out, out
    assert (tmp / "state" / "calls").read_text().count(" up ") == calls_before
    assert not list((tmp / "pc").glob("*.bak-*"))


def test_update_keeps_data_and_backs_up(env):
    tmp, _ = env
    run(env)
    (tmp / "pc" / "data" / "picocluster.db").write_text("meus saves")
    (tmp / "pc" / "app" / "app.py").write_text("versao velha")
    out = run(env)
    assert "PRONTO" in out, out
    assert (tmp / "pc" / "data" / "picocluster.db").read_text() == "meus saves"
    bk = list((tmp / "pc").glob("app.bak-*"))
    assert len(bk) == 1 and (bk[0] / "app.py").read_text() == "versao velha"
    assert "mv %s" % bk[0] in out


def test_up_failure_fresh_leaves_nothing(env):
    tmp, _ = env
    out = run(env, FAKE_UPFAIL="1")
    assert "ERRO: o docker compose falhou" in out and "Deixei a VM como estava" in out, out
    assert not (tmp / "pc").exists() and leftovers(tmp) == []


def test_health_failure_fresh_leaves_nothing(env):
    tmp, _ = env
    out = run(env, FAKE_NOHEALTH="1")
    assert "nao respondeu" in out and "Deixei a VM como estava" in out, out
    assert not (tmp / "pc").exists()


def test_update_failure_restores_old_and_restarts(env):
    tmp, _ = env
    run(env)
    (tmp / "pc" / "app" / "app.py").write_text("versao velha")
    (tmp / "pc" / "data" / "picocluster.db").write_text("saves")
    out = run(env, FAKE_UPFAIL="1")
    assert "Deixei" in out and "como estavam" in out, out
    assert (tmp / "pc" / "app" / "app.py").read_text() == "versao velha"
    assert (tmp / "pc" / "data" / "picocluster.db").read_text() == "saves"
    assert not list((tmp / "pc").glob("*.bak-*"))


def test_port_busy(env):
    tmp, _ = env
    out = run(env, FAKE_SS="8097")
    assert "porta 8097 ja esta em uso" in out and not (tmp / "pc").exists(), out


def test_zip_missing(env):
    tmp, _ = env
    (tmp / "media" / "pico-8_0.2.5g_amd64.zip").unlink()
    out = run(env)
    assert "nao achei nenhum pico-8_*_amd64.zip" in out and not (tmp / "pc").exists(), out


def test_tampered_download_refused(env):
    tmp, e = env
    bad = tmp / "bad.tgz"
    with tarfile.open(e["FAKE_TGZ"]) as t, tarfile.open(bad, "w:gz") as o:
        for m in t.getmembers():
            f = t.extractfile(m) if m.isfile() else None
            if f and m.name.endswith("servidor/app.py"):
                data = f.read() + b"\n# alterado\n"
                m.size = len(data)
                import io
                o.addfile(m, io.BytesIO(data))
            else:
                o.addfile(m, f)
    out = run(env, FAKE_TGZ=str(bad))
    assert "nao conferem" in out and not (tmp / "pc").exists(), out


def test_no_network(env):
    tmp, _ = env
    out = run(env, FAKE_NONET="1")
    assert "nao consegui baixar" in out and not (tmp / "pc").exists(), out


def test_export_failure_warns_but_keeps(env):
    tmp, _ = env
    out = run(env, FAKE_EXPFAIL="1")
    assert "ATENCAO" in out and "libX" in out and (tmp / "pc" / "app" / "app.py").is_file(), out
    assert "Para desfazer" in out


def test_no_compose(env):
    tmp, _ = env
    out = run(env, FAKE_NOCOMPOSE="1", PATH="%s:/usr/bin:/bin" % (tmp / "bin"))
    assert "docker compose nao encontrado" in out or "docker-compose" in out


def test_extra_file_in_download_refused(env):
    tmp, e = env
    import io
    bad = tmp / "extra.tgz"
    with tarfile.open(e["FAKE_TGZ"]) as t, tarfile.open(bad, "w:gz") as o:
        for m in t.getmembers():
            o.addfile(m, t.extractfile(m) if m.isfile() else None)
        ti = tarfile.TarInfo("Pico_Cluster-%s/servidor/static/extra.js" % REV); data = b"alert(1)"; ti.size = len(data)
        o.addfile(ti, io.BytesIO(data))
    out = run(env, FAKE_TGZ=str(bad))
    assert "esperava" in out and not (tmp / "pc").exists(), out


def test_same_version_but_unhealthy_is_not_nothing_to_do(env):
    tmp, _ = env
    run(env)
    out = run(env, FAKE_NOHEALTH="1")
    assert "Nada a fazer" not in out and "nao respondeu" in out, out
    assert (tmp / "pc" / "app" / "app.py").is_file()


def test_picks_newest_zip_and_clears_export_cache(env):
    tmp, _ = env
    run(env)
    assert [p.name for p in (tmp / "pc" / "pico8").iterdir()] == ["0.2.5g"]       # versao tirada do nome do zip
    ex = tmp / "pc" / "data" / "exports" / "abc"; ex.mkdir(parents=True); (ex / "game.html").write_text("velho")
    with zipfile.ZipFile(tmp / "media" / "pico-8_0.2.7_amd64.zip", "w") as z:
        z.writestr("pico-8/pico8", "#!/bin/sh\n# 0.2.7\n"); z.writestr("pico-8/pico8.dat", "dat 0.2.7")
    out = run(env)
    assert "pico-8_0.2.7_amd64.zip" in out and "cache de jogos exportados limpo" in out, out
    assert "0.2.7" in (tmp / "pc" / "pico8" / "0.2.7" / "pico8.dat").read_text()
    assert (tmp / "pc" / "pico8" / "0.2.5g" / "pico8.dat").read_text() == "dat"            # a antiga continua (as duas lado a lado)
    assert "Versoes do PICO-8: 0.2.5g 0.2.7" in out
    assert not (tmp / "pc" / "data" / "exports").exists()


def test_same_pico8_keeps_export_cache(env):
    tmp, _ = env
    run(env)
    ex = tmp / "pc" / "data" / "exports" / "abc"; ex.mkdir(parents=True); (ex / "game.html").write_text("ok")
    (tmp / "pc" / "app" / "app.py").write_text("velho")
    out = run(env)
    assert "PRONTO" in out and (ex / "game.html").is_file(), out


def test_pico8_de_arm_pocketchip(env):
    """Zip do PocketCHIP (_chip, ARM): entra como mais uma versao, marcada armhf, e a imagem ganha o tradutor (P8_ARM=1).
    A mesma versao em PC e em ARM: fica a de PC."""
    tmp, _ = env
    for nome in ("pico-8_0.2.6b_chip.zip", "pico-8_0.2.5g_chip.zip"):
        with zipfile.ZipFile(tmp / "media" / nome, "w") as z:
            z.writestr("pico-8/pico8", "#!/bin/sh\n# arm\n"); z.writestr("pico-8/pico8.dat", "dat arm")
    out = run(env)
    assert "PRONTO" in out, out
    pc = tmp / "pc" / "pico8"
    assert sorted(p.name for p in pc.iterdir()) == ["0.2.5g", "0.2.6b"]
    assert (pc / "0.2.6b" / "ARQ").read_text().strip() == "armhf" and (pc / "0.2.6b" / "pico8").stat().st_mode & 0o111
    assert (pc / "0.2.5g" / "ARQ").read_text().strip() == "amd64" and (pc / "0.2.5g" / "pico8.dat").read_text() == "dat"
    assert "pico-8_0.2.5g_chip.zip: a versao 0.2.5g ja veio do zip de PC" in out and "Versoes do PICO-8: 0.2.5g 0.2.6b(ARM)" in out
    assert 'P8_ARM: "1"' in (tmp / "pc" / "app" / "docker-compose.yml").read_text()
    assert "exportacao de um cartucho real em cada versao" in out and leftovers(tmp) == []


def test_modo_leve_que_falha_nao_e_erro(env):
    """Sem a exportacao em WebAssembly a TV usa a normal: so avisa, a instalacao continua PRONTA."""
    out = run(env, FAKE_LEVEFAIL="1")
    assert "PRONTO" in out and "modo leve para a TV: nao deu (a TV usa o normal) no PICO-8 0.2.5g: erro x" in out, out


def test_teste_de_exportacao_do_container(tmp_path):
    """O script que roda DENTRO do container, com um PICO-8 de mentira: acha o .wasm do modo leve e avisa quando nao vem."""
    m = SCRIPT.index("docker exec picocluster sh -c '") + len("docker exec picocluster sh -c '")
    sc = SCRIPT[m:SCRIPT.index("' < /dev/null > \"$TMP/exp.log\"", m)]
    assert "'" not in sc
    (tmp_path / "carts").mkdir(); (tmp_path / "carts" / "a.p8.png").write_text("x")
    for ver, leve in (("0.2.4", 0), ("0.2.5g", 1)):
        d = tmp_path / "pico8" / ver; d.mkdir(parents=True)
        (d / "pico8").write_text('#!/bin/bash\nA="${@: -1}"\ncase "$A" in "-w "*) B="${A#-w }"; [ %d = 1 ] || { echo "nao conheco -w"; exit 0; }; echo w > "${B%%.html}.wasm";; *) B="$A";; esac\n'
                                 'echo h > "$B"; echo j > "${B%%.html}.js"\n' % leve)
        (d / "pico8").chmod(0o755); (d / "ARQ").write_text("amd64")
    sc = sc.replace("/pico8/*/", str(tmp_path / "pico8") + "/*/").replace("find /carts", "find " + str(tmp_path / "carts"))
    out = subprocess.run(["sh", "-c", sc], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True).stdout.split("\n")
    assert out[:4] == ["EXPORT_OK 0.2.4", "LEVE_FALHOU 0.2.4: nao conheco -w", "EXPORT_OK 0.2.5g", "LEVE_OK 0.2.5g"], out


def test_export_falha_em_uma_versao_avisa(env):
    """Uma versao exporta e a outra nao (ex.: ARM sem o tradutor): avisa ATENCAO e diz qual."""
    out = run(env, FAKE_EXPPARCIAL="1")
    assert "ATENCAO" in out and "PRONTO" not in out and "0.2.6b: sem o tradutor" in out, out
