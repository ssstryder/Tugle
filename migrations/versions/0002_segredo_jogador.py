"""segredo por codigo de jogador

Acrescenta jogadores.segredo_hash: o sha256 (hex) de um segredo aleatorio
que o servidor entrega ao dispositivo na primeira escrita de um codigo. A
partir dai, so quem tiver o segredo (ou uma sessao da conta ligada a esse
codigo) pode alterar o nome, as estatisticas e as amizades do codigo.

Fica nula nos jogadores que ja existiam: o primeiro a escrever depois desta
revisao recebe o segredo (confianca no primeiro uso) — ver
tugle/rotas/jogadores.py.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-03 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import context, op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0002"
down_revision: Union[str, Sequence[str], None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Idempotente: numa base de dados anterior ao Alembic a que faltasse a
    # tabela jogadores, o tugle.migracoes cria-a a partir dos modelos atuais
    # (ja com esta coluna) antes de a marcar como 0001.
    # (Em modo offline, `--sql`, nao ha base de dados para inspecionar.)
    if not context.is_offline_mode():
        colunas = {c["name"] for c in sa.inspect(op.get_bind()).get_columns("jogadores")}
        if "segredo_hash" in colunas:
            return
    op.add_column("jogadores", sa.Column("segredo_hash", sa.String(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    # batch: o SQLite antigo nao sabe fazer DROP COLUMN diretamente
    with op.batch_alter_table("jogadores") as batch_op:
        batch_op.drop_column("segredo_hash")
