"""Support transactional PostgreSQL media storage on ephemeral web hosts."""

from alembic import op
import sqlalchemy as sa

revision = "b26125b6dd20"
down_revision = "4b91e26fa0c1"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "file_payloads",
        sa.Column(
            "id",
            sa.Uuid(as_uuid=False),
            sa.ForeignKey("files.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("payload", sa.LargeBinary(), nullable=False),
    )
    op.create_index("ix_file_payloads_created_at", "file_payloads", ["created_at"])


def downgrade():
    op.drop_table("file_payloads")
