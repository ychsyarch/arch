import json
import logging
from urllib.parse import quote

from sqlalchemy import inspect, text
from sqlalchemy.orm import Session

from .config import settings


logger = logging.getLogger(__name__)


_PUBLIC_WORKS_QUERY = """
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
"""


def uses_catalog_schema(db: Session) -> bool:
    bind = db.get_bind()
    if bind.dialect.name != "mysql":
        return False

    columns = {column["name"] for column in inspect(bind).get_columns("works")}
    return {"work_id", "display_name", "work_details"}.issubset(columns) and (
        "id" not in columns
    )


def _json_object(value, column_name: str) -> dict:
    if value is None:
        return {}
    if isinstance(value, str):
        value = json.loads(value)
    if not isinstance(value, dict):
        raise ValueError(f"Expected {column_name} to contain a JSON object")
    return value


def _cover_url(bucket: str | None, key: str | None) -> str | None:
    if not bucket or not key:
        return None

    url = settings.s3_public_url_template.format(
        bucket=bucket,
        key=quote(key, safe="/"),
    )
    if not url.startswith("https://"):
        raise ValueError("S3_PUBLIC_URL_TEMPLATE must use HTTPS")
    return url


def _optional_integer(value, work_id: str, field_name: str) -> int | None:
    if value is None:
        return None
    if isinstance(value, str):
        value = value.strip()
        if not value:
            return None
        try:
            return int(value)
        except ValueError:
            pass
    elif isinstance(value, int) and not isinstance(value, bool):
        return value
    elif isinstance(value, float) and value.is_integer():
        return int(value)

    logger.warning(
        "Ignoring non-integer catalog value for work_id=%s field=%s",
        work_id,
        field_name,
    )
    return None


def _work_from_row(row) -> dict:
    work_id = row["work_id"]
    details = _json_object(row["work_details"], "work_details")
    preferences = _json_object(row["matching_details"], "matching_details")
    internal_data = _json_object(row["schedule_details"], "schedule_details")
    cover_url = _cover_url(row["cover_bucket"], row["cover_key"])

    return {
        "id": work_id,
        "work_code": work_id,
        "title": row["display_name"] or details.get("對外作品名稱") or work_id,
        "city": details.get("縣市"),
        "town": details.get("鄉鎮市區"),
        "work_type": details.get("建築類型／用途"),
        "completion_year": _optional_integer(
            details.get("委託年份（西元）"), work_id, "completion_year"
        ),
        "area": details.get("基地面積（㎡）"),
        "floors": _optional_integer(
            details.get("地上樓層數"), work_id, "floors"
        ),
        "bedrooms": _optional_integer(details.get("臥室數"), work_id, "bedrooms"),
        "structure": details.get("構造類型"),
        "map_url": details.get("地圖網址"),
        "detail_url": details.get("作品介紹網址"),
        "image_url": cover_url,
        "cover_url": cover_url,
        "is_published": bool(row["is_public"]),
        "public_data": details,
        "preferences": preferences,
        "internal_data": internal_data,
        "confirmation_status": row["verification_status"],
    }


def list_catalog_works(db: Session, include_private: bool = False) -> list[dict]:
    statement = _PUBLIC_WORKS_QUERY
    if not include_private:
        statement += " WHERE work.is_public = 1"
    statement += " ORDER BY work.work_id"

    rows = db.execute(text(statement)).mappings()
    return [_work_from_row(row) for row in rows]


def get_catalog_work_by_code(
    db: Session, work_code: str, include_private: bool = False
) -> dict | None:
    return next(
        (
            work
            for work in list_catalog_works(db, include_private=include_private)
            if work["work_code"] == work_code
        ),
        None,
    )
