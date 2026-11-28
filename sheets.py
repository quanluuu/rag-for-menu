"""Đọc dữ liệu quán: menu từ file CSV có sẵn, lịch làm + checklist từ Google Sheets công khai."""
import csv
import io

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
