import importlib


migration = importlib.import_module(
    "migrations.versions.0003_legacy_catalog_workspaces"
)


def test_legacy_work_data_maps_to_workspace_fields(monkeypatch):
    monkeypatch.setattr(
        migration.settings,
        "s3_public_url_template",
        "https://{bucket}.s3.amazonaws.com/{key}",
    )
    row = {
        "work_id": "P001",
        "display_name": "Legacy work",
        "is_public": 1,
        "verification_status": "confirmed",
        "work_details": {
            "縣市": "宜蘭縣",
            "鄉鎮市區": "宜蘭市",
            "建築類型／用途": "住宅",
            "委託年份（西元）": 2024,
            "基地面積（㎡）": 250.5,
            "地上樓層數": 2,
            "臥室數": "3",
            "構造類型": "RC",
            "地圖網址": "https://maps.example/work",
            "作品介紹網址": "https://example/work",
        },
        "matching_details": {"外觀風格": "現代"},
        "schedule_details": {"進度": "設計中"},
        "cover_bucket": "portfolio",
        "cover_key": "covers/a b.jpg",
    }

    work = migration._legacy_work_values(row)

    assert work["work_code"] == "P001"
    assert work["title"] == "Legacy work"
    assert work["city"] == "宜蘭縣"
    assert work["town"] == "宜蘭市"
    assert work["completion_year"] == 2024
    assert work["area"] == 250.5
    assert work["floors"] == 2
    assert work["bedrooms"] == 3
    assert work["image_url"] == "https://portfolio.s3.amazonaws.com/covers/a%20b.jpg"
    assert work["is_published"] is True
    assert work["public_data"] == (
        '{"縣市": "宜蘭縣", "鄉鎮市區": "宜蘭市", "建築類型／用途": "住宅", '
        '"委託年份（西元）": 2024, "基地面積（㎡）": 250.5, "地上樓層數": 2, '
        '"臥室數": "3", "構造類型": "RC", "地圖網址": '
        '"https://maps.example/work", "作品介紹網址": "https://example/work"}'
    )
