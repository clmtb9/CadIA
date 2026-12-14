"""Add persistent Phase 3 execution records.

Revision ID: 20261214_0004
Revises: 20261214_0003
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20261214_0004"
down_revision: Union[str, Sequence[str], None] = "20261214_0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "execution_records",
        sa.Column("id", sa.String(length=128), nullable=False),
        sa.Column("plan_id", sa.String(length=128), nullable=False),
        sa.Column("operation_id", sa.String(length=128), nullable=False),
        sa.Column("idempotency_key", sa.String(length=256), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("snapshot_hash", sa.String(length=64), nullable=False),
        sa.Column("cadwork_ids_json", sa.Text(), nullable=False),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("error_detail", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["plan_id"], ["plans.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_execution_records_plan_id", "execution_records", ["plan_id"])
    op.create_index("ix_execution_records_operation_id", "execution_records", ["operation_id"])
    op.create_index("ix_execution_records_idempotency_key", "execution_records", ["idempotency_key"])


def downgrade() -> None:
    op.drop_index("ix_execution_records_idempotency_key", table_name="execution_records")
    op.drop_index("ix_execution_records_operation_id", table_name="execution_records")
    op.drop_index("ix_execution_records_plan_id", table_name="execution_records")
    op.drop_table("execution_records")
