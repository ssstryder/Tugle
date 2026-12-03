"""Configuracao: fuso horario, morada da Deezer, variaveis de ambiente
(DATABASE_URL, ADMIN_KEY) e constantes do gerador de puzzles."""

from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from zoneinfo import ZoneInfo

# Pasta raiz do repositorio (onde estao os .html, o favicon, o alembic.ini,
# etc.) — o pacote tugle/ vive dentro dela.
RAIZ = Path(__file__).resolve().parent.parent

LISBOA = ZoneInfo("Europe/Lisbon")
DEEZER = "https://api.deezer.com"


def preparar_url_bd(url: str) -> tuple[str, dict]:
    """Aceita a morada tal como os serviços de Postgres a dão (ex.: Neon,
    Supabase) e ajusta-a para o que o SQLAlchemy assíncrono precisa:
    driver 'asyncpg' explícito, e SSL passado corretamente em vez de na
    query string (onde o asyncpg às vezes não o percebe bem)."""
    if url.startswith("postgres://"):
        url = "postgresql+asyncpg://" + url[len("postgres://"):]
    elif url.startswith("postgresql://"):
        url = "postgresql+asyncpg://" + url[len("postgresql://"):]

    if "+asyncpg" not in url:
        return url, {}

    partes = urlsplit(url)
    query = dict(parse_qsl(partes.query))
    query.pop("sslmode", None)
    query.pop("ssl", None)
    query.pop("channel_binding", None)
    url_limpo = urlunsplit((partes.scheme, partes.netloc, partes.path, urlencode(query), partes.fragment))
    return url_limpo, {"ssl": "require"}


BASE_DE_DADOS, _connect_args = preparar_url_bd(
    os.environ.get("DATABASE_URL", "sqlite+aiosqlite:///tugle.db")
)
DIAS_ATE_REPETIR = 45      # uma faixa só volta a sair passado este tempo
TAMANHO_MINIMO_CATALOGO = 1000

CHAVE_ADMIN = os.environ.get("ADMIN_KEY", "")

ENTRADAS_POR_PUZZLE = 16

# A Deezer recorta os 30s de antevisão a começar algures na música, muitas
# vezes ainda em desvanecimento/intro. Saltar uns segundos costuma aproximar
# do refrão — não há forma de o garantir sem analisar o áudio a sério.
INICIO_EXCERTO_SEGUNDOS = 6
