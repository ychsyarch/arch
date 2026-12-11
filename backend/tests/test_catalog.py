import json

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.catalog import list_catalog_works


def test_catalog_returns_public_cover_urls_and_hides_non_public_works(
    monkeypatch, caplog
):
    engine = create_engine("sqlite://")
    monkeypatch.setattr(
        "app.catalog.settings.s3_public_url_template",
        "https://{bucket}.s3.amazonaws.com/{key}",
    )
    with engine.begin() as connection:
        connection.execute(
            text(
                """
                CREATE TABLE works (
                    work_id VARCHAR(32) PRIMARY KEY,
                    display_name VARCHAR(255),
                    is_public BOOLEAN,
                    verification_status VARCHAR(32),
                    work_details JSON,
                    matching_details JSON,
                    schedule_details JSON
                )
                """
            )
        )
        connection.execute(
            text(
                """
                CREATE TABLE work_images (
                    image_id INTEGER PRIMARY KEY,
                    work_id VARCHAR(32),
                    s3_bucket VARCHAR(63),
                    s3_key VARCHAR(1024),
                    is_cover BOOLEAN,
                    is_public BOOLEAN,
                    sort_order INTEGER
                )
                """
            )
        )
        connection.execute(
            text(
                """
                INSERT INTO works VALUES
                (:public_id, :public_name, 1, :status, :details, :preferences, :schedule),
                (:hidden_id, :hidden_name, 0, :status, :details, :preferences, :schedule)
                """
            ),
            {
                "public_id": "P001",
                "public_name": "Published work",
                "hidden_id": "P002",
                "hidden_name": "Hidden work",
                "status": "confirmed",
                "details": json.dumps(
                    {"縣市": "宜蘭縣", "地上樓層數": 2, "臥室數": "invalid"}
                ),
                "preferences": json.dumps({"外觀風格": "現代"}),
                "schedule": json.dumps({}),
            },
        )
        connection.execute(
            text("INSERT INTO work_images VALUES (1, 'P001', 'public-bucket', 'covers/a b.jpg', 1, 1, 0)")
        )

    with Session(engine) as session:
        works = list_catalog_works(session)

    assert len(works) == 1
    assert works[0]["id"] == "P001"
    assert works[0]["work_code"] == "P001"
    assert works[0]["title"] == "Published work"
    assert works[0]["city"] == "宜蘭縣"
    assert works[0]["image_url"] == "https://public-bucket.s3.amazonaws.com/covers/a%20b.jpg"
    assert works[0]["cover_url"] == works[0]["image_url"]
    assert works[0]["bedrooms"] is None
    assert "work_id=P001 field=bedrooms" in caplog.text
