"""Add private support replies, notification links and a browser push queue."""

import sqlalchemy as sa
from alembic import op

revision = "fd51dc521742"
down_revision = "b26125b6dd20"
branch_labels = None
depends_on = None


def upgrade():
    uuid = sa.Uuid(as_uuid=False)
    op.add_column("notifications", sa.Column("target", sa.String(), nullable=True))
    op.add_column("contact_requests", sa.Column("reply", sa.String(), nullable=True))
    op.add_column(
        "contact_requests", sa.Column("user_id", uuid, sa.ForeignKey("users.id"), nullable=True)
    )
    op.create_index("ix_contact_requests_user_id", "contact_requests", ["user_id"])
    op.create_index("ix_notifications_user_time", "notifications", ["user_id", "created_at", "id"])
    for name, columns, indices in [
        (
            "push_devices",
            [
                sa.Column("session_id", uuid, sa.ForeignKey("sessions.id"), nullable=False),
                sa.Column("user_id", uuid, sa.ForeignKey("users.id"), nullable=False),
                sa.Column("endpoint", sa.String(), nullable=False),
                sa.Column("public_key", sa.String(), nullable=False),
                sa.Column("auth_secret", sa.String(), nullable=False),
                sa.UniqueConstraint("user_id", "endpoint"),
            ],
            ["session_id", "user_id"],
        ),
        (
            "push_deliveries",
            [
                sa.Column("notice_id", uuid, sa.ForeignKey("notifications.id"), nullable=False),
                sa.Column(
                    "device_id",
                    uuid,
                    sa.ForeignKey("push_devices.id", ondelete="CASCADE"),
                    nullable=False,
                ),
                sa.Column("attempts", sa.Integer(), nullable=False),
                sa.Column("due", sa.DateTime(timezone=True), nullable=False),
                sa.UniqueConstraint("notice_id", "device_id"),
            ],
            ["device_id", "notice_id", "due"],
        ),
    ]:
        op.create_table(
            name,
            sa.Column("id", uuid, primary_key=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            *columns,
        )
        for key in [*indices, "created_at"]:
            op.create_index(f"ix_{name}_{key}", name, [key], unique=key == "session_id")


def downgrade():
    op.drop_table("push_deliveries")
    op.drop_table("push_devices")
    op.drop_index("ix_notifications_user_time", table_name="notifications")
    op.drop_index("ix_contact_requests_user_id", table_name="contact_requests")
    op.drop_column("contact_requests", "user_id")
    op.drop_column("contact_requests", "reply")
    op.drop_column("notifications", "target")
