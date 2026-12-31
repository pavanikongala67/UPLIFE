"""merge documents and notifications migrations

Revision ID: 794d30852d72
Revises: 44276d7cbfbb, aabd3bdd0346
Create Date: 2026-12-31 11:16:30.363489

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '794d30852d72'
down_revision: Union[str, Sequence[str], None] = ('44276d7cbfbb', 'aabd3bdd0346')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
