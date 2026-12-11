"""Import only the P001-P005 demo fixture; writes require explicit --commit."""

from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path
from typing import Any

from sqlalchemy import select

from app.database import SessionLocal
from app.models import Work, WorkProgress

DEMO_CODES = ("P001", "P002", "P003", "P004", "P005")
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA_DIR = REPO_ROOT / "data"


def read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except OSError as exc:
        raise ValueError(f"無法讀取 JSON 檔案：{path} ({exc})") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"JSON 格式錯誤：{path}，第 {exc.lineno} 行：{exc.msg}"
        ) from exc


def load_demo_records(data_dir: Path) -> list[dict[str, Any]]:
    source = read_json(data_dir / "demo_p001_p005.json")
    images = read_json(data_dir / "demo_p001_p005_images.json")
    internal = read_json(data_dir / "demo_p001_p010_internal.json")

    if not isinstance(source, dict) or not isinstance(source.get("作品"), list):
        raise ValueError("demo_p001_p005.json 預期使用含有「作品」陣列的 JSON 物件。")
    if not isinstance(images, dict):
        raise ValueError("demo_p001_p005_images.json 預期以作品編號作為 key。")
    if not isinstance(internal, dict):
        raise ValueError("demo_p001_p010_internal.json 預期以作品編號作為 key。")

    source_records: dict[str, dict[str, Any]] = {}
    for index, record in enumerate(source["作品"]):
        if not isinstance(record, dict):
            raise ValueError(f"作品陣列第 {index + 1} 筆不是 JSON 物件。")
        code = record.get("作品編號")
        if not isinstance(code, str) or not code.strip():
            raise ValueError(f"作品陣列第 {index + 1} 筆缺少有效的「作品編號」。")
        if code in source_records:
            raise ValueError(f"來源 JSON 有重複作品編號：{code}。")
        source_records[code] = record

    missing_codes = [code for code in DEMO_CODES if code not in source_records]
    if missing_codes:
        raise ValueError("Demo 來源缺少必要作品：" + ", ".join(missing_codes))

    normalized: list[dict[str, Any]] = []
    for code in DEMO_CODES:
        record = source_records[code]
        info = record.get("作品基本資料")
        preferences = record.get("住宅需求補填")
        confirmed = record.get("資料確認狀態")
        internal_record = internal.get(code)
        image_record = images.get(code)

        if not isinstance(info, dict):
            raise ValueError(f"{code} 缺少物件欄位「作品基本資料」。")
        if not isinstance(preferences, dict):
            raise ValueError(f"{code} 缺少物件欄位「住宅需求補填」。")
        if not isinstance(internal_record, dict):
            raise ValueError(f"內部資料缺少 {code} 或其值不是 JSON 物件。")
        if not isinstance(image_record, dict):
            raise ValueError(f"圖片資料缺少 {code} 或其值不是 JSON 物件。")

        required_info = (
            "對外作品名稱",
            "縣市",
            "鄉鎮市區",
            "建築類型／用途",
            "委託年份（西元）",
            "基地面積（㎡）",
            "地上樓層數",
            "臥室數",
            "構造類型",
            "緯度",
            "經度",
            "地圖網址",
            "作品介紹網址",
        )
        missing_info = [key for key in required_info if key not in info]
        if missing_info:
            raise ValueError(
                f"{code} 的作品基本資料缺少欄位：" + "、".join(missing_info)
            )

        image_url = image_record.get("image_url")
        if not isinstance(image_url, str) or not image_url.startswith(
            ("https://", "http://")
        ):
            raise ValueError(f"{code} 的圖片 JSON 缺少有效 image_url。")
        progress_name = internal_record.get("進度")
        is_published = internal_record.get("既有公開")
        if not isinstance(progress_name, str) or not progress_name.strip():
            raise ValueError(f"{code} 的內部資料缺少有效的「進度」。")
        if not isinstance(is_published, bool):
            raise ValueError(f"{code} 的「既有公開」必須是 true 或 false。")
        if not isinstance(confirmed, str):
            raise ValueError(f"{code} 缺少字串欄位「資料確認狀態」。")

        normalized.append(
            {
                "work_code": code,
                "title": info["對外作品名稱"],
                "city": info["縣市"],
                "town": info["鄉鎮市區"],
                "work_type": info["建築類型／用途"],
                "completion_year": info["委託年份（西元）"],
                "area": info["基地面積（㎡）"],
                "floors": info["地上樓層數"],
                "bedrooms": info["臥室數"],
                "structure": info["構造類型"],
                "latitude": info["緯度"],
                "longitude": info["經度"],
                "map_url": info.get("地圖網址"),
                "detail_url": info.get("作品介紹網址"),
                "image_url": image_url,
                "is_published": is_published,
                # Preserve the source dictionaries and Chinese keys without rewriting.
                "public_data": copy.deepcopy(info),
                "preferences": copy.deepcopy(preferences),
                "internal_data": copy.deepcopy(internal_record),
                "confirmation_status": confirmed,
                "progress_name": progress_name,
            }
        )

    return normalized


def preview(records: list[dict[str, Any]]) -> None:
    print(f"Dry-run 預覽：共 {len(records)} 筆；只包含 P001～P005，不會寫入資料庫。")
    for row in records:
        print(
            f"  {row['work_code']}｜{row['title']}｜"
            f"公開={row['is_published']}｜進度={row['progress_name']}｜"
            f"image_url={row['image_url']}"
        )
    print("預覽完成。確認資料庫連線後，使用 --commit 才會寫入。")


def import_records(records: list[dict[str, Any]]) -> None:
    session = SessionLocal()
    try:
        with session.begin():
            codes = [row["work_code"] for row in records]
            existing = set(
                session.scalars(
                    select(Work.work_code).where(Work.work_code.in_(codes))
                ).all()
            )
            if existing:
                raise ValueError(
                    "資料庫已有相同 work_code，為避免覆蓋而停止："
                    + ", ".join(sorted(existing))
                )

            for row in records:
                work_values = {
                    key: value for key, value in row.items() if key != "progress_name"
                }
                work = Work(**work_values)
                session.add(work)
                session.add(
                    WorkProgress(
                        work=work,
                        name=row["progress_name"],
                        is_public=row["is_published"],
                        content=None,
                        progress_date=None,
                    )
                )
        print(f"匯入完成：{len(records)} 筆作品，{len(records)} 筆進度紀錄。")
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="匯入獨立 Demo P001～P005。預設只預覽，需 --commit 才寫入。"
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--dry-run", dest="commit", action="store_false", help="只驗證並預覽（預設）"
    )
    mode.add_argument(
        "--commit",
        dest="commit",
        action="store_true",
        help="將五筆作品及進度紀錄寫入 .env 設定的 MySQL",
    )
    parser.set_defaults(commit=False)
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=DEFAULT_DATA_DIR,
        help=f"三份 Demo JSON 所在資料夾（預設：{DEFAULT_DATA_DIR}）",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        records = load_demo_records(args.data_dir.resolve())
        if args.commit:
            import_records(records)
        else:
            preview(records)
        return 0
    except Exception as exc:
        print(f"匯入中止：{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
