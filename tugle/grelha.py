"""Gerador da grelha de palavras cruzadas."""

from __future__ import annotations

from tugle.texto import normalizar


def gerar_grelha(entradas: list[dict]) -> dict:
    itens = sorted(
        (
            {"entradaId": e["id"], "palavra": normalizar(e["resposta"])}
            for e in entradas if len(normalizar(e["resposta"])) >= 2
        ),
        key=lambda i: -len(i["palavra"]),
    )
    if not itens:
        return {"erro": "sem respostas válidas"}

    mapa: dict[tuple[int, int], str] = {}
    colocadas: list[dict] = []
    falhadas: list[str] = []

    def testar(p, r, c, direcao):
        if any(b["r"] == r and b["c"] == c and b["dir"] == direcao for b in colocadas):
            return None  # já há uma palavra a começar exatamente aqui, na mesma direção
        dr, dc = (1, 0) if direcao == "down" else (0, 1)
        if mapa.get((r - dr, c - dc)):
            return None
        if mapa.get((r + dr * len(p), c + dc * len(p))):
            return None
        cruz = 0
        for i, letra in enumerate(p):
            rr, cc = r + dr * i, c + dc * i
            existente = mapa.get((rr, cc))
            if existente:
                if existente != letra:
                    return None
                cruz += 1
            else:
                pr, pc = (1, 0) if direcao == "across" else (0, 1)
                if mapa.get((rr - pr, cc - pc)) or mapa.get((rr + pr, cc + pc)):
                    return None
        return cruz

    def assentar(item, r, c, direcao):
        dr, dc = (1, 0) if direcao == "down" else (0, 1)
        for i, letra in enumerate(item["palavra"]):
            mapa[(r + dr * i, c + dc * i)] = letra
        colocadas.append({**item, "r": r, "c": c, "dir": direcao})

    assentar(itens[0], 0, 0, "across")

    def centro():
        if not colocadas:
            return 0.0, 0.0
        return (sum(p["r"] for p in colocadas) / len(colocadas),
                sum(p["c"] for p in colocadas) / len(colocadas))

    def melhor_encaixe(item):
        melhor = None
        cr, cc = centro()
        for base in list(colocadas):
            nova_dir = "down" if base["dir"] == "across" else "across"
            for bi, lb in enumerate(base["palavra"]):
                for wi, lw in enumerate(item["palavra"]):
                    if lb != lw:
                        continue
                    br = base["r"] + (bi if base["dir"] == "down" else 0)
                    bc = base["c"] + (bi if base["dir"] == "across" else 0)
                    r = br - (wi if nova_dir == "down" else 0)
                    c = bc - (wi if nova_dir == "across" else 0)
                    cruz = testar(item["palavra"], r, c, nova_dir)
                    if not cruz:
                        continue
                    nota = cruz * 100 - (abs(r - cr) + abs(c - cc))
                    if not melhor or nota > melhor["nota"]:
                        melhor = {"r": r, "c": c, "dir": nova_dir, "nota": nota}
        return melhor

    # Várias passagens: uma palavra que não encaixou na primeira ronda pode
    # encaixar depois de outras já estarem colocadas — não deitar fora à primeira.
    pendentes = itens[1:]
    progresso = True
    while progresso and pendentes:
        progresso = False
        restantes = []
        for item in pendentes:
            melhor = melhor_encaixe(item)
            if melhor:
                assentar(item, melhor["r"], melhor["c"], melhor["dir"])
                progresso = True
            else:
                restantes.append(item)
        pendentes = restantes
    falhadas = [p["palavra"] for p in pendentes]

    if not colocadas:
        return {"erro": "nada encaixou"}

    def extremo_r(p):
        return p["r"] + (len(p["palavra"]) - 1 if p["dir"] == "down" else 0)
    def extremo_c(p):
        return p["c"] + (len(p["palavra"]) - 1 if p["dir"] == "across" else 0)

    min_r = min(p["r"] for p in colocadas)
    min_c = min(p["c"] for p in colocadas)
    max_r = max(extremo_r(p) for p in colocadas)
    max_c = max(extremo_c(p) for p in colocadas)
    for p in colocadas:
        p["r"] -= min_r
        p["c"] -= min_c
    colocadas.sort(key=lambda p: (p["r"], p["c"]))

    numeros: dict[tuple[int, int], int] = {}
    proximo = 1
    for p in colocadas:
        chave = (p["r"], p["c"])
        if chave not in numeros:
            numeros[chave] = proximo
            proximo += 1
        p["num"] = numeros[chave]

    return {
        "linhas": max_r - min_r + 1,
        "colunas": max_c - min_c + 1,
        "colocadas": colocadas,
        "falhadas": falhadas,
    }
