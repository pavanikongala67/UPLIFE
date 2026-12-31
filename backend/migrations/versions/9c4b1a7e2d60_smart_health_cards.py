"""add smart health cards

Revision ID: 9c4b1a7e2d60
Revises: d5c22565c158
Create Date: 2026-12-29
"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "9c4b1a7e2d60"
down_revision: Union[str, Sequence[str], None] = "d5c22565c158"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "smart_health_cards",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("card_id", sa.String(length=36), nullable=False),
        sa.Column("qr_token", sa.String(length=64), nullable=False),
        sa.Column("blood_group", sa.String(length=3), nullable=False),
        sa.Column("medical_conditions", sa.Text(), nullable=False),
        sa.Column("allergies", sa.Text(), nullable=False),
        sa.Column("current_medications", sa.Text(), nullable=False),
        sa.Column("emergency_contact_name", sa.String(length=120), nullable=False),
        sa.Column("emergency_contact_phone", sa.String(length=10), nullable=False),
        sa.Column("emergency_contact_relationship", sa.String(length=60), nullable=False),
        sa.Column("emergency_access_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id"),
        sa.UniqueConstraint("card_id"),
        sa.UniqueConstraint("qr_token"),
    )

    op.create_index("ix_smart_health_cards_user_id", "smart_health_cards", ["user_id"])
    op.create_index("ix_smart_health_cards_card_id", "smart_health_cards", ["card_id"])
    op.create_index("ix_smart_health_cards_qr_token", "smart_health_cards", ["qr_token"])


def downgrade() -> None:
    op.drop_index("ix_smart_health_cards_qr_token", table_name="smart_health_cards")
    op.drop_index("ix_smart_health_cards_card_id", table_name="smart_health_cards")
    op.drop_index("ix_smart_health_cards_user_id", table_name="smart_health_cards")
    op.drop_table("smart_health_cards")