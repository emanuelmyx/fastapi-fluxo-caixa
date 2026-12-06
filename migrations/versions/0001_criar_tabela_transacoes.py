"""criar tabela transacoes

Revision ID: 0001
Revises:
Create Date: 2026-12-06
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "transacoes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("tipo", sa.Enum("entrada", "saida", name="tipo_transacao"), nullable=False),
        sa.Column("descricao", sa.String(length=255), nullable=False),
        sa.Column("valor", sa.Numeric(12, 2), nullable=False),
        sa.Column("data", sa.Date(), nullable=False),
        sa.Column("categoria", sa.String(length=100), nullable=True),
        sa.Column(
            "criado_em",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index("ix_transacoes_tipo", "transacoes", ["tipo"])
    op.create_index("ix_transacoes_data", "transacoes", ["data"])


def downgrade() -> None:
    op.drop_index("ix_transacoes_data", table_name="transacoes")
    op.drop_index("ix_transacoes_tipo", table_name="transacoes")
    op.drop_table("transacoes")
    sa.Enum(name="tipo_transacao").drop(op.get_bind(), checkfirst=True)
