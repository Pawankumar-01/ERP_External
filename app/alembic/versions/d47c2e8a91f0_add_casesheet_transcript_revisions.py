from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "d47c2e8a91f0"
down_revision = "c5e9f3b1d7a8"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "casesheet_transcript_revisions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("session_id", sa.String(length=36), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("original_transcript", sa.Text(), nullable=False),
        sa.Column("edited_transcript", sa.Text(), nullable=False),
        sa.Column(
            "segments",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["session_id"], ["casesheet_sessions.id"]
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "session_id", "revision", name="uq_transcript_session_revision"
        ),
    )
    op.create_index(
        "ix_transcript_session_created",
        "casesheet_transcript_revisions",
        ["session_id", "created_at"],
    )


def downgrade():
    op.drop_index(
        "ix_transcript_session_created",
        table_name="casesheet_transcript_revisions",
    )
    op.drop_table("casesheet_transcript_revisions")
