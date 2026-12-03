"""Migracoes do esquema (Alembic), aplicadas no arranque da app.

Ha tres casos possiveis quando o servidor arranca:

1. Base de dados vazia: `upgrade head` cria tudo a partir das migracoes.
2. Base de dados de antes do Alembic (tem as tabelas mas nao tem
   `alembic_version` — e o caso da producao na primeira vez): acerta-se o
   esquema com a revisao 0001 (o que o antigo `create_all` +
   `garantir_colunas` fazia), marca-se como 0001 sem correr nada, e so
   depois `upgrade head` aplica o que vier a seguir.
3. Base de dados ja versionada: `upgrade head` (nao faz nada se ja estiver
   na ultima revisao).

Tudo corre numa so transacao, na ligacao assincrona do proprio servidor
(via `run_sync`), sem criar um segundo ciclo de eventos. Em Postgres, se
algum passo falhar, nada fica a meio."""

from __future__ import annotations

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from sqlalchemy import inspect, text
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import AsyncEngine

from tugle.config import RAIZ
from tugle.db import Base

FICHEIRO_ALEMBIC = RAIZ / "alembic.ini"

# A revisao que corresponde ao esquema que existia antes do Alembic.
REVISAO_BASE = "0001"

# As tabelas que a revisao 0001 cria. Servem para reconhecer uma base de
# dados antiga (caso 2) e, nesse caso, para criar alguma que falte — tal como
# o antigo create_all fazia a cada arranque.
TABELAS_REVISAO_BASE = (
    "faixas", "puzzles", "jogadores", "amizades",
    "contas", "sessoes_conta", "progresso_conta",
)

# Colunas que foram acrescentadas a modelos ja em producao antes de haver
# Alembic. O create_all nunca as criava em tabelas que ja existiam, por isso
# eram acrescentadas a mao no arranque (o antigo garantir_colunas). So sao
# precisas no caminho das bases de dados antigas, antes de as marcar como 0001.
COLUNAS_LEGADO = [
    ("faixas", "popularidade", "INTEGER NOT NULL DEFAULT 0"),
]

# Numero arbitrario mas fixo para o pg_advisory_xact_lock: se dois processos
# arrancarem ao mesmo tempo contra o mesmo Postgres, o segundo espera que o
# primeiro acabe de migrar em vez de tentar fazer o mesmo em paralelo.
CHAVE_BLOQUEIO_POSTGRES = 7461230001


def configuracao_alembic(conexao: Connection | None = None) -> Config:
    """A configuracao do alembic.ini da raiz, com a ligacao do servidor
    (se houver) para o migrations/env.py a usar em vez de abrir outra."""
    cfg = Config(str(FICHEIRO_ALEMBIC))
    if conexao is not None:
        cfg.attributes["connection"] = conexao
    return cfg


def _garantir_colunas_legado(conexao: Connection) -> None:
    """Idempotente: so acrescenta a coluna se ainda nao existir. Usa o
    inspetor em vez de `ADD COLUMN IF NOT EXISTS` porque o SQLite nao
    conhece essa sintaxe (o antigo garantir_colunas falhava sempre em
    SQLite e so mostrava um aviso)."""
    inspetor = inspect(conexao)
    for tabela, coluna, tipo in COLUNAS_LEGADO:
        existentes = {c["name"] for c in inspetor.get_columns(tabela)}
        if coluna in existentes:
            continue
        print(f"[tugle] a acrescentar a coluna em falta {tabela}.{coluna}")
        conexao.execute(text(f"ALTER TABLE {tabela} ADD COLUMN {coluna} {tipo}"))


def _migrar(conexao: Connection) -> None:
    if conexao.dialect.name == "postgresql":
        conexao.execute(text(f"SELECT pg_advisory_xact_lock({CHAVE_BLOQUEIO_POSTGRES})"))

    revisao = MigrationContext.configure(conexao).get_current_revision()
    tabelas = set(inspect(conexao).get_table_names())
    cfg = configuracao_alembic(conexao)

    if revisao is None and tabelas & set(TABELAS_REVISAO_BASE):
        print(f"[tugle] base de dados anterior ao Alembic: a acertar o esquema e a marcar como {REVISAO_BASE}")
        # So cria as tabelas da 0001 que faltem (checkfirst), nunca mexe nas
        # que ja existem. Usa os modelos atuais, por isso assume que essas
        # tabelas nao mudaram desde a 0001 — so importa numa base de dados
        # antiga a que falte alguma tabela, o que na pratica nao acontece.
        em_falta = [
            Base.metadata.tables[nome] for nome in TABELAS_REVISAO_BASE
            if nome not in tabelas and nome in Base.metadata.tables
        ]
        if em_falta:
            Base.metadata.create_all(conexao, tables=em_falta)
        _garantir_colunas_legado(conexao)
        command.stamp(cfg, REVISAO_BASE)

    command.upgrade(cfg, "head")


async def aplicar_migracoes(motor: AsyncEngine) -> None:
    """Leva a base de dados ate a ultima revisao. Chamado no arranque."""
    async with motor.begin() as conexao:
        await conexao.run_sync(_migrar)
