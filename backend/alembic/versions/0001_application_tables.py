"""Create application sessions and analysis records."""
from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "chat_sessions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "analysis_records",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("session_id", sa.String(36), sa.ForeignKey("chat_sessions.id"), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("generated_sql", sa.Text(), nullable=False),
        sa.Column("analysis_result", sa.JSON(), nullable=False),
        sa.Column("chart_config", sa.JSON(), nullable=True),
        sa.Column("query_result", sa.JSON(), nullable=False),
        sa.Column("execution_status", sa.String(24), nullable=False),
        sa.Column("execution_time_ms", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_analysis_records_session_id", "analysis_records", ["session_id"])
    op.create_index("ix_analysis_records_created_at", "analysis_records", ["created_at"])


def downgrade():
    op.drop_index("ix_analysis_records_created_at", table_name="analysis_records")
    op.drop_index("ix_analysis_records_session_id", table_name="analysis_records")
    op.drop_table("analysis_records")
    op.drop_table("chat_sessions")
