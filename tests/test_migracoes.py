"""Migracoes no arranque (tugle.migracoes), contra ficheiros SQLite
temporarios: sem rede e sem tocar no tugle.db do repositorio."""

import asyncio

from alembic.autogenerate import compare_metadata
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import inspect, text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from tugle.db import Base
from tugle.migracoes import TABELAS_REVISAO_BASE, aplicar_migracoes, configuracao_alembic

# a ultima revisao (o arranque leva sempre a base de dados ate aqui)
REVISAO_HEAD = ScriptDirectory.from_config(configuracao_alembic()).get_current_head()


def _correr(motor, funcao):
    """Corre `funcao(conexao_sincrona)` numa transacao e devolve o resultado."""
    async def _tudo():
        async with motor.begin() as conexao:
            return await conexao.run_sync(funcao)
    return asyncio.run(_tudo())


def _migrar(motor):
    asyncio.run(aplicar_migracoes(motor))


def _estado(conexao):
    return {
        "tabelas": set(inspect(conexao).get_table_names()),
        "revisao": MigrationContext.configure(conexao).get_current_revision(),
        "colunas_faixas": {c["name"] for c in inspect(conexao).get_columns("faixas")},
        "colunas_jogadores": {c["name"] for c in inspect(conexao).get_columns("jogadores")},
        "diferencas": compare_metadata(MigrationContext.configure(conexao), Base.metadata),
    }


def _motor(tmp_path):
    # NullPool: cada asyncio.run tem o seu ciclo de eventos, nao se reaproveitam ligacoes
    return create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'teste.db'}", poolclass=NullPool)


def test_base_vazia_cria_tudo_e_fica_na_ultima_revisao(tmp_path):
    motor = _motor(tmp_path)
    _migrar(motor)
    estado = _correr(motor, _estado)
    assert set(TABELAS_REVISAO_BASE) | {"alembic_version"} == estado["tabelas"]
    assert estado["revisao"] == REVISAO_HEAD
    assert "popularidade" in estado["colunas_faixas"]
    assert "segredo_hash" in estado["colunas_jogadores"]
    # o esquema criado pelas migracoes bate certo com os modelos — se isto
    # falhar depois de mexer em tugle/db.py, falta criar uma migracao nova
    assert estado["diferencas"] == []


def test_base_antiga_sem_popularidade_e_acertada_e_marcada(tmp_path):
    motor = _motor(tmp_path)

    def criar_como_antes(conexao):
        # o que o antigo create_all deixava numa base de dados criada antes
        # de faixas.popularidade existir (em SQLite o garantir_colunas
        # falhava sempre, por isso a coluna nunca chegava a ser criada)
        Base.metadata.create_all(conexao)
        conexao.execute(text("ALTER TABLE faixas DROP COLUMN popularidade"))
        # e jogadores.segredo_hash so veio depois, na revisao 0002
        conexao.execute(text("ALTER TABLE jogadores DROP COLUMN segredo_hash"))
        conexao.execute(text(
            "INSERT INTO faixas (id, titulo, artista, album, capa, audio_origem, genero, adicionada_em) "
            "VALUES ('1', 'Chuva', 'Mariza', '', '', 'x', '', '2026-01-01')"
        ))
        conexao.execute(text("INSERT INTO puzzles (data, conteudo) VALUES ('2026-01-01', '{}')"))

    _correr(motor, criar_como_antes)
    assert "popularidade" not in _correr(motor, _estado)["colunas_faixas"]

    _migrar(motor)
    estado = _correr(motor, _estado)
    # marcada como 0001 e depois levada ate a ultima revisao
    assert estado["revisao"] == REVISAO_HEAD
    assert "popularidade" in estado["colunas_faixas"]
    assert "segredo_hash" in estado["colunas_jogadores"]
    assert estado["diferencas"] == []

    def dados(conexao):
        faixa = [tuple(r) for r in conexao.execute(text("SELECT titulo, popularidade FROM faixas"))]
        puzzles = conexao.execute(text("SELECT count(*) FROM puzzles")).scalar()
        return faixa, puzzles

    assert _correr(motor, dados) == ([("Chuva", 0)], 1)


def test_arrancar_duas_vezes_nao_muda_nada(tmp_path):
    motor = _motor(tmp_path)
    _migrar(motor)
    antes = _correr(motor, _estado)
    _migrar(motor)
    depois = _correr(motor, _estado)
    assert antes == depois


def test_base_antiga_sem_tabela_jogadores_nao_falha_na_0002(tmp_path):
    """Numa base de dados antiga a que falte a tabela jogadores, o arranque
    cria-a a partir dos modelos atuais (ja com segredo_hash) antes de marcar
    como 0001 — a 0002 nao pode tentar acrescentar a coluna outra vez."""
    motor = _motor(tmp_path)

    def criar_sem_jogadores(conexao):
        Base.metadata.create_all(conexao, tables=[Base.metadata.tables["faixas"], Base.metadata.tables["puzzles"]])

    _correr(motor, criar_sem_jogadores)
    _migrar(motor)
    estado = _correr(motor, _estado)
    assert estado["revisao"] == REVISAO_HEAD
    assert "segredo_hash" in estado["colunas_jogadores"]
    assert estado["diferencas"] == []
