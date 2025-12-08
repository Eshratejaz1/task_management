"""initial setup

Revision ID: 5501ab99bf1d
Revises: 
Create Date: 2025-12-08 17:23:34.129615

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '5501ab99bf1d'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    op.execute("ALTER TABLE tasks ADD COLUMN priority VARCHAR(20);")

def downgrade():
    op.execute("ALTER TABLE tasks DROP COLUMN priority;")