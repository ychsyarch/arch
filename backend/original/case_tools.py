import webbrowser


def case_title(work, staff=False):
    name = work["作品基本資料"]["對外作品名稱"]
    title = f"{name}（{work['作品編號']}）"
    if staff:
        status = work.get("資料確認狀態")
        if status in ("已確認", "待確認"):
            title += f"【{status}】"
    return title


def area_text(area):
    if area is None:
        return "未提供"
    formatted = f"{area:,.2f}"
    if formatted[-2:] == "00":
        formatted = formatted[:-3]
    elif formatted[-1] == "0":
        formatted = formatted[:-1]
    return f"{formatted} 平方公尺（約 {area * 0.3025:,.0f} 坪）"


def space_use_tags(work):
    features = []
    tags = work["住宅需求補填"]
    for name in ("停車空間", "神明廳", "1樓店面", "庭院", "露臺"):
        if tags.get("空間使用：" + name) == "有":
            features.append(name)
    return features


def show_comparison(works):
    print("\n【設計參考比較】")
    for index, work in enumerate(works, 1):
        info = work["作品基本資料"]
        site = area_text(info.get("基地面積（㎡）"))
        floor_area = area_text(info.get("總樓地板面積（㎡）"))
        bedrooms = info.get("臥室數")
        if bedrooms is None:
            bedrooms = "未提供"
        features = "、".join(space_use_tags(work)) or "未標記"
        print(f"{index}. {case_title(work)}")
        print(f"   基地面積：{site}｜總樓地板面積：{floor_area}")
        print(f"   臥室數：{bedrooms}｜空間使用標記：{features}")


def estimate_days(work, confirmed=None):
    info = work["作品基本資料"]
    kind = info["建築類型／用途"]
    if kind not in ("農舍", "獨棟住宅"):
        return None
    area = info.get("總樓地板面積（㎡）")
    floors = info.get("地上樓層數")
    basement = info.get("地下樓層數")
    structure = info.get("構造類型")
    structure_days = {"RC": 0, "鋼構": 0, "SRC": 0, "木構": 30, "混合": 60}
    if area is None or floors is None or basement is None or structure not in structure_days:
        return None

    area_ping = area * 0.3025
    if area_ping <= 100:
        area_days = 0
    elif area_ping <= 200:
        area_days = 30
    else:
        area_days = 75

    if floors <= 3:
        floor_days = 0
    elif floors <= 5:
        floor_days = 15
    else:
        floor_days = 45

    if basement == 0:
        basement_days = 0
    elif basement <= 2:
        basement_days = 45
    else:
        basement_days = 60

    # 未確認的標籤不列入時程計算，並在結果下方另外說明。
    if confirmed is None:
        if work.get("資料確認狀態") == "待確認":
            confirmed = {}
        else:
            confirmed = work.get("時程機能", {})
    weights = {"無障礙": 7, "智慧家居": 7, "節能設備": 7, "其他": 14}
    feature_days = 0
    unknown = []
    for name in weights:
        state = confirmed.get(name)
        if state == "有":
            feature_days += weights[name]
        elif state != "無":
            unknown.append(name)
    feature_days = min(feature_days, 30)

    size_days = max(area_days, floor_days)
    base = sum([60, 120, 45])
    total = base + size_days + basement_days + structure_days[structure] + feature_days
    low = total
    high = total
    if kind == "農舍":
        low += 60
        high += 90
    return low, high, base, size_days, basement_days, structure_days[structure], feature_days, unknown


def show_estimate(work, confirmed=None, staff=False):
    if confirmed is None:
        print("\n【此案例條件下的建照時程估算】")
    else:
        print("\n【依案例規模與您確認的機能重新估算】")
    if work.get("資料確認狀態") == "待確認":
        if staff:
            print("案例資料待確認，下列時程僅供初步參考。")
        else:
            print("估算僅包含已掌握的條件，供參考。")
    estimate = estimate_days(work, confirmed)
    if estimate is None:
        print("此案例的類型或資料需個案評估。目前可估算一般獨棟住宅與農舍。")
        return
    low, high, base, size, basement, structure, features, unknown = estimate
    print(f"基本 {base} 天｜規模 {size:+}｜地下樓層 {basement:+}｜構造 {structure:+}｜已確認特殊機能 {features:+}")
    if work["作品基本資料"]["建築類型／用途"] == "農舍":
        print("農舍程序加 60～90 工作天。")
    if low == high:
        print(f"約 {low} 工作天（約 {low / 22:.1f} 個月）")
    else:
        print(f"約 {low}～{high} 工作天（約 {low / 22:.1f}～{high / 22:.1f} 個月）")
    if unknown:
        print("未納入估算的機能：" + "、".join(unknown))
    print("此為事務所經驗估算，從規劃設計至取得建照，施工另計。")


def show_details(work, staff=False):
    info = work["作品基本資料"]
    print(f"\n【{case_title(work, staff)}】")
    if staff:
        internal = work.get("內部資料", {})
        progress = internal.get("進度") or "未登錄"
        print(f"工程進度：{progress}")
    for paragraph in info["公開簡介"].split("\n"):
        if not paragraph:
            print()
        for start in range(0, len(paragraph), 50):
            print(paragraph[start:start + 50])
    print(f"{info['縣市']}{info['鄉鎮市區']}｜{info['建築類型／用途']}")
    print(f"基地面積：{area_text(info['基地面積（㎡）'])}")
    print(f"總樓地板面積：{area_text(info['總樓地板面積（㎡）'])}")
    for field in ("委託年份（西元）", "地上樓層數", "地下樓層數", "臥室數", "預計使用人數", "構造類型"):
        value = info.get(field)
        if value is None:
            value = "未提供"
        print(f"{field}：{value}")
    features = space_use_tags(work)
    if features:
        print("空間使用標記：" + "、".join(features))


def open_link(url, label):
    if not url:
        print(label + "尚未提供。")
        return
    print(f"{label}：{url}")
    try:
        if not webbrowser.open(url):
            print("可複製上方網址到瀏覽器開啟。")
    except webbrowser.Error:
        print("可複製上方網址到瀏覽器開啟。")