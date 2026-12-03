"""Limpeza dos nomes que os jogadores escolhem (perfil de jogador e conta)."""

from __future__ import annotations

import unicodedata

TAMANHO_MAXIMO_NOME = 24
NOME_POR_OMISSAO = "Jogador"

# Defesa em profundidade: o frontend tem de escapar o nome na mesma, mas
# assim nunca chega a ser guardado nada que pareça HTML.
_PROIBIDOS = set('<>"\'&')


def limpar_nome(nome: str | None) -> str:
    """Tira os caracteres perigosos (<>"'& e caracteres de controlo),
    os espaços nas pontas e corta em 24 caracteres. Se não sobrar nada,
    fica "Jogador"."""
    limpo = "".join(
        c for c in (nome or "")
        if c not in _PROIBIDOS and unicodedata.category(c) not in ("Cc", "Zl", "Zp")
    )
    limpo = limpo.strip()[:TAMANHO_MAXIMO_NOME].strip()
    return limpo or NOME_POR_OMISSAO
