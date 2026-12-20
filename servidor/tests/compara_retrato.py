"""Compara dois retratos da tela (tests/retrato.py). Sem diferencas = a tela ficou identica. Uso: compara_retrato.py antes.json depois.json"""
import json
import sys


def chave(e):
    return "%s%s[%s]" % ("  " * e["d"], e["t"], e["a"][:90])


def sem_head(lista):
    """O <head> (quais arquivos de estilo/script carregam) nao e tela: fica de fora."""
    out, dentro = [], False
    for e in lista:
        if e["d"] == 1:
            dentro = e["t"] == "head"
        if not dentro:
            out.append(e)
    return out


def main(a, b, limite=40):
    A, B = json.load(open(a)), json.load(open(b))
    A = {k: sem_head(v) for k, v in A.items()}; B = {k: sem_head(v) for k, v in B.items()}
    difs = 0
    for k in sorted(set(A) | set(B)):
        if k not in A or k not in B:
            print("TELA so em um dos dois:", k); difs += 1
            continue
        ea, eb = A[k], B[k]
        if len(ea) != len(eb):
            print("%s: quantidade de elementos %d -> %d" % (k, len(ea), len(eb))); difs += 1
        for x, y in zip(ea, eb):
            if (x["t"], x["a"], x["x"]) != (y["t"], y["a"], y["x"]):
                print("%s: elemento diferente\n   antes:  %s %r\n   depois: %s %r" % (k, chave(x), x["x"], chave(y), y["x"])); difs += 1
                break
            if x["r"] != y["r"]:
                print("%s: %s posicao/tamanho %s -> %s" % (k, chave(x), x["r"], y["r"])); difs += 1
            for p in sorted(set(x["s"]) | set(y["s"])):
                if x["s"].get(p) != y["s"].get(p):
                    print("%s: %s %s: %r -> %r" % (k, chave(x), p, x["s"].get(p), y["s"].get(p))); difs += 1
            if difs > limite:
                print("... (parei em %d diferencas)" % difs)
                return 1
    n = sum(len(v) for v in A.values())
    print("IGUAL: %d telas, %d elementos, nenhuma diferenca" % (len(A), n) if not difs else "%d diferenca(s)" % difs)
    return 1 if difs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
