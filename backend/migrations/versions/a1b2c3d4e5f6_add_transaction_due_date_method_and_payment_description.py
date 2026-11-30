"""add due_date, transaction method, payment description, replacement_payment_id

Revision ID: a1b2c3d4e5f6
Revises: f86b6dd21eb8
Create Date: 2026-11-30 09:26:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, None] = "f86b6dd21eb8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add additive nullable columns while preserving existing financial records."""
    op.add_column("transactions", sa.Column("method", sa.String(length=24), nullable=True))
    op.add_column("transactions", sa.Column("due_date", sa.Date(), nullable=True))
    op.create_index(op.f("ix_transactions_due_date"), "transactions", ["due_date"], unique=False)
    op.add_column("payments", sa.Column("description", sa.String(length=240), nullable=True))
    op.add_column("payment_reversals", sa.Column("replacement_payment_id", sa.String(length=36), nullable=True))
    with op.batch_alter_table("payment_reversals") as batch_op:
        batch_op.create_foreign_key(
            "fk_payment_reversals_replacement_payment_id",
            "payments",
            ["replacement_payment_id"],
            ["id"],
        )


def downgrade() -> None:
    """Drop additive nullable columns cleanly."""
    with op.batch_alter_table("payment_reversals") as batch_op:
        batch_op.drop_constraint("fk_payment_reversals_replacement_payment_id", type_="foreignkey")
        batch_op.drop_column("replacement_payment_id")
    with op.batch_alter_table("payments") as batch_op:
        batch_op.drop_column("description")
    op.drop_index(op.f("ix_transactions_due_date"), table_name="transactions")
    with op.batch_alter_table("transactions") as batch_op:
        batch_op.drop_column("due_date")
        batch_op.drop_column("method")
