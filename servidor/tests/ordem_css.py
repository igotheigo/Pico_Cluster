"""Confere se juntar/separar/reordenar o CSS pode ter mudado a tela: procura pares de regras que TROCARAM de ordem, tem a mesma
especificidade, mexem na mesma propriedade e podem pegar o mesmo elemento (o ultimo pedaco do seletor tem algo em comum).
Uso: ordem_css.py antes.css depois1.css depois2.css ...  (os 'depois' na ordem do index.html)"""
import re
import sys

import tinycss2


def regras(texto, origem):
    out = []

    def walk(nodes, media):
        for n in nodes:
            if n.type == "qualified-rule":
                sel = tinycss2.serialize(n.prelude).strip()
                decls = tinycss2.parse_declaration_list(n.content, skip_whitespace=True, skip_comments=True)
                props = {d.lower_name: (tinycss2.serialize(d.value).strip(), d.important) for d in decls if d.type == "declaration"}
                for s in split_sel(sel):
                    out.append({"sel": s, "media": media, "props": props, "src": origem})
            elif n.type == "at-rule" and n.lower_at_keyword in ("media", "supports") and n.content:
                walk(tinycss2.parse_rule_list(n.content, skip_whitespace=True, skip_comments=True), media + "@" + tinycss2.serialize(n.prelude).strip())
    walk(tinycss2.parse_stylesheet(texto, skip_whitespace=True, skip_comments=True), "")
    return out


def split_sel(sel):
    parts, depth, cur = [], 0, ""
    for ch in sel:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append(cur.strip()); cur = ""
        else:
            cur += ch
    parts.append(cur.strip())
    return [p for p in parts if p]


def spec(s):
    s2 = re.sub(r"::?[a-z-]+\(([^()]*)\)", r" \1 ", s)            # :is(x) / :not(x) contam o de dentro (aproximado)
    ids = len(re.findall(r"#[\w-]+", s2))
    cls = len(re.findall(r"\.[\w-]+|\[[^\]]+\]|:(?!:)[\w-]+", s2))
    els = len(re.findall(r"(?:^|[\s>+~(])([a-z][\w-]*)", s2)) + len(re.findall(r"::[\w-]+", s2))
    return (ids, cls, els)


def sujeito(s):
    ult = re.split(r"[\s>+~]+(?![^()]*\))", s.strip())[-1]
    return set(re.findall(r"[.#][\w-]+|^[a-z][\w-]*|::[\w-]+", ult))


def main():
    antes = regras(open(sys.argv[1]).read(), "antes")
    depois = []
    for f in sys.argv[2:]:
        depois += regras(open(f).read(), f)
    pos = {}
    for i, r in enumerate(depois):
        pos.setdefault((r["sel"], r["media"], tuple(sorted(r["props"].items()))), []).append(i)
    idx = []
    for r in antes:
        k = (r["sel"], r["media"], tuple(sorted(r["props"].items())))
        assert pos.get(k), "regra sumiu: %s %s" % (r["sel"], r["media"])
        idx.append(pos[k].pop(0))
    assert len(idx) == len(depois), "quantidade de regras mudou: %d -> %d" % (len(antes), len(depois))
    suspeitos = 0
    for i in range(len(antes)):
        for j in range(i + 1, len(antes)):
            if idx[j] > idx[i]:
                continue                                   # mesma ordem relativa
            a, b = antes[i], antes[j]
            comuns = set(a["props"]) & set(b["props"])
            if not comuns or spec(a["sel"]) != spec(b["sel"]):
                continue
            sa, sb = sujeito(a["sel"]), sujeito(b["sel"])
            if sa and sb and not (sa & sb):
                continue
            comuns = {p for p in comuns if a["props"][p][1] == b["props"][p][1]}   # !important de um lado so: a ordem nao decide
            if not comuns:
                continue
            iguais = all(a["props"][p] == b["props"][p] for p in comuns)
            if iguais:
                continue
            suspeitos += 1
            print("TROCOU DE ORDEM: %r [%s]  x  %r [%s]  props: %s" % (a["sel"], a["media"], b["sel"], b["media"], sorted(comuns)))
    print("%d regras conferidas; %d par(es) suspeito(s)" % (len(antes), suspeitos))
    return 1 if suspeitos else 0


if __name__ == "__main__":
    sys.exit(main())
