"""Dựng index menu: python ingest.py (chạy lại mỗi khi tải menu.csv mới)."""
import json
import sys

import numpy as np
from dotenv import load_dotenv

import rag
import sheets

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    load_dotenv()
    chunks = [rag.recipe_to_chunk(r) for r in sheets.parse_menu(sheets.read_menu_csv())]
    vecs = rag.embed(chunks, "RETRIEVAL_DOCUMENT")
    np.save(rag.INDEX_PATH, vecs)
    with open(rag.CHUNKS_PATH, "w", encoding="utf-8") as f:
        json.dump(chunks, f, ensure_ascii=False, indent=1)
    print(f"Đã lưu {len(chunks)} món, vector {vecs.shape[1]} chiều -> {rag.INDEX_PATH}")
