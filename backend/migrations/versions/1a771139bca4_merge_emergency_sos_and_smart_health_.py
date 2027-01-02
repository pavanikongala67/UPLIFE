"""merge emergency SOS and smart health card migrations

Revision ID: 1a771139bca4
Revises: 38e7a1100368, 9c4b1a7e2d60
Create Date: 2027-01-02 12:37:53.628844

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '1a771139bca4'
down_revision: Union[str, Sequence[str], None] = ('38e7a1100368', '9c4b1a7e2d60')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
