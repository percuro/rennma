"""A break from training: which one was answered

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-29 18:20:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0009'
down_revision: Union[str, Sequence[str], None] = '0008'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table('training_profiles', schema=None) as batch_op:
        batch_op.add_column(sa.Column('pause_answered', sa.Date(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table('training_profiles', schema=None) as batch_op:
        batch_op.drop_column('pause_answered')
