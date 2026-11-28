"""Đọc dữ liệu quán: menu từ file CSV có sẵn, lịch làm + checklist từ Google Sheets công khai."""
import csv
import io
import os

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
