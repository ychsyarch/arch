"""Import validated customer JSON once its schema is confirmed. Refuses duplicates by default."""

import argparse, json
from pathlib import Path
from app.database import SessionLocal
from app.models import Work

p = argparse.ArgumentParser()
p.add_argument("json_file", type=Path)
p.add_argument(
    "--allow-existing",
    action="store_true",
    help="update existing work_code records explicitly",
)
args = p.parse_args()
data = json.loads(args.json_file.read_text(encoding="utf-8-sig"))
if not isinstance(data, list):
    raise SystemExit(
        "Expected a JSON array; adapt mapping after customer schema is received"
    )
required = {"work_code", "title"}
seen = set()
normalized = []
for i, row in enumerate(data):
    if not isinstance(row, dict) or not required.issubset(row):
        raise SystemExit(f"Record {i} must contain work_code and title")
    code = row["work_code"]
    if not isinstance(code, str) or not code.strip() or code in seen:
        raise SystemExit(f"Invalid or duplicate work_code in input: {code!r}")
    seen.add(code)
    normalized.append(row)
db = SessionLocal()
try:
    existing = {
        w.work_code: w for w in db.query(Work).filter(Work.work_code.in_(seen)).all()
    }
    if existing and not args.allow_existing:
        raise SystemExit(
            "Existing work codes found; use --allow-existing only when intentional"
        )
    for row in normalized:
        obj = existing.get(row["work_code"])
        if obj is None:
            db.add(Work(**row))
        else:
            for key, value in row.items():
                setattr(obj, key, value)
    db.commit()
    print(f"Imported {len(normalized)} records")
except Exception:
    db.rollback()
    raise
finally:
    db.close()
