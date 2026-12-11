"""Create initial application tables."""

from alembic import op
from app import models
from app.database import Base
from migrations.schema import uses_catalog_schema

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    if uses_catalog_schema(bind):
        Base.metadata.create_all(
            bind=bind,
            tables=[models.User.__table__, models.RevokedToken.__table__],
        )
        return
    Base.metadata.create_all(bind=bind)


def downgrade():
    if uses_catalog_schema(op.get_bind()):
        return
    Base.metadata.drop_all(bind=op.get_bind())
