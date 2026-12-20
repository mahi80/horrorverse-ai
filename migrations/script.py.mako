"""\u007bmessage\u007d

Revision ID: \u007bup_revision\u007d
Revises: \u007bdown_revision\u007d
Create Date: \u007bcreate_date\u007d
"""
from alembic import op
import sqlalchemy as sa
\u007bimports if imports else ""\u007d

revision = \u007brepr(up_revision)\u007d
down_revision = \u007brepr(down_revision)\u007d
branch_labels = \u007brepr(branch_labels)\u007d
depends_on = \u007brepr(depends_on)\u007d


def upgrade() -> None:
    \u007bupgrades or "pass"\u007d


def downgrade() -> None:
    \u007bdowngrades or "pass"\u007d
