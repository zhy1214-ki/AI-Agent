"""Add persistent request ownership and immutable result cache; no old-table changes."""
from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "analysis_requests",
        sa.Column("request_id", sa.String(36), primary_key=True),
        sa.Column("analysis_id", sa.String(36), nullable=False, unique=True),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("session_id", sa.String(36), nullable=True),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("response", sa.JSON(), nullable=True),
        sa.Column("lease_until", sa.DateTime(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )


def downgrade():
    # Destructive rollback must never run automatically.
    op.drop_table("analysis_requests")
