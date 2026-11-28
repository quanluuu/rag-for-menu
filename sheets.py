"""Đọc dữ liệu quán: menu từ file CSV có sẵn, lịch làm + checklist từ Google Sheets công khai."""
import csv
import io
import os
import re
import unicodedata
from datetime import date, timedelta

import requests


def fetch_csv(sheet_id: str, tab: str | None = None) -> list[list[str]]:
    """Tải một tab của sheet công khai, trả về các dòng thô. tab=None: tab đầu tiên."""
    params = {"tqx": "out:csv", "headers": "0"}  # headers=0: không để gviz gộp các dòng tiêu đề
    if tab:
        params["sheet"] = tab
    r = requests.get(
        f"https://docs.google.com/spreadsheets/d/{sheet_id}/gviz/tq", params=params, timeout=20
    )
    r.raise_for_status()
    if "text/csv" not in r.headers.get("content-type", ""):
        raise RuntimeError(f"Sheet {sheet_id} không trả về CSV (link còn công khai không?)")
    return list(csv.reader(io.StringIO(r.text)))


def read_menu_csv(path: str = "data/menu.csv") -> list[list[str]]:
    with open(path, encoding="utf-8") as f:
        return list(csv.reader(f))


def _one_line(s: str) -> str:
    return " ".join(s.split())


def parse_menu(rows: list[list[str]]) -> list[dict[str, str]]:
    """Các dòng thô của tab công thức -> [{nhom, ten, cong_thuc, luu_y}]."""
    h = next(i for i, r in enumerate(rows) if "TÊN" in (c.strip() for c in r))
    head = [c.strip() for c in rows[h]]
    col_nhom, col_ten, col_note = head.index("NHÓM"), head.index("TÊN"), head.index("LƯU Ý")
    col_ct = head.index("CÔNG THỨC")  # công thức chiếm 2 cột: col_ct và col_ct + 1

    recipes, nhom, labels = [], "", ("", "")
    for r in rows[h + 1 :]:
        r = r + [""] * (len(head) - len(r))
        if not any(c.strip() for c in r):
            labels = ("", "")  # dòng trống: hết phạm vi của tiêu đề phụ
            continue
        if r[col_nhom].strip():
            nhom = _one_line(r[col_nhom])
        cells = (r[col_ct].strip(), r[col_ct + 1].strip())
        ten = _one_line(r[col_ten])
        if not ten:
            labels = cells  # dòng tiêu đề phụ, vd "CÔNG THỨC MẺ LỚN" | "CÔNG THỨC ĐỂ PHỤC VỤ"
            continue
        parts = [f"{lb}:\n{c}" if lb else c for lb, c in zip(labels, cells) if c]
        recipes.append({
            "nhom": nhom,
            "ten": ten,
            "cong_thuc": "\n\n".join(parts),
            "luu_y": "\n".join(c.strip() for c in r[col_note:] if c.strip()),
        })
    return recipes


SHIFTS = ["CA SÁNG", "CA CHIỀU", "CA TỐI"]  # thứ tự 3 khối quy trình trong sheet (CSV không có tên khối)


def _day_name(s: str) -> str:
    s = _one_line(s).upper()
    return "Chủ Nhật" if s == "CHỦ NHẬT" else s.capitalize()


def _cleaning_by_day(rows: list[list[str]]) -> list[str]:
    """Bảng bên phải: ca × thứ -> việc vệ sinh. Kết thúc ở dòng 'NGƯỜI THỰC HIỆN'."""
    h = next(i for i, r in enumerate(rows) if "THỨ 2" in (_one_line(c).upper() for c in r))
    days = [j for j, c in enumerate(rows[h]) if _one_line(c).upper().startswith(("THỨ", "CHỦ NHẬT"))]
    col_ca = days[0] - 1
    tasks: dict[tuple[str, str], list[str]] = {}
    ca = ""
    for r in rows[h + 1 :]:
        if "NGƯỜI THỰC HIỆN" in (c.strip() for c in r):
            break
        ca = _one_line(r[col_ca]) or ca
        for j in days:
            if r[j].strip():
                tasks.setdefault((_day_name(rows[h][j]), ca.capitalize()), []).append(_one_line(r[j]))
    order = [_day_name(rows[h][j]) for j in days]
    return [f"{d} – {c}: {'; '.join(t)}" for (d, c), t in sorted(tasks.items(), key=lambda kv: order.index(kv[0][0]))]


def _shift_procedures(rows: list[list[str]]) -> list[str]:
    """Bảng bên trái (cột 0-4): mỗi khối bắt đầu ở dòng có 'Người thực hiện'."""
    starts = [i for i, r in enumerate(rows) if r[3].strip() == "Người thực hiện"]
    lines = []
    for n, (s, e) in enumerate(zip(starts, starts[1:] + [len(rows)])):
        lines.append(f"\nQUY TRÌNH {SHIFTS[n] if n < len(SHIFTS) else f'CA {n + 1}'}:")
        pending = ""  # số thứ tự nằm 1 dòng, nội dung nằm ở dòng dưới
        for r in rows[s + 1 : e]:
            stt, main, sub, phase = (_one_line(r[k]) for k in (0, 1, 2, 4))
            if phase:
                lines.append(f"[{phase}]")
            if stt and not main and not sub:
                pending = stt
            elif stt or main:
                num, pending = stt or pending, ""
                lines.append(f"{num}. {main}" if num else main)
            if sub:
                lines.append(f"   - {sub}")
    return lines


def parse_checklist(rows: list[list[str]]) -> str:
    """Tab checklist -> văn bản đưa thẳng vào prompt."""
    rows = [r + [""] * (16 - len(r)) for r in rows]
    return "\n".join(["VIỆC VỆ SINH THEO NGÀY:", *_cleaning_by_day(rows), *_shift_procedures(rows)])


def read_checklist() -> str:
    return parse_checklist(fetch_csv(os.environ["CHECKLIST_SHEET_ID"]))


WEEKDAYS = ["Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7", "Chủ Nhật"]


def _hhmm(s: str) -> str:
    m = re.match(r"\s*(\d{1,2}):(\d{2})", s)
    return f"{int(m[1]):02d}:{m[2]}" if m else ""


Shift = tuple[str, str, str]  # (tên, giờ vào, giờ ra)


def parse_schedule(rows: list[list[str]], month: int, year: int) -> tuple[dict[date, list[Shift]], dict[str, str]]:
    """Tab lịch tháng -> ({ngày: [(tên, vào, ra), ...]}, {tên: vị trí}).
    Mỗi tuần: dòng 'TÊN', dòng ngày (cột 2,4..14), các dòng nhân viên (cột j = IN, j+1 = OUT).
    Raise ValueError nếu ngày không khớp thứ (tab sai năm, hoặc gviz trả tab khác)."""
    shifts: dict[date, list[Shift]] = {}
    roles: dict[str, str] = {}
    cols: dict[int, date] = {}
    waiting_dates, name = False, ""
    for r in rows:
        r = r + [""] * (18 - len(r))
        c0, c1 = r[0].strip(), r[1].strip()
        if c0.upper() == "TÊN":
            waiting_dates, cols = True, {}
            continue
        if waiting_dates:
            for j in range(2, 16, 2):
                if re.fullmatch(r"\d{2}/\d{2}", r[j].strip()):
                    dd, mm = map(int, r[j].split("/"))
                    y = year - 1 if (mm == 12 and month == 1) else year + 1 if (mm == 1 and month == 12) else year
                    d = date(y, mm, dd)
                    if d.weekday() != (j - 2) // 2:
                        raise ValueError(f"{r[j]} không phải {WEEKDAYS[(j - 2) // 2]} năm {y}")
                    cols[j] = d
                    shifts.setdefault(d, [])
            waiting_dates, name = False, ""
            continue
        if c0 and not c1:  # hết bảng tuần (vd bảng tổng giờ cuối tab)
            cols = {}
        if not cols:
            continue
        if c0:
            name = _one_line(c0).title()
            roles[name] = _one_line(c1)
        for j, d in cols.items():
            a, b = _hhmm(r[j]), _hhmm(r[j + 1])
            if a or b:
                shifts[d].append((name, a, b))
    return shifts, roles


# Quy tắc quán: vào từ 07:30 (hoặc sớm hơn) là ca sáng; ra từ 21:30 (hoặc muộn hơn) là ca tối.
MORNING_START, EVENING_END = "07:30", "21:30"


def shift_labels(start: str, end: str) -> list[str]:
    """Ca của một dòng lịch. Vào 07:30 và ra 22:30 thì thuộc cả ca sáng lẫn ca tối."""
    labels = []
    if start and start <= MORNING_START:  # chuỗi HH:MM so sánh được trực tiếp
        labels.append("Ca sáng")
    if end and end >= EVENING_END:
        labels.append("Ca tối")
    if not labels:
        labels.append("Ca chiều" if start or end else "Không rõ ca")
    return labels


# Khung giờ trong ngày: ai có mặt (ca giao nhau với khung) thì được liệt kê, kèm ca của họ.
PARTS_OF_DAY = [("buổi sáng", "00:00", "12:00"), ("buổi chiều", "12:00", "17:00"), ("buổi tối", "17:00", "24:00")]


def _day_lines(d: date, day: list[Shift]) -> str:
    """Hai cách nhìn sẵn cho LLM chép: ai có mặt từng buổi, và ai thuộc ca nào."""
    head = f"{WEEKDAYS[d.weekday()]} {d:%d/%m}:"
    if not day:
        return f"{head} (không ai)"
    day = sorted(day, key=lambda s: s[1] or "99")
    fmt = lambda s: f"{s[0]} {s[1] or '?'}–{s[2] or '?'}"  # noqa: E731
    lines = []
    for part, ps, pe in PARTS_OF_DAY:
        present = [fmt(s) for s in day if (s[1] or "00:00") < pe and (s[2] or "24:00") > ps]
        if present:
            lines.append(f"Có mặt {part}: {'; '.join(present)}")
    for ca in ("Ca sáng", "Ca chiều", "Ca tối", "Không rõ ca"):
        members = [fmt(s) for s in day if ca in shift_labels(s[1], s[2])]
        if members:
            lines.append(f"{ca}: {'; '.join(members)}")
    return head + "".join(f"\n  {line}" for line in lines)


def _window(today: date, only: list[date] | None) -> list[date]:
    """Ngày cần đưa vào prompt: các ngày câu hỏi nhắc tới, nếu không thì tuần này + tuần sau."""
    if only:
        return only
    monday = today - timedelta(days=today.weekday())
    return [monday + timedelta(days=i) for i in range(14)]


def schedule_text(
    shifts: dict[date, list[Shift]], roles: dict[str, str], today: date, only: list[date] | None = None
) -> str:
    """Lịch các ngày cần hỏi -> văn bản cho prompt."""
    lines = [
        _day_lines(d, shifts[d]) if d in shifts else f"{WEEKDAYS[d.weekday()]} {d:%d/%m}: chưa có lịch trên sheet"
        for d in _window(today, only)
        if only or d in shifts
    ]
    if not lines:
        return "Chưa có lịch làm cho tuần này trên sheet."
    pos = "; ".join(f"{n}: {p}" for n, p in roles.items())
    return (
        "LỊCH LÀM (giờ vào–giờ ra). 'Có mặt buổi …' = mọi người đang làm trong buổi đó "
        "(sáng trước 12:00, chiều 12:00–17:00, tối sau 17:00). 'Ca …' = ca của người đó "
        "(ca sáng = vào 07:30, ca tối = ra từ 21:30, còn lại ca chiều):\n"
    ) + "\n".join(lines) + f"\n\nVị trí: {pos}"


def _load_month(sheet_id: str, month: int, year: int) -> tuple[dict[date, list[Shift]], dict[str, str]]:
    for tab in (f"Tháng {month}/{year}", f"Tháng {month}"):
        try:
            shifts, roles = parse_schedule(fetch_csv(sheet_id, tab), month, year)
        except ValueError:  # tab sai năm, hoặc gviz trả tab khác khi không có tab này
            continue
        if any(d.month == month and d.year == year for d in shifts):
            return shifts, roles
    return {}, {}


def read_schedule(today: date, only: list[date] | None = None) -> str:
    months = sorted({(d.month, d.year) for d in _window(today, only)}, key=lambda t: (t[1], t[0]))
    shifts: dict[date, list[Shift]] = {}
    roles: dict[str, str] = {}
    for m, y in months:
        s, r = _load_month(os.environ["SCHEDULE_SHEET_ID"], m, y)
        for d, v in s.items():
            if d.month == m or d not in shifts:  # ngày thuộc tháng nào thì ưu tiên tab tháng đó
                shifts[d] = v
        roles.update(r)
    return schedule_text(shifts, roles, today, only)


def unaccent(s: str) -> str:
    s = s.replace("đ", "d").replace("Đ", "D")
    s = "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")
    return " ".join(s.lower().split())


_WEEKDAY_WORDS = {"2": 0, "hai": 0, "3": 1, "ba": 1, "4": 2, "tu": 2, "5": 3, "nam": 3, "6": 4, "sau": 4, "7": 5, "bay": 5}


def dates_in_question(question: str, today: date) -> list[date]:
    """Các ngày câu hỏi nhắc tới ("nay", "mai", "thứ 5 tuần sau", "29/11"...). [] nếu không nhắc ngày nào."""
    s = unaccent(question)
    next_week = bool(re.search(r"\btuan (sau|toi)\b", s))
    monday = today - timedelta(days=today.weekday()) + timedelta(weeks=next_week)
    found = [
        today + timedelta(days=off)
        for pat, off in [(r"(?<!tuan )\bnay\b", 0), (r"\bmai\b", 1), (r"\bngay (mot|kia)\b", 2), (r"\bhom qua\b", -1)]
        if re.search(pat, s)
    ]
    found += [monday + timedelta(days=_WEEKDAY_WORDS[m[1]]) for m in re.finditer(r"\bthu (\w+)\b", s) if m[1] in _WEEKDAY_WORDS]
    if re.search(r"\bchu nhat\b|\bcn\b", s):
        found.append(monday + timedelta(days=6))
    for m in re.finditer(r"\b(\d{1,2})/(\d{1,2})\b", s):
        dd, mm = int(m[1]), int(m[2])
        try:
            found.append(date(today.year + (mm < today.month - 6), mm, dd))  # tháng 1 hỏi lúc tháng 12 -> năm sau
        except ValueError:
            pass
    if not found and (next_week or re.search(r"\btuan nay\b", s)):  # "tuần này"/"tuần sau" không kèm thứ: cả tuần
        found = [monday + timedelta(days=i) for i in range(7)]
    return sorted(set(found))


if __name__ == "__main__":
    # python sheets.py --dump  -> data/dump/*.json để xem dữ liệu thật (data/ không commit)
    import json
    import os
    import sys

    from dotenv import load_dotenv

    if "--dump" in sys.argv:
        load_dotenv()
        os.makedirs("data/dump", exist_ok=True)
        dumps = {
            "menu": parse_menu(read_menu_csv()),
            "schedule": fetch_csv(os.environ["SCHEDULE_SHEET_ID"], "Tháng 11/2026"),
            "checklist": fetch_csv(os.environ["CHECKLIST_SHEET_ID"]),
        }
        for name, data in dumps.items():
            with open(f"data/dump/{name}.json", "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=1)
            print(f"data/dump/{name}.json: {len(data)} mục")
