"""esquema inicial

O esquema tal como existia antes do Alembic (o que o antigo
`Base.metadata.create_all` + `garantir_colunas` deixavam na base de dados),
incluindo faixas.popularidade. Escrito a partir do autogenerate contra uma
base de dados vazia e revisto a mao contra os modelos de tugle/db.py.

As bases de dados que ja existiam antes (a de producao) nao correm esta
revisao: sao marcadas como 0001 no arranque — ver tugle/migracoes.py.

Revision ID: 0001
Revises:
Create Date: 2026-12-03 00:41:26.284163

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0001"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "faixas",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("titulo", sa.String(), nullable=False),
        sa.Column("artista", sa.String(), nullable=False),
        sa.Column("album", sa.String(), nullable=False),
        sa.Column("capa", sa.String(), nullable=False),
        sa.Column("audio_origem", sa.String(), nullable=False),
        sa.Column("genero", sa.String(), nullable=False),
        sa.Column("decada", sa.Integer(), nullable=True),
        sa.Column("adicionada_em", sa.String(), nullable=False),
        sa.Column("ultima_utilizacao", sa.String(), nullable=True),
        sa.Column("popularidade", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "puzzles",
        sa.Column("data", sa.String(), nullable=False),
        sa.Column("conteudo", sa.JSON(), nullable=False),
        sa.PrimaryKeyConstraint("data"),
    )
    op.create_table(
        "jogadores",
        sa.Column("codigo", sa.String(), nullable=False),
        sa.Column("nome", sa.String(), nullable=False),
        sa.Column("total", sa.Integer(), nullable=False),
        sa.Column("sem_ajuda", sa.Integer(), nullable=False),
        sa.Column("streak", sa.Integer(), nullable=False),
        sa.Column("atualizado_em", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("codigo"),
    )
    op.create_table(
        "amizades",
        sa.Column("codigo", sa.String(), nullable=False),
        sa.Column("amigo", sa.String(), nullable=False),
        sa.Column("criada_em", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("codigo", "amigo"),
    )
    op.create_table(
        "contas",
        sa.Column("email", sa.String(), nullable=False),
        sa.Column("senha_hash", sa.String(), nullable=False),
        sa.Column("nome", sa.String(), nullable=False),
        sa.Column("codigo", sa.String(), nullable=False),
        sa.Column("criada_em", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("email"),
    )
    op.create_table(
        "sessoes_conta",
        sa.Column("token", sa.String(), nullable=False),
        sa.Column("email", sa.String(), nullable=False),
        sa.Column("criada_em", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("token"),
    )
    op.create_table(
        "progresso_conta",
        sa.Column("email", sa.String(), nullable=False),
        sa.Column("puzzle_id", sa.String(), nullable=False),
        sa.Column("conteudo", sa.JSON(), nullable=False),
        sa.Column("concluido", sa.Boolean(), nullable=False),
        sa.Column("sem_ajuda", sa.Boolean(), nullable=True),
        sa.Column("atualizado_em", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("email", "puzzle_id"),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("progresso_conta")
    op.drop_table("sessoes_conta")
    op.drop_table("contas")
    op.drop_table("amizades")
    op.drop_table("jogadores")
    op.drop_table("puzzles")
    op.drop_table("faixas")
