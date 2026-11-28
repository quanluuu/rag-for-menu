from sheets import parse_menu

# Giữ cấu trúc của data/menu.csv thật, nội dung là giả (không commit công thức thật).
ROWS = [
    ["", "", "", "", "", "", "", ""],
    ["NHÓM", "TÊN", "HÌNH ẢNH", "CÔNG THỨC", "", "LOẠI CỐC", "LƯU Ý", ""],
    ["CAFE TRUYỀN THỐNG", "BẠC XỈU", "", "ĐÁ\n+ 11g nguyên liệu A", "NÓNG\n+ 12g nguyên liệu A", "", "-Lưu ý X", ""],
    ["", "MÂY", "", "- Đánh bọt: 13g nguyên liệu B", "", "", "-Lưu ý Y", ""],
    ["", "", "", "", "", "", "", ""],
    ["NON-COFFEE", "CHOCOLATE ", "", "ĐÁ\n- nguyên liệu C", "NÓNG\n- nguyên liệu C", "", "-Lưu ý X", "- Đá: 14g nguyên liệu C"],
    ["", "TRÀ KHẾ", "", "", "", "", "", ""],
    ["", "", "", "CÔNG THỨC MẺ LỚN", "CÔNG THỨC ĐỂ PHỤC VỤ", "", "", ""],
    ["SIGNATURE", "MILK PUNCH\n(TRONG TRẺO)", "", "Bước chuẩn bị 1", "Bước phục vụ 1", "", "", ""],
]


def by_name(name):
    return next(r for r in parse_menu(ROWS) if r["ten"] == name)


def test_skips_header_and_blank_rows():
    names = [r["ten"] for r in parse_menu(ROWS)]
    assert names == ["BẠC XỈU", "MÂY", "CHOCOLATE", "TRÀ KHẾ", "MILK PUNCH (TRONG TRẺO)"]


def test_forward_fills_group():
    assert by_name("MÂY")["nhom"] == "CAFE TRUYỀN THỐNG"
    assert by_name("TRÀ KHẾ")["nhom"] == "NON-COFFEE"


def test_keeps_both_recipe_cells():
    assert "11g nguyên liệu A" in by_name("BẠC XỈU")["cong_thuc"]
    assert "12g nguyên liệu A" in by_name("BẠC XỈU")["cong_thuc"]


def test_single_cell_recipe_not_lost():
    assert "13g nguyên liệu B" in by_name("MÂY")["cong_thuc"]


def test_extra_columns_after_note_are_kept():
    assert "14g nguyên liệu C" in by_name("CHOCOLATE")["luu_y"]


def test_empty_recipe_is_marked():
    assert by_name("TRÀ KHẾ")["cong_thuc"] == ""


def test_subheader_labels_cells():
    ct = by_name("MILK PUNCH (TRONG TRẺO)")["cong_thuc"]
    assert "CÔNG THỨC MẺ LỚN:\nBước chuẩn bị 1" in ct
    assert "CÔNG THỨC ĐỂ PHỤC VỤ:\nBước phục vụ 1" in ct
