"""Add employee work submission review records."""

from alembic import op
import sqlalchemy as sa
from migrations.schema import uses_catalog_schema

revision = "0002_work_reviews"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade():
    if uses_catalog_schema(op.get_bind()):
        return

    # The initial migration historically creates current model metadata. On a
    # fresh install this table may already exist; on an upgraded database it
    # does not. Make this additive migration safe for both paths.
    if not sa.inspect(op.get_bind()).has_table("work_reviews"):
        op.create_table(
            "work_reviews",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column(
                "work_id",
                sa.Integer(),
                sa.ForeignKey("works.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "submitted_by_id",
                sa.Integer(),
                sa.ForeignKey("users.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("submitted_by_name", sa.String(length=80), nullable=False),
            sa.Column(
                "reviewed_by_id",
                sa.Integer(),
                sa.ForeignKey("users.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column(
                "status", sa.String(length=16), nullable=False, server_default="pending"
            ),
            sa.Column("return_reason", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("work_id", name="uq_work_reviews_work_id"),
        )
    if not sa.inspect(op.get_bind()).has_index(
        "work_reviews", "ix_work_reviews_status"
    ):
        op.create_index("ix_work_reviews_status", "work_reviews", ["status"])


def downgrade():
    if uses_catalog_schema(op.get_bind()):
        return

    if sa.inspect(op.get_bind()).has_table("work_reviews"):
        if sa.inspect(op.get_bind()).has_index(
            "work_reviews", "ix_work_reviews_status"
        ):
            op.drop_index("ix_work_reviews_status", table_name="work_reviews")
        op.drop_table("work_reviews")
