"""Migrate the legacy MySQL catalog to the application work schema."""

import json
import logging
from urllib.parse import quote

import sqlalchemy as sa
from alembic import op

from app import models
from app.config import settings
from app.database import Base

revision = "0003_legacy_catalog_workspaces"
down_revision = "0002_work_reviews"
branch_labels = None
depends_on = None

logger = logging.getLogger(__name__)


_WORK_COLUMNS = {
    "work_code": sa.String(length=64),
    "title": sa.String(length=255),
    "city": sa.String(length=100),
    "town": sa.String(length=100),
    "work_type": sa.String(length=120),
    "completion_year": sa.Integer(),
    "area": sa.Float(),
    "floors": sa.Integer(),
    "bedrooms": sa.Integer(),
    "structure": sa.String(length=80),
    "latitude": sa.Float(),
    "longitude": sa.Float(),
    "map_url": sa.String(length=2048),
    "detail_url": sa.String(length=2048),
    "image_url": sa.String(length=2048),
    "is_published": sa.Boolean(),
    "public_data": sa.JSON(),
    "preferences": sa.JSON(),
    "internal_data": sa.JSON(),
    "confirmation_status": sa.String(length=40),
    "created_at": sa.DateTime(timezone=True),
    "updated_at": sa.DateTime(timezone=True),
}
_LEGACY_NULLABLE_COLUMNS = (
    "display_name",
    "verification_status",
    "progress_status",
    "work_details",
    "matching_details",
    "schedule_details",
)


def _column_names(bind) -> set[str]:
    return {column["name"] for column in sa.inspect(bind).get_columns("works")}


def _has_unique_index(bind, table_name: str, column_name: str) -> bool:
    inspector = sa.inspect(bind)
    if any(
        index["unique"] and index["column_names"] == [column_name]
        for index in inspector.get_indexes(table_name)
    ):
        return True
    return any(
        constraint["column_names"] == [column_name]
        for constraint in inspector.get_unique_constraints(table_name)
    )


def _ensure_index(bind, table_name: str, name: str, column: str, unique=False):
    if any(index["name"] == name for index in sa.inspect(bind).get_indexes(table_name)):
        return
    op.create_index(name, table_name, [column], unique=unique)


def _json_object(value, work_id: str, column_name: str) -> dict:
    if value is None:
        return {}
    if isinstance(value, str):
        value = json.loads(value)
    if not isinstance(value, dict):
        raise ValueError(
            f"Cannot migrate work_id={work_id}: {column_name} must be a JSON object"
        )
    return value


def _optional_integer(value, work_id: str, field_name: str) -> int | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, float) and not value.is_integer():
        logger.warning(
            "Ignoring non-integer legacy value for work_id=%s field=%s",
            work_id,
            field_name,
        )
        return None
    try:
        return int(value)
    except (TypeError, ValueError, OverflowError):
        logger.warning(
            "Ignoring non-integer legacy value for work_id=%s field=%s",
            work_id,
            field_name,
        )
        return None


def _optional_float(value, work_id: str, field_name: str) -> float | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError, OverflowError):
        logger.warning(
            "Ignoring non-numeric legacy value for work_id=%s field=%s",
            work_id,
            field_name,
        )
        return None


def _url_from_image(bucket: str | None, key: str | None) -> str | None:
    if not bucket or not key:
        return None
    return settings.s3_public_url_template.format(
        bucket=bucket,
        key=quote(key, safe="/"),
    )


def _legacy_work_values(row) -> dict:
    work_id = str(row["work_id"])
    details = _json_object(row["work_details"], work_id, "work_details")
    preferences = _json_object(row["matching_details"], work_id, "matching_details")
    internal_data = _json_object(row["schedule_details"], work_id, "schedule_details")

    def optional_text(value):
        return str(value).strip() if value is not None and str(value).strip() else None

    return {
        "work_code": work_id,
        "title": row["display_name"] or details.get("對外作品名稱") or work_id,
        "city": optional_text(details.get("縣市")),
        "town": optional_text(details.get("鄉鎮市區")),
        "work_type": optional_text(details.get("建築類型／用途")),
        "completion_year": _optional_integer(
            details.get("委託年份（西元）"), work_id, "completion_year"
        ),
        "area": _optional_float(details.get("基地面積（㎡）"), work_id, "area"),
        "floors": _optional_integer(details.get("地上樓層數"), work_id, "floors"),
        "bedrooms": _optional_integer(details.get("臥室數"), work_id, "bedrooms"),
        "structure": optional_text(details.get("構造類型")),
        "latitude": _optional_float(details.get("緯度"), work_id, "latitude"),
        "longitude": _optional_float(details.get("經度"), work_id, "longitude"),
        "map_url": optional_text(details.get("地圖網址")),
        "detail_url": optional_text(details.get("作品介紹網址")),
        "image_url": _url_from_image(row["cover_bucket"], row["cover_key"]),
        "is_published": bool(row["is_public"]),
        "public_data": json.dumps(details, ensure_ascii=False),
        "preferences": json.dumps(preferences, ensure_ascii=False),
        "internal_data": json.dumps(internal_data, ensure_ascii=False),
        "confirmation_status": optional_text(row["verification_status"]),
    }


def _drop_legacy_image_foreign_keys(bind):
    if not sa.inspect(bind).has_table("work_images"):
        return

    for foreign_key in sa.inspect(bind).get_foreign_keys("work_images"):
        if (
            foreign_key["referred_table"] == "works"
            and foreign_key["constrained_columns"] == ["work_id"]
            and foreign_key["referred_columns"] == ["work_id"]
        ):
            name = foreign_key["name"]
            if not name:
                raise RuntimeError("The work_images.work_id foreign key has no name")
            op.drop_constraint(name, "work_images", type_="foreignkey")


def _ensure_image_numeric_reference(bind):
    if not sa.inspect(bind).has_table("work_images"):
        return

    for foreign_key in sa.inspect(bind).get_foreign_keys("work_images"):
        if (
            foreign_key["referred_table"] == "works"
            and foreign_key["constrained_columns"] == ["work_numeric_id"]
            and foreign_key["referred_columns"] == ["id"]
            and foreign_key["options"].get("ondelete", "").upper() == "CASCADE"
        ):
            return

    op.create_foreign_key(
        "fk_work_images_work_numeric_id_works",
        "work_images",
        "works",
        ["work_numeric_id"],
        ["id"],
        ondelete="CASCADE",
    )


def _needs_legacy_upgrade(bind) -> bool:
    inspector = sa.inspect(bind)
    if not inspector.has_table("works"):
        return False
    columns = _column_names(bind)
    if not {"work_id", "display_name", "work_details"}.issubset(columns):
        return False
    if "id" not in columns or not set(_WORK_COLUMNS).issubset(columns):
        return True
    if inspector.get_pk_constraint("works").get("constrained_columns") != ["id"]:
        return True
    work_id = next(
        column for column in inspector.get_columns("works")
        if column["name"] == "work_id"
    )
    if not work_id["nullable"]:
        return True
    if not _has_unique_index(bind, "works", "work_id"):
        return True
    if not _has_unique_index(bind, "works", "work_code"):
        return True
    work_columns = {
        column["name"]: column for column in inspector.get_columns("works")
    }
    if any(
        not work_columns[name]["nullable"]
        for name in _LEGACY_NULLABLE_COLUMNS
        if name in work_columns
    ):
        return True
    if any(
        work_columns[name]["nullable"]
        for name in (
            "work_code",
            "title",
            "is_published",
            "public_data",
            "preferences",
            "internal_data",
            "created_at",
            "updated_at",
        )
    ):
        return True
    if not any(
        index["name"] == "ix_works_public"
        for index in inspector.get_indexes("works")
    ):
        return True
    if inspector.has_table("work_images"):
        foreign_keys = inspector.get_foreign_keys("work_images")
        if not any(
            foreign_key["referred_table"] == "works"
            and foreign_key["constrained_columns"] == ["work_numeric_id"]
            and foreign_key["referred_columns"] == ["id"]
            and foreign_key["options"].get("ondelete", "").upper() == "CASCADE"
            for foreign_key in foreign_keys
        ):
            return True
        image_columns = {
            column["name"] for column in inspector.get_columns("work_images")
        }
        if "work_numeric_id" not in image_columns:
            return True
    return False


def _backfill_legacy_work_columns(bind):
    rows = bind.execute(
        sa.text(
            """
            SELECT
                work.work_id,
                work.display_name,
                work.is_public,
                work.verification_status,
                work.work_details,
                work.matching_details,
                work.schedule_details,
                cover.s3_bucket AS cover_bucket,
                cover.s3_key AS cover_key
            FROM works AS work
            LEFT JOIN work_images AS cover
                ON cover.image_id = (
                    SELECT image.image_id
                    FROM work_images AS image
                    WHERE image.work_id = work.work_id
                      AND image.is_cover = 1
                      AND image.is_public = 1
                    ORDER BY image.sort_order, image.image_id
                    LIMIT 1
                )
            WHERE work.work_code IS NULL OR work.title IS NULL
            """
        )
    ).mappings().all()

    for row in rows:
        values = _legacy_work_values(row)
        assignments = ", ".join(f"{column} = :{column}" for column in values)
        bind.execute(
            sa.text(
                f"UPDATE works SET {assignments}, "
                "created_at = CURRENT_TIMESTAMP, updated_at = CURRENT_TIMESTAMP "
                "WHERE work_id = :legacy_work_id"
            ),
            {**values, "legacy_work_id": row["work_id"]},
        )


def _upgrade_legacy_catalog(bind):
    inspector = sa.inspect(bind)
    columns = _column_names(bind)
    primary_key = inspector.get_pk_constraint("works").get("constrained_columns") or []
    required_legacy_columns = {
        "work_id",
        "display_name",
        "is_public",
        "verification_status",
        "work_details",
        "matching_details",
        "schedule_details",
    }
    if not required_legacy_columns.issubset(columns):
        raise RuntimeError("Unsupported works schema: missing legacy catalog columns")
    if not inspector.has_table("work_images"):
        raise RuntimeError(
            "Cannot migrate the legacy catalog without its work_images table"
        )

    if not _has_unique_index(bind, "works", "work_id"):
        _ensure_index(
            bind, "works", "uq_works_legacy_work_id", "work_id", unique=True
        )

    _drop_legacy_image_foreign_keys(bind)

    if "id" not in columns:
        if primary_key != ["work_id"]:
            raise RuntimeError(
                "Unsupported legacy works primary key; expected work_id"
            )
        op.execute(
            "ALTER TABLE works DROP PRIMARY KEY, "
            "ADD COLUMN id INTEGER NOT NULL AUTO_INCREMENT, "
            "ADD PRIMARY KEY (id)"
        )
    elif primary_key != ["id"]:
        raise RuntimeError(
            "A partial works migration was found; inspect the works primary key "
            "before retrying"
        )

    columns = _column_names(bind)
    for name, column_type in _WORK_COLUMNS.items():
        if name not in columns:
            op.add_column(
                "works",
                sa.Column(name, column_type, nullable=True),
            )

    _backfill_legacy_work_columns(bind)

    _ensure_index(bind, "works", "uq_works_work_code", "work_code", unique=True)
    _ensure_index(bind, "works", "ix_works_public", "is_published")

    inspector = sa.inspect(bind)
    work_id_column = next(
        column
        for column in inspector.get_columns("works")
        if column["name"] == "work_id"
    )
    if not work_id_column["nullable"]:
        op.alter_column(
            "works",
            "work_id",
            existing_type=work_id_column["type"],
            nullable=True,
        )

    for name, column_type in (
        ("work_code", sa.String(length=64)),
        ("title", sa.String(length=255)),
        ("is_published", sa.Boolean()),
        ("public_data", sa.JSON()),
        ("preferences", sa.JSON()),
        ("internal_data", sa.JSON()),
        ("created_at", sa.DateTime(timezone=True)),
        ("updated_at", sa.DateTime(timezone=True)),
    ):
        op.alter_column(
            "works",
            name,
            existing_type=column_type,
            nullable=False,
        )

    work_columns = {
        column["name"]: column for column in sa.inspect(bind).get_columns("works")
    }
    for name in _LEGACY_NULLABLE_COLUMNS:
        if name not in work_columns:
            continue
        column = work_columns[name]
        if not column["nullable"]:
            op.alter_column(
                "works",
                name,
                existing_type=column["type"],
                nullable=True,
            )

    image_columns = {
        column["name"] for column in sa.inspect(bind).get_columns("work_images")
    }
    if "work_numeric_id" not in image_columns:
        op.add_column(
            "work_images",
            sa.Column("work_numeric_id", sa.Integer(), nullable=True),
        )
    op.execute(
        """
        UPDATE work_images AS image
        JOIN works AS work ON work.work_id = image.work_id
        SET image.work_numeric_id = work.id
        WHERE image.work_numeric_id IS NULL
        """
    )
    orphan_count = bind.execute(
        sa.text(
            """
            SELECT COUNT(*)
            FROM work_images AS image
            LEFT JOIN works AS work ON work.id = image.work_numeric_id
            WHERE work.id IS NULL
            """
        )
    ).scalar_one()
    if orphan_count:
        raise RuntimeError(
            f"Cannot migrate work_images: found {orphan_count} unlinked image rows"
        )
    _ensure_index(
        bind,
        "work_images",
        "ix_work_images_work_numeric_id",
        "work_numeric_id",
    )
    _ensure_image_numeric_reference(bind)


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table("works"):
        raise RuntimeError("Cannot upgrade workspace schema: works table is missing")

    columns = _column_names(bind)
    if _needs_legacy_upgrade(bind):
        _upgrade_legacy_catalog(bind)
    elif not {"id", "work_code", "title"}.issubset(columns):
        raise RuntimeError("Unsupported works schema; no migration was applied")

    Base.metadata.create_all(
        bind=bind,
        tables=[models.WorkProgress.__table__, models.WorkReview.__table__],
    )


def downgrade():
    raise RuntimeError(
        "This migration is intentionally irreversible because the application "
        "may have created new work records in the upgraded schema"
    )
