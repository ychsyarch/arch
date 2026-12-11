"""FastAPI implementation of backend/original/works_database.py recommend()."""

from ..models import Work
from ..schemas import MatchRequest, Recommendation, WorkOut


def area_band(area: float | None) -> int:
    if area is None:
        return 0
    if area < 1200:
        return 1
    if area < 2000:
        return 2
    return 3


def recommend(works: list[Work], needs: MatchRequest) -> list[Recommendation]:
    """Use the original candidates() filters and recommend() scoring.

    Required spaces are not a hard filter in the original Python implementation;
    city, town and building type exclude candidates before scoring. Existing
    score weights are preserved; selected space usage now contributes +2 each.
    """
    results = []
    for work in works:
        if needs.city and work.city != needs.city:
            continue
        if needs.town and work.town != needs.town:
            continue
        if needs.kind and work.work_type != needs.kind:
            continue
        if needs.floors_min is not None and (
            work.floors is None or work.floors < needs.floors_min
        ):
            continue
        if needs.floors_max is not None and (
            work.floors is None or work.floors > needs.floors_max
        ):
            continue
        if (
            needs.floors_min is not None
            and needs.floors_max is not None
            and needs.floors_min > needs.floors_max
        ):
            continue

        tags = work.preferences or {}
        score = 0
        reasons = []
        matched_conditions = []

        # Original code uses truthiness for optional numeric matching values.
        if needs.area_band and needs.area_band == area_band(work.area):
            score += 2
            reasons.append("基地面積在所選區間 +2")
            matched_conditions.append("基地面積")

        if needs.floors and work.floors is not None:
            delta = abs(work.floors - needs.floors)
            if delta == 0:
                score += 2
                reasons.append("地上樓層相同 +2")
                matched_conditions.append("地上樓層")
            elif delta == 1:
                score += 1
                reasons.append("地上樓層相差一層 +1")
                matched_conditions.append("地上樓層")

        if needs.style and tags.get("外觀風格") == needs.style:
            score += 1
            reasons.append(f"{needs.style} +1")
            matched_conditions.append("外觀風格")
        if needs.member and tags.get("使用成員：" + needs.member) == "有":
            score += 3
            reasons.append(f"{needs.member} +3")
            matched_conditions.append("使用成員")
        # Lists are user supplied; count each selected condition once so a
        # repeated value cannot artificially inflate a recommendation score.
        for space in dict.fromkeys(needs.spaces):
            if tags.get("空間使用：" + space) == "有":
                score += 2
                reasons.append(f"{space} +2")
                matched_conditions.append(space)
        for quality in dict.fromkeys(needs.qualities):
            if tags.get("空間品質：" + quality) == "有":
                score += 2
                reasons.append(f"{quality} +2")
                matched_conditions.append(quality)

        # Original code sorts by score descending, then code ascending.
        results.append((score, work.work_code, work, reasons, matched_conditions))

    ranked = sorted(results, key=lambda row: (-row[0], row[1]))[:3]
    return [
        Recommendation(
            work=WorkOut.model_validate(work),
            score=score,
            reasons=reasons,
            matched_conditions=matched,
        )
        for score, _code, work, reasons, matched in ranked
    ]
