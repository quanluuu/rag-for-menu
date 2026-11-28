"""Kiểm tra nhanh các dịch vụ bên ngoài: python smoke.py"""
import os
import sys

from dotenv import load_dotenv
from google import genai

import sheets

sys.stdout.reconfigure(encoding="utf-8")
load_dotenv()


def check(name, fn):
    try:
        print(f"OK   {name}: {fn()}")
        return True
    except Exception as e:
        print(f"FAIL {name}: {e}")
        return False


def gemini_chat():
    client = genai.Client()
    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    reply = client.models.generate_content(model=model, contents="Trả lời 1 từ: thủ đô Việt Nam?")
    return f"{model} -> {reply.text.strip()[:40]}"


def gemini_embed():
    client = genai.Client()
    model = os.getenv("GEMINI_EMBED_MODEL", "gemini-embedding-2")
    r = client.models.embed_content(model=model, contents="bạc xỉu")
    return f"{model} -> {len(r.embeddings[0].values)} chiều"


def schedule():
    rows = sheets.fetch_csv(os.environ["SCHEDULE_SHEET_ID"], "Tháng 11/2026")
    times = [c for r in rows for c in r[2:16] if ":" in c]
    assert times, "cột giờ IN/OUT bị rỗng"
    return f"{len(rows)} dòng, {len(times)} ô giờ"


def checklist():
    rows = sheets.fetch_csv(os.environ["CHECKLIST_SHEET_ID"])
    return f"{len(rows)} dòng"


def menu():
    rows = sheets.read_menu_csv()
    return f"{len(rows)} dòng"


if __name__ == "__main__":
    results = [
        check("Gemini chat", gemini_chat),
        check("Gemini embedding", gemini_embed),
        check("Lịch làm (gviz)", schedule),
        check("Checklist (gviz)", checklist),
        check("Menu CSV", menu),
    ]
    sys.exit(0 if all(results) else 1)
