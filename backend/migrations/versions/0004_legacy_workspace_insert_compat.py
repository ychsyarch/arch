"""Allow ORM-created rows in the migrated legacy works table."""

import sqlalchemy as sa
from alembic import op

revision = "0004_legacy_workspace_insert_compat"
down_revision = "0003_legacy_catalog_workspaces"
branch_labels = None
depends_on = None

_LEGACY_OPTIONAL_COLUMNS = (
    "display_name",
    "verification_status",
    "progress_status",
    "work_details",
    "matching_details",
    "schedule_details",
)


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table("works"):
        return

    columns = {
        column["name"]: column for column in inspector.get_columns("works")
    }
    if not {"id", "work_code", "title"}.issubset(columns):
        return

    for name in _LEGACY_OPTIONAL_COLUMNS:
        column = columns.get(name)
        if column is not None and not column["nullable"]:
            op.alter_column(
                "works",
                name,
                existing_type=column["type"],
                nullable=True,
            )


def downgrade():
    raise RuntimeError(
        "Legacy work rows may have null values in these columns; "
        "downgrade requires a deliberate data backfill"
    )
