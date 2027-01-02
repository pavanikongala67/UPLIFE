"""merge health cards and emergency migrations

Revision ID: 15921069706a
Revises: 38e7a1100368, 9c4b1a7e2d60
Create Date: 2027-01-02 15:05:10.356001

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '15921069706a'
down_revision: Union[str, Sequence[str], None] = ('38e7a1100368', '9c4b1a7e2d60')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
