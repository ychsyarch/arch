import json
import logging
import sys
from pathlib import Path

from works_database import WorksDatabase, area_band
from case_tools import area_text, case_title, estimate_days, open_link, show_comparison, show_details, show_estimate


AREA_LABELS = {
    1: "未滿 1,200 平方公尺（約 360 坪以下）",
    2: "1,200 平方公尺以上、未滿 2,000 平方公尺（約 360～605 坪）",
    3: "2,000 平方公尺以上（約 605 坪起）",
}
MEMBERS = ["個人", "夫妻生活", "親子家庭", "三代同堂", "退休生活"]
QUALITIES = ["採光", "通風", "隱私", "景觀視野", "室內外連結"]
STEPS = [
    ("town", "鄉鎮市區"), ("kind", "建築類型"), ("area", "基地面積"),
    ("floors", "地上樓層數"), ("style", "建築風格"),
    ("member", "使用成員"), ("qualities", "空間品質"),
]


def choose(title, options, multi=False, allow_skip=True, back_label="返回", current_step=0, back_key="b", allow_menu=False, headings=None):
    print(f"\n{title}")
    numbered_options = {}
    for index, option in enumerate(options, 1):
        if headings and index in headings:
            print("\n" + headings[index])
        print(f"{index}. {option[1]}")
        numbered_options[str(index)] = option[0]
    if not options:
        print("目前案例沒有可選的資料。")
    while True:
        prompt = "輸入編號（複選用逗號分隔）" if multi else "輸入編號"
        if allow_skip:
            prompt += " ｜ Enter 不限"
        if current_step != 1 and back_key != "q":
            prompt += " ｜ " + back_key.upper() + "：" + back_label
        if current_step:
            prompt += " ｜ S1～S7：跳回指定題"
        if (current_step or allow_menu) and back_key != "q":
            prompt += " ｜ Q：返回作品查詢"
        if back_key == "q":
            prompt += " ｜ Q：" + back_label
        answer = input(prompt + "：").strip().lower()
        if current_step:
            answer = answer.replace("ｓ", "s")
        if (current_step or allow_menu) and answer in ("q", "ｑ"):
            return "q"
        if current_step and answer in ("s1", "s2", "s3", "s4", "s5", "s6", "s7"):
            if int(answer[1]) <= current_step:
                return answer
            print("請輸入目前或已答過的步驟，例如 S1。")
            continue
        if answer.replace("ｑ", "q") == back_key:
            return back_key
        if allow_skip and answer in ("0", ""):
            return [] if multi else 0
        parts = answer.replace("，", ",").split(",") if multi else [answer]
        selected = []
        for part in parts:
            part = part.strip()
            if part not in numbered_options:
                break
            value = numbered_options[part]
            if value not in selected:
                selected.append(value)
        else:
            return selected if multi else selected[0]
        print("請輸入清單上的編號。")


def step_options(key, works):
    if key in ("member", "qualities"):
        prefix = "使用成員：" if key == "member" else "空間品質："
        names = MEMBERS if key == "member" else QUALITIES
        options = []
        for name in names:
            for work in works:
                if work["住宅需求補填"].get(prefix + name) == "有":
                    options.append((name, name))
                    break
        return options

    fields = {"town": "鄉鎮市區", "kind": "建築類型／用途",
              "area": "基地面積（㎡）", "floors": "地上樓層數"}
    values = []
    for work in works:
        if key == "style":
            value = work["住宅需求補填"].get("外觀風格")
        else:
            value = work["作品基本資料"].get(fields[key])
            if key == "area":
                value = area_band(value)
        if value and value not in values:
            values.append(value)
    if key == "area":
        return [(value, AREA_LABELS[value]) for value in sorted(values)]
    if key == "floors":
        return [(value, f"{value} 層") for value in sorted(values)]
    return [(value, value) for value in values]


def read_needs(database, previous_needs=None, step=0, staff=None):
    print("請依序選擇您的需求：")
    step_labels = []
    for number, (_, title) in enumerate(STEPS, 1):
        step_labels.append(f"S{number} {title}")
    print(" > ".join(step_labels[:4]) + " >")
    print(" > ".join(step_labels[4:]) + " > 選案例 > 時程／地圖／照片")
    needs = {}
    if previous_needs is not None:
        for key, _ in STEPS[:step]:
            needs[key] = previous_needs[key]
    while step < len(STEPS):
        key, title = STEPS[step]
        option = choose(
            f"S{step + 1} {title}", step_options(key, database.candidates(needs, staff)),
            key == "qualities", back_label="上一題", current_step=step + 1,
        )
        if option == "q" or (option == "b" and step == 0):
            return None
        if option in ("b", "s1", "s2", "s3", "s4", "s5", "s6", "s7"):
            if option == "b":
                step -= 1
            else:
                step = int(option[1]) - 1
            # 保留跳回題目之前的答案，再依這些條件產生選項。
            previous_answers = {}
            for previous_key, _ in STEPS[:step]:
                previous_answers[previous_key] = needs[previous_key]
            needs = previous_answers
        else:
            needs[key] = option
            step += 1
    return needs


def confirm_features(work, staff):
    print("以下需求以本次回答覆蓋案例設定，面積、樓層與構造沿用案例。")
    confirmed = {}
    answers = [("有", "有需要"), ("無", "無需要"), ("未知", "尚未確定")]
    names = ["無障礙", "智慧家居", "節能設備", "其他"]
    step = 0
    while step < len(names):
        name = names[step]
        answer = choose(name, answers, allow_skip=False)
        if answer == "b":
            if step == 0:
                return
            step -= 1
        else:
            confirmed[name] = answer
            step += 1
    show_estimate(work, confirmed, staff)


def browse_case(work, automatic_map, staff, back_label="返回案例列表"):
    info = work["作品基本資料"]
    show_details(work, staff)
    show_estimate(work, staff=staff)
    if automatic_map:
        open_link(info.get("地圖網址"), "Google Maps")

    photo = info.get("作品介紹網址")
    if photo and "://example.invalid/" in photo:
        photo = None
    if not photo:
        print("作品照片尚未上架。")
    can_estimate = estimate_days(work) is not None
    actions = ["M 開啟 Google Maps"]
    if photo:
        actions.append("P 開啟作品照片網頁")
    if can_estimate:
        actions.append("T：確認機能並重新估算")
    if automatic_map:
        back_label = "返回推薦案例"
    actions.extend(["B：" + back_label, "Q：返回作品查詢", "E：結束查詢"])

    while True:
        answer = input("｜".join(actions) + "：").strip().lower()
        if answer in ("q", "e", "ｑ", "ｅ"):
            return answer.replace("ｑ", "q").replace("ｅ", "e")
        if answer in ("", "b", "0"):
            return
        if answer == "m":
            open_link(info.get("地圖網址"), "Google Maps")
        elif answer == "p" and photo:
            open_link(photo, "作品照片")
        elif answer == "t" and can_estimate:
            confirm_features(work, staff)
        else:
            print("請輸入畫面上的選項。")


def browse_results(results, staff):
    while True:
        print("\n【推薦案例】")
        options = []
        for score, code, work, reasons in results:
            info = work["作品基本資料"]
            label = case_title(work, staff)
            label += f"\n   基地面積：{area_text(info['基地面積（㎡）'])}"
            label += f"\n   樓層數：地上 {info['地上樓層數']} 層"
            match_label = f"需求媒合度（共 {-score} 分）："
            label += "\n   " + match_label
            if reasons:
                label += "、".join(reasons[:3])
                for start in range(3, len(reasons), 3):
                    indent = "　" * 10 + " " * (5 + len(str(-score)))
                    label += "、\n" + indent + "、".join(reasons[start:start + 3])
            else:
                label += "符合基本篩選條件"
            options.append((work, label))
        work = choose(
            "請選擇案例", options, allow_skip=False, back_label="返回作品查詢",
            current_step=len(STEPS), back_key="q",
        )
        if work == "q":
            return
        if work in ("s1", "s2", "s3", "s4", "s5", "s6", "s7"):
            return work
        action = browse_case(work, automatic_map=True, staff=staff)
        if action:
            return action


def browse_town(database, staff):
    counts = {}
    for work in database.visible_works(staff):
        town = work["作品基本資料"].get("鄉鎮市區")
        if town:
            counts[town] = counts.get(town, 0) + 1
    options = []
    for town in counts:
        count = counts[town]
        stars = "*" * (count // 5)
        label = f"{town}  {count:>3} 件"
        if stars:
            label += "  " + stars
        options.append((town, label))
    while True:
        town = choose("各鄉鎮市作品查詢\n（每滿 5 件以* 表示）", options, allow_skip=False,
                      back_label="返回作品查詢", back_key="q")
        if town == "q":
            return
        works = database.candidates({"town": town}, staff)
        action = browse_work_list(town + "作品", works, staff, from_town=True)
        if action:
            return action


def browse_work_list(title, works, staff, from_town=False):
    options = []
    for work in works:
        info = work["作品基本資料"]
        options.append((work, f"{case_title(work, staff)}｜{info['建築類型／用途']}"))
    while True:
        back_label = "返回選擇鄉鎮" if from_town else "返回"
        work = choose(f"【{title}】共 {len(works)} 件", options, allow_skip=False,
                      back_label=back_label, allow_menu=from_town)
        if work == "b":
            return
        if work == "q":
            return "q"
        action = browse_case(work, automatic_map=False, staff=staff)
        if action:
            return action


def search_works(database, staff):
    while True:
        keyword = input("\n作品名稱（部分）或編號 ｜Q：返回作品查詢｜Ｅ：結束查詢 ：").strip()
        command = keyword.lower()
        if command in ("e", "ｅ"):
            return "e"
        if command in ("", "q", "ｑ"):
            return
        works = database.search(keyword, staff)
        if works:
            action = browse_work_list("作品查詢結果", works, staff)
            if action:
                return action
        else:
            print("找不到相關作品，請試試其他關鍵字。")


def browse_design_reference(database, staff):
    steps = [("kind", "建築類型"), ("area", "基地面積"), ("floors", "地上樓層數")]
    needs = {}
    step = 0
    while step < len(steps):
        key, title = steps[step]
        current_needs = {}
        for previous_key, _ in steps[:step]:
            current_needs[previous_key] = needs[previous_key]
        needs = current_needs
        works = database.design_candidates(needs, staff)
        choice = choose(title, step_options(key, works), back_label="上一題", allow_menu=True)
        if choice == "q" or (choice == "b" and step == 0):
            return
        if choice == "b":
            step -= 1
            continue
        needs[key] = choice
        step += 1
        if step == len(steps):
            works = database.design_candidates(needs, staff)
            action = compare_design_results(works, staff)
            if action in ("q", "e"):
                return action
            step -= 1


def compare_design_results(works, staff):
    options = {}
    for index, work in enumerate(works, 1):
        options[str(index)] = work
    show_design_candidates(works)
    if len(works) < 2:
        print("案例不足 2 件，請放寬篩選條件。")
        return "b"
    while True:
        answer = input("輸入 2～3 個編號（空格分隔）｜B：返回篩選｜Q：返回作品查詢：").strip().lower()
        if answer in ("b", "q", "ｑ"):
            return "b" if answer == "b" else "q"
        parts = answer.split()
        selected = []
        if 2 <= len(parts) <= 3:
            for part in parts:
                if part not in options or options[part] in selected:
                    break
                selected.append(options[part])
            else:
                action = browse_comparison(selected, staff)
                if action in ("q", "e"):
                    return action
                show_design_candidates(works)
                continue
        print("請選擇 2～3 個不同的清單編號。")


def show_design_candidates(works):
    print(f"\n【設計參考搜尋結果】共 {len(works)} 件")
    for index, work in enumerate(works, 1):
        title = work["作品基本資料"]["對外作品名稱"]
        print(f"{index}. {work['作品編號']}｜{title}")


def browse_comparison(works, staff):
    keys = "1、2、3" if len(works) == 3 else "1、2"
    while True:
        show_comparison(works)
        while True:
            answer = input(f"{keys}：查看案例詳情｜B：返回篩選結果｜Q：返回作品查詢：").strip().lower()
            if answer in ("b", "q", "ｑ"):
                return "b" if answer == "b" else "q"
            for index, work in enumerate(works, 1):
                if answer == str(index):
                    break
            else:
                print("請輸入畫面上的選項。")
                continue
            break
        action = browse_case(work, automatic_map=False, staff=staff, back_label="返回比較結果")
        if action:
            return action


def progress_options(stages, groups):
    width = max(len(label) for stage, label in stages)
    options = []
    for stage, label in stages:
        # 中文標籤用全形空白補齊，件數用三格靠右對齊。
        padding = "　" * (width - len(label))
        options.append((stage, f"{label}{padding}  {len(groups.get(stage, [])):>3} 件"))
    return options


def browse_progress(database, staff):
    groups = database.progress_groups(staff)
    if not groups:
        print("目前沒有工程進度資料。")
        return
    sections = [
        ("建照", [
            ("建照_前置作業", "前置作業"),
            ("建照_設計平面草圖", "設計平面草圖"),
            ("建照_設計立面外觀", "設計立面外觀"),
            ("建照_送審中", "送審中"),
            ("建照_已核定（待開工）", "已核定（待開工）"),
            ("建照_變更設計", "變更設計"),
        ]),
        ("施工與勘驗", [("使照_開工", "開工"), ("使照｜勘驗", "勘驗")]),
        ("結案", [("已結束", "已結束")]),
    ]
    stages = []
    headings = {}
    for section, entries in sections:
        headings[len(stages) + 1] = section
        stages.extend(entries)
    known = [stage for stage, label in stages]
    for stage in groups:
        if stage not in known:
            if "其他進度" not in headings.values():
                headings[len(stages) + 1] = "其他進度"
            stages.append((stage, stage))
    options = progress_options(stages, groups)
    while True:
        stage = choose("【工程進度總覽】", options, allow_skip=False,
                       back_key="q", back_label="返回作品查詢", headings=headings)
        if stage == "q":
            return
        works = groups.get(stage, [])
        if not works:
            print("此階段目前沒有案件。")
        elif stage == "使照｜勘驗":
            action = browse_inspections(works, staff)
            if action:
                return action
        else:
            action = browse_progress_cases(stage, works, staff, "返回選擇工程階段")
            if action:
                return action


def browse_inspections(works, staff):
    groups = {}
    for work in works:
        progress = work["內部資料"]["進度"]
        if progress not in groups:
            groups[progress] = []
        groups[progress].append(work)
    order = ["放樣", "基礎"]
    for floor in "一二三四五六七八九十":
        order.append(f"{floor}樓頂板勘驗")
    order.extend(["屋頂版勘驗", "屋頂板勘驗"])
    stages = []
    for label in order:
        stage = "使照_" + label
        if stage in groups:
            stages.append((stage, label))
    known = [stage for stage, label in stages]
    for stage in groups:
        if stage not in known:
            stages.append((stage, stage))
    options = progress_options(stages, groups)
    while True:
        stage = choose("【勘驗細項】", options, allow_skip=False,
                       back_label="返回工程進度總覽", allow_menu=True)
        if stage == "b":
            return
        if stage == "q":
            return "q"
        action = browse_progress_cases(stage, groups[stage], staff, "返回選擇勘驗細項")
        if action:
            return action


def browse_progress_cases(stage, works, staff, back_label):
    options = []
    for work in works:
        progress = work["內部資料"].get("進度") or "未登錄"
        options.append((work, f"{case_title(work, staff)}｜{progress}"))
    while True:
        work = choose(f"【{stage}】共 {len(works)} 件", options, allow_skip=False,
                      back_label=back_label, allow_menu=True)
        if work == "b":
            return
        if work == "q":
            return "q"
        action = browse_case(work, automatic_map=False, staff=staff)
        if action:
            return action


def staff_login():
    # 目前為展示帳號
    identifier = input("請輸入員工帳號或編號（Enter 取消）：").strip()
    if not identifier:
        return None
    path = Path(__file__).parent / "user.json"
    try:
        with open(path, encoding="utf-8-sig") as file:
            users = json.load(file)["員工"]
    except (OSError, json.JSONDecodeError, KeyError, TypeError):
        print("讀不到員工資料，請確認 user.json 與 main.py 放在同一資料夾。")
        return None
    if not isinstance(users, list):
        print("員工資料格式錯誤，維持訪客模式。")
        return None
    password = input("密碼：")
    for user in users:
        if not isinstance(user, dict):
            continue
        account = str(user.get("員工帳號") or "")
        code = str(user.get("員工編號") or "")
        if (account and code and identifier.casefold() in (account.casefold(), code.casefold())
                and user.get("展示密碼") == password and user.get("員工權限等級") in ("管理員", "員工")):
            logging.info("%s %s登入成功", code, user["員工權限等級"])
            print("已登入員工模式。")
            return user
    logging.warning("員工登入失敗｜嘗試帳號或編號 %r", identifier[:80])
    print("帳號、編號或密碼不符，維持訪客模式。")
    return None


def load_database():
    try:
        return WorksDatabase()
    except (OSError, ValueError, KeyError, TypeError) as error:
        logging.error("案件資料讀取失敗｜Works_350_showcase.json 或 works_internal.json｜%s", error)
        return None


def update_progress(database, staff):
    code = input("作品編號（Enter 返回管理員選單）：").strip().upper()
    if not code:
        return
    for work in database.visible_works(staff):
        if work["作品編號"] == code:
            break
    else:
        print("找不到此作品編號。")
        return

    current = work["內部資料"].get("進度") or "未登錄"
    print(case_title(work, staff))
    print(f"目前進度：{current}")
    options = [(progress, progress) for progress in database.progress_choices]
    progress = choose("選擇新進度", options, allow_skip=False, back_label="取消更新")
    if progress == "b":
        return
    if progress == current:
        print("進度相同，資料維持原設定。")
        return

    publish = False
    print(f"進度變更：{current} > {progress}")
    if (work["內部資料"].get("既有公開") is not True
            and progress == "已結束" and work.get("資料確認狀態") == "已確認"):
        publish = input("是否公開此案件？（Y：公開｜Enter：維持未公開）：").strip().lower() == "y"
        if publish:
            print("儲存後訪客可查到此案。")
    if input("確認儲存？（Y：儲存｜Enter：取消）：").strip().lower() != "y":
        print("已取消更新。")
        return

    try:
        database.save_progress(work, progress, publish, staff)
    except (OSError, ValueError, KeyError, TypeError) as error:
        logging.error("%s 案件進度儲存失敗｜%s｜%s", staff["員工編號"], code, error)
        print("無法儲存案件進度，請確認資料檔後再試。")
        return
    publication = "｜已公開" if publish else ""
    logging.info("%s 更新案件工程進度｜%s｜%s > %s%s",
                 staff["員工編號"], code, current, progress, publication)
    print("已儲存工程進度。")


def show_admin_log(log_path):
    options = [
        ("recent", "最近 20 筆紀錄"),
        ("success", "登入成功（INFO）"),
        ("failure", "登入失敗（WARNING）"),
        ("read_error", "作品資料讀取失敗（ERROR）"),
    ]
    while True:
        category = choose("【操作紀錄】", options, allow_skip=False, back_label="返回管理員選單")
        if category == "b":
            return
        try:
            with open(log_path, encoding="utf-8") as file:
                lines = file.readlines()
        except (OSError, UnicodeError):
            print("目前無法讀取操作紀錄。")
            continue
        matches = []
        for line in lines:
            if (category == "recent"
                    or (category == "success" and " INFO " in line
                        and line.strip().endswith(("員工登入成功", "管理員登入成功")))
                    or (category == "failure" and " WARNING 員工登入失敗｜" in line)
                    or (category == "read_error" and " ERROR 案件資料讀取失敗｜" in line)):
                matches.append(line.strip())
        if not matches:
            print("目前沒有符合條件的操作紀錄。")
        for line in matches[-20:][::-1]:
            # 保留記事內容，無法在目前終端顯示的字元改用跳脫字元。
            encoding = sys.stdout.encoding or "utf-8"
            print(line.encode(encoding, errors="backslashreplace").decode(encoding))


def main():
    log_path = Path(__file__).parent / "zhuji.log"
    logging.basicConfig(filename=str(log_path), encoding="utf-8", errors="backslashreplace",
                        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    database = load_database()
    if database is None:
        print("暫時無法讀取作品資料。")
    else:
        print(f"已讀取 {len(database.visible_works())} 筆公開作品")
    staff = None
    while True:
        print("\n築跡｜YCH & SY Architecture 作品查詢")
        if staff:
            print(f"目前身分：{staff['員工權限等級']}｜{staff['員工編號']} {staff['員工帳號']}")
            if database is not None:
                public_count = len(database.visible_works())
                total_count = len(database.works)
                private_count = total_count - public_count
                print(f"已讀取 {public_count} 筆公開作品和 {private_count} 筆未公開作品，總共 {total_count} 筆作品")
                print(f"案件資料庫最後更新時間：{database.last_updated}")
        else:
            print("目前身分：訪客")
        admin = staff and staff["員工權限等級"] == "管理員"
        if admin:
            print("\n1. 更新案件工程進度\n2. 查看操作紀錄\n3. 登出")
        elif staff:
            print("\n1. 設計參考查找與比較\n2. 依作品名稱或編號查詢\n3. 依工程階段瀏覽案件")
        else:
            print("1. 依您的需求查詢推薦案例\n2. 各鄉鎮市作品查詢\n3. 依作品名稱或編號查詢")
        if not admin:
            print("4. 員工登出" if staff else "4. 員工登入")
        print("0. 離開（Enter 或 空白 皆可）")
        answer = input("請輸入選項：").strip()
        if answer in ("0", ""):
            return
        if admin:
            if answer == "1":
                if database is None:
                    print("暫時無法讀取作品資料。")
                else:
                    update_progress(database, staff)
            elif answer == "2":
                show_admin_log(log_path)
            elif answer == "3":
                staff = None
                print("已登出，回到訪客模式。")
            else:
                print("請輸入畫面上的選項。")
            continue
        action = None
        if answer in ("1", "2", "3") and database is None:
            print("暫時無法讀取作品資料。")
            continue
        if staff and answer == "1":
            action = browse_design_reference(database, staff)
        elif staff and answer == "2":
            action = search_works(database, staff)
        elif staff and answer == "3":
            action = browse_progress(database, staff)
        elif answer == "1":
            needs = read_needs(database, staff=staff)
            while needs is not None:
                action = browse_results(database.recommend(needs, staff), staff)
                if action not in ("s1", "s2", "s3", "s4", "s5", "s6", "s7"):
                    break
                needs = read_needs(database, needs, int(action[1]) - 1, staff)
                action = None
        elif answer == "2":
            action = browse_town(database, staff)
        elif answer == "3":
            action = search_works(database, staff)
        elif answer == "4":
            if staff:
                staff = None
                print("已登出，回到訪客模式。")
            else:
                staff = staff_login()
        else:
            print("請輸入畫面上的選項。")
        if action == "e":
            return


if __name__ == "__main__":
    main()