import numpy as np

from llm import build_prompt
from rag import recipe_to_chunk, search, unaccent

RECIPE = {"nhom": "CAFE", "ten": "BẠC XỈU", "cong_thuc": "ĐÁ\n+ 11g nguyên liệu A", "luu_y": "-Lưu ý X"}


def test_unaccent():
    assert unaccent("BẠC XỈU") == "bac xiu"
    assert unaccent("Đen đá") == "den da"


def test_chunk_has_name_unaccented_name_and_recipe():
    c = recipe_to_chunk(RECIPE)
    assert "Món: BẠC XỈU" in c
    assert "Tên không dấu: bac xiu" in c
    assert "11g nguyên liệu A" in c
    assert "Lưu ý X" in c


def test_chunk_expands_abbreviated_name():
    c = recipe_to_chunk({**RECIPE, "ten": "AME CHANH VÀNG"})
    assert "Tên khác: AMERICANO CHANH VÀNG" in c


def test_chunk_lists_shop_aliases():
    c = recipe_to_chunk({**RECIPE, "ten": "BIỂN"})
    assert "Tên khác: CÀ PHÊ MUỐI, CAFE MUỐI" in c
    assert "ca phe muoi" in c  # bản không dấu của tên khác


def test_chunk_has_no_alias_line_when_nothing_to_expand():
    assert "Tên khác" not in recipe_to_chunk(RECIPE)


def test_chunk_marks_empty_recipe():
    c = recipe_to_chunk({**RECIPE, "cong_thuc": ""})
    assert "(chưa có trong tài liệu)" in c


def test_search_returns_most_similar_first():
    vecs = np.array([[1.0, 0.0], [0.0, 1.0], [0.7, 0.7]])
    vecs /= np.linalg.norm(vecs, axis=1, keepdims=True)
    assert search(np.array([0.0, 2.0]), vecs, k=2) == [1, 2]


def test_prompt_contains_question_context_and_rule():
    p = build_prompt("Bạc xỉu pha sao?", ["Món: BẠC XỈU ..."], today="Thứ 7, 28/11/2026 10:00")
    assert "Bạc xỉu pha sao?" in p
    assert "Món: BẠC XỈU" in p
    assert "Thứ 7, 28/11/2026" in p
    assert "Không tìm thấy trong tài liệu của quán" in p


def test_prompt_includes_checklist():
    p = build_prompt("Ca tối làm gì?", [], today="Thứ 5", checklist="Thứ 5 – Ca tối: VIỆC E")
    assert "## CHECKLIST\nThứ 5 – Ca tối: VIỆC E" in p


def test_prompt_includes_schedule():
    p = build_prompt("Ai làm?", [], today="Thứ 2", schedule="Thứ 2 02/11: Nv A 07:30–09:00")
    assert "## LỊCH LÀM\nThứ 2 02/11: Nv A 07:30–09:00" in p
