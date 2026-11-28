"""Phần R của RAG: đoạn văn bản -> vector -> tìm món gần nghĩa nhất với câu hỏi."""
import json
import os
import unicodedata

import numpy as np
from google import genai
from google.genai import types

INDEX_PATH, CHUNKS_PATH = "data/index.npy", "data/chunks.json"


def unaccent(s: str) -> str:
    s = s.replace("đ", "d").replace("Đ", "D")
    s = "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")
    return " ".join(s.lower().split())


# Từ viết tắt trong tên món -> tên đầy đủ. Thêm vào đây khi menu có cách viết tắt mới.
ABBREVIATIONS = {"AME": "AMERICANO"}


def recipe_to_chunk(r: dict[str, str]) -> str:
    """Một món -> đoạn văn bản tự đọc hiểu được (kèm tên đầy đủ nếu viết tắt, tên không dấu)."""
    full = " ".join(ABBREVIATIONS.get(w, w) for w in r["ten"].split())
    parts = [f"Nhóm: {r['nhom']}", f"Món: {r['ten']}"]
    if full != r["ten"]:
        parts.append(f"Tên khác: {full}")
    parts += [
        f"Tên không dấu: {unaccent(full)}",
        f"Công thức:\n{r['cong_thuc'] or '(chưa có trong tài liệu)'}",
    ]
    if r["luu_y"]:
        parts.append(f"Lưu ý:\n{r['luu_y']}")
    return "\n".join(parts)


def embed(texts: list[str], task: str) -> np.ndarray:
    """task: RETRIEVAL_DOCUMENT (lúc ingest) hoặc RETRIEVAL_QUERY (lúc hỏi). Trả về vector đã chuẩn hoá."""
    client = genai.Client()
    # Gửi list[Content]: gửi list[str] thì gemini-embedding-2 gộp tất cả thành 1 vector.
    contents = [types.Content(parts=[types.Part(text=t)]) for t in texts]
    r = client.models.embed_content(
        model=os.getenv("GEMINI_EMBED_MODEL", "gemini-embedding-2"),
        contents=contents,
        config=types.EmbedContentConfig(task_type=task),
    )
    vecs = np.array([e.values for e in r.embeddings], dtype=np.float32)
    return vecs / np.linalg.norm(vecs, axis=1, keepdims=True)


def search(query_vec: np.ndarray, vecs: np.ndarray, k: int = 3) -> list[int]:
    """Vị trí k đoạn giống câu hỏi nhất. vecs đã chuẩn hoá nên tích vô hướng = cosine similarity."""
    scores = vecs @ (query_vec / np.linalg.norm(query_vec))
    return [int(i) for i in np.argsort(-scores)[:k]]


def load_index() -> tuple[np.ndarray, list[str]]:
    with open(CHUNKS_PATH, encoding="utf-8") as f:
        return np.load(INDEX_PATH), json.load(f)


def retrieve(question: str, k: int = 3) -> list[str]:
    vecs, chunks = load_index()
    return [chunks[i] for i in search(embed([question], "RETRIEVAL_QUERY")[0], vecs, k)]
