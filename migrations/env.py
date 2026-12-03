"""Ambiente do Alembic para o Tugle.

Corre de duas maneiras:

- Pela linha de comandos (`alembic upgrade head`, `alembic revision
  --autogenerate ...`): abre o seu proprio motor assincrono a partir de
  DATABASE_URL, com a mesma logica do servidor (tugle.config.preparar_url_bd),
  por isso funciona tanto com sqlite+aiosqlite como com postgresql+asyncpg.
- A partir do servidor (tugle.migracoes, no arranque): recebe em
  config.attributes["connection"] uma ligacao ja aberta, dentro de
  `run_sync`, e usa-a tal como esta — sem asyncio.run, para nao criar um
  segundo ciclo de eventos dentro do que ja esta a correr.
"""

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import create_async_engine

from tugle.config import BASE_DE_DADOS, _connect_args
from tugle.db import Base

config = context.config
target_metadata = Base.metadata

conexao_externa = config.attributes.get("connection")

# So configura o logging quando corre pela linha de comandos: dentro do
# servidor, o fileConfig mexeria nos loggers do uvicorn.
if conexao_externa is None and config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)


def correr_offline() -> None:
    """`alembic upgrade head --sql`: escreve o SQL em vez de o executar."""
    context.configure(
        url=BASE_DE_DADOS,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=BASE_DE_DADOS.startswith("sqlite"),
    )
    with context.begin_transaction():
        context.run_migrations()


def correr_com_ligacao(conexao: Connection) -> None:
    context.configure(
        connection=conexao,
        target_metadata=target_metadata,
        # O SQLite nao sabe alterar colunas com ALTER TABLE: com isto, o
        # autogenerate escreve as alteracoes em modo "batch" (recria a tabela).
        render_as_batch=conexao.dialect.name == "sqlite",
    )
    with context.begin_transaction():
        context.run_migrations()


async def correr_com_motor_proprio() -> None:
    motor = create_async_engine(BASE_DE_DADOS, connect_args=_connect_args, poolclass=pool.NullPool)
    async with motor.connect() as conexao:
        await conexao.run_sync(correr_com_ligacao)
    await motor.dispose()


if context.is_offline_mode():
    correr_offline()
elif conexao_externa is not None:
    correr_com_ligacao(conexao_externa)
else:
    asyncio.run(correr_com_motor_proprio())
