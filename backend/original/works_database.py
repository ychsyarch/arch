import json
import os
import time
from tempfile import TemporaryDirectory
from pathlib import Path


def area_band(area):
    if area is None:
        return 0
    if area < 1200:
        return 1
    if area < 2000:
        return 2
    return 3


class WorksDatabase:
    def __init__(self):
        path = Path(__file__).parent / "Works_350_showcase.json"
        with open(path, encoding="utf-8-sig") as file:
            self.works = json.load(file)["作品"]
        internal_path = path.with_name("works_internal.json")
        with open(internal_path, encoding="utf-8-sig") as file:
            internal_data = json.load(file)
        internal = internal_data["案件"]
        self.progress_choices = internal_data["進度選項"]
        self.works_path = path
        self.internal_path = internal_path
        modified = max(os.path.getmtime(path), os.path.getmtime(internal_path))
        self.last_updated = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(modified))
        for work in self.works:
            work["內部資料"] = internal[work["作品編號"]]

    def save_progress(self, work, progress, publish, staff):
        if staff.get("員工權限等級") != "管理員":
            raise ValueError("只有管理員可以更新案件進度。")
        path = self.internal_path
        original = path.read_text(encoding="utf-8-sig")
        data = json.loads(original)
        if progress not in data["進度選項"]:
            raise ValueError("找不到此工程進度選項。")
        current = data["案件"][work["作品編號"]]
        if current != work["內部資料"]:
            raise ValueError("案件資料已變動，請重新啟動程式後再試。")
        current["進度"] = progress
        if publish and progress == "已結束" and work.get("資料確認狀態") == "已確認":
            current["既有公開"] = True
        # 先寫好暫存檔，再取代原檔，保留寫入失敗前的資料。
        with TemporaryDirectory(dir=path.parent) as directory:
            temporary = Path(directory) / path.name
            temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            if path.read_text(encoding="utf-8-sig") != original:
                raise ValueError("內部資料已變動，請重新啟動程式後再試。")
            modified = max(os.path.getmtime(self.works_path), os.path.getmtime(temporary))
            temporary.replace(path)
        work["內部資料"] = current
        self.last_updated = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(modified))

    def visible_works(self, staff=None):
        if staff:
            return self.works
        results = []
        for work in self.works:
            internal = work["內部資料"]
            if internal.get("既有公開") is True:
                results.append(work)
        return results

    def candidates(self, needs, staff=None):
        results = []
        for work in self.visible_works(staff):
            info = work["作品基本資料"]
            if needs.get("town") and needs["town"] != info["鄉鎮市區"]:
                continue
            if needs.get("kind") and needs["kind"] != info["建築類型／用途"]:
                continue
            results.append(work)
        return results

    def design_candidates(self, needs, staff):
        if not staff:
            return []
        results = []
        for work in self.candidates(needs, staff):
            info = work["作品基本資料"]
            if needs.get("area") and needs["area"] != area_band(info.get("基地面積（㎡）")):
                continue
            if needs.get("floors") and needs["floors"] != info.get("地上樓層數"):
                continue
            results.append(work)
        return results

    def progress_groups(self, staff):
        if not staff:
            return {}
        groups = {}
        for work in self.visible_works(staff):
            progress = work["內部資料"].get("進度") or "未登錄"
            stage = progress
            if "使照_" in progress and ("勘驗" in progress or progress in ("使照_放樣", "使照_基礎")):
                stage = "使照｜勘驗"
            if stage not in groups:
                groups[stage] = []
            groups[stage].append(work)
        return groups

    def search(self, keyword, staff=None):
        keyword = keyword.strip().casefold()
        results = []
        if not keyword:
            return results
        for work in self.visible_works(staff):
            code = work["作品編號"].casefold()
            name = work["作品基本資料"]["對外作品名稱"].casefold()
            if keyword in code or keyword in name:
                results.append(work)
        return results

    def recommend(self, needs, staff=None):
        results = []
        for work in self.candidates(needs, staff):
            info = work["作品基本資料"]
            tags = work["住宅需求補填"]
            score = 0
            reasons = []
            area = info["基地面積（㎡）"]
            if needs["area"] and needs["area"] == area_band(area):
                score += 2
                reasons.append("基地面積在所選區間 +2")

            floors = info["地上樓層數"]
            if needs["floors"] and floors is not None:
                if floors == needs["floors"]:
                    score += 2
                    reasons.append("地上樓層相同 +2")
                elif abs(floors - needs["floors"]) == 1:
                    score += 1
                    reasons.append("地上樓層相差一層 +1")

            if needs["style"] and tags.get("外觀風格") == needs["style"]:
                score += 1
                reasons.append(needs["style"] + " +1")
            if needs["member"] and tags.get("使用成員：" + needs["member"]) == "有":
                score += 3
                reasons.append(needs["member"] + " +3")
            for quality in needs["qualities"]:
                if tags.get("空間品質：" + quality) == "有":
                    score += 2
                    reasons.append(quality + " +2")

            # 先依作品編號固定同分順序，再由高分排到低分。
            results.append((-score, work["作品編號"], work, reasons))
        return sorted(results)[:3]