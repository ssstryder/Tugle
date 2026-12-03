"""Propõe artistas novos para o catálogo, a partir dos "artistas
relacionados" da Deezer dos que já estão na lista e da tabela Top Portugal. Não altera nada: imprime uma lista
para rever à mão antes de a acrescentar a tugle/artistas.py.

    python scripts/descobrir_artistas.py --min-fans 10000
"""

from __future__ import annotations

import argparse
import collections
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tugle.artistas import ARTISTAS, ARTISTAS_INTERNACIONAIS  # noqa: E402
from tugle.texto import normalizar  # noqa: E402

DEEZER = "https://api.deezer.com"
def obter(caminho: str, **params) -> dict:
    url = f"{DEEZER}/{caminho}?{urllib.parse.urlencode(params)}"
    with urllib.request.urlopen(url, timeout=15) as r:
        return json.load(r)


def procurar_id(nome: str) -> int | None:
    dados = obter("search/artist", q=nome, limit=3).get("data", [])
    for d in dados:
        if normalizar(d["name"]) == normalizar(nome):
            return d["id"]
    return dados[0]["id"] if dados else None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-fans", type=int, default=10000)
    ap.add_argument("--min-ligacoes", type=int, default=2,
                    help="a quantos artistas da lista o novo tem de estar ligado")
    args = ap.parse_args()

    # Parte dos artistas portugueses que já estão na lista e segue os
    # "artistas relacionados" da Deezer: fica na esfera da música
    # portuguesa (a pesquisa por playlists traz sobretudo França e Brasil).
    conhecidos = {normalizar(a) for a in ARTISTAS + ARTISTAS_INTERNACIONAIS}
    ligacoes: collections.Counter = collections.Counter()
    info: dict[int, tuple[str, int]] = {}
    for nome in ARTISTAS:
        aid = procurar_id(nome)
        if not aid:
            continue
        for rel in obter(f"artist/{aid}/related", limit=20).get("data", []):
            if normalizar(rel["name"]) in conhecidos:
                continue
            ligacoes[rel["id"]] += 1
            info[rel["id"]] = (rel["name"], rel.get("nb_fan", 0))
    # e a tabela oficial Top Portugal
    for f in obter("playlist/1362519755/tracks", limit=100).get("data", []):
        art = f.get("artist") or {}
        if art and normalizar(art["name"]) not in conhecidos:
            ligacoes[art["id"]] += args.min_ligacoes
            info.setdefault(art["id"], (art["name"], obter(f"artist/{art['id']}").get("nb_fan", 0)))

    propostas = sorted(
        ((info[a][1], n, info[a][0], a) for a, n in ligacoes.items()
         if n >= args.min_ligacoes and info[a][1] >= args.min_fans),
        reverse=True,
    )
    print(f"# {len(propostas)} artistas novos (≥{args.min_ligacoes} ligações, ≥{args.min_fans} fãs)\n")
    for fans, n, nome, aid in propostas:
        print(f"{nome}\t{fans}\t{n}\t{aid}")


if __name__ == "__main__":
    main()
