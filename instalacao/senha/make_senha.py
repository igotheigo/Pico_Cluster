"""Gera senha-bloco.txt (bloco para colar na VM) com nova_senha.py embutido. Confere as regras do bloco colavel."""
from pathlib import Path

HERE = Path(__file__).resolve().parent
src = (HERE / "nova_senha.py").read_text()
assert "'" not in src and "!" not in src and "\t" not in src and "PYSENHA" not in src
blk = """# PicoCluster: senha nova para a conta admin (a antiga nao da para ver, so trocar). Cole tudo e aperte Enter.
bash <<'INSTALAR'
set -u
echo "== PicoCluster: senha nova da conta admin =="
if docker ps --format '{{.Names}}' < /dev/null | grep -qx picocluster; then :; else
  echo "ERRO: o conteiner picocluster nao esta rodando. Nada foi alterado."; exit 1; fi
OUT=$(docker exec -i picocluster python - <<'PYSENHA'
""" + src + """PYSENHA
)
RC=$?
echo "$OUT" | grep -v -e '^SENHA=' -e '^USUARIO=' -e '^BACKUP=' -e '^OBS=' -e '^OUTROS_ADMINS='
if [ "$RC" -ne 0 ]; then echo "ATENCAO: nao troquei a senha (codigo $RC)."; exit 1; fi
U=$(echo "$OUT" | sed -n 's/^USUARIO=//p'); S=$(echo "$OUT" | sed -n 's/^SENHA=//p'); B=$(echo "$OUT" | sed -n 's/^BACKUP=//p')
if [ -z "$U" ] || [ -z "$S" ] || [ -z "$B" ]; then echo "ATENCAO: resposta estranha do conteiner. Confira com: docker logs picocluster"; exit 1; fi
echo
echo "PRONTO. Entre no PicoCluster com:"
echo "   Usuario: $U"
echo "   Senha:   $S"
echo "$OUT" | sed -n 's/^OBS=/   Obs: /p'
echo "$OUT" | sed -n 's/^OUTROS_ADMINS=/   Outras contas admin (nao mexi): /p'
echo
echo "Depois de entrar, troque por uma senha sua em Ajustes > Conta > Trocar senha."
echo "Se aparecer muitas tentativas, espere 5 minutos (ou: docker restart picocluster)."
echo
echo "Para desfazer (volta a senha antiga):"
echo "   docker exec picocluster python $B"
INSTALAR
"""
for i, l in enumerate(blk.splitlines(), 1):
    assert len(l) <= 200, ("linha longa", i, len(l))
    assert "!" not in l and "\t" not in l and "\r" not in l, i
assert blk.isascii() and len(blk.encode()) < 25000
(HERE / "senha-bloco.txt").write_text(blk)
print("ok: %d bytes, %d linhas" % (len(blk.encode()), blk.count("\n")))
