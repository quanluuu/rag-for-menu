from sheets import parse_checklist

# Cấu trúc giống tab checklist thật, nội dung giả.
# Trái (cột 0-4): quy trình theo ca, 3 khối. Phải (cột 8-15): việc vệ sinh theo ngày.
E = [""] * 16


def row(**cells):
    r = E.copy()
    for k, v in cells.items():
        r[int(k[1:])] = v
    return r


ROWS = [
    row(c4="Thời gian", c9="THỨ 2", c10="THỨ 3", c11="THỨ 4", c12="THỨ 5", c13="THỨ 6", c14="THỨ 7 ", c15="CHỦ NHẬT"),
    row(c1="Công việc", c3="Người thực hiện", c7="CÔNG VIỆC", c8="CA SÁNG"),
    row(c0="1", c1="Mở cửa hàng", c4="ĐẦU CA - TRONG CA", c9="VIỆC A", c10="VIỆC B"),
    row(c0="2", c1="Kiểm tra dụng cụ", c2="Kiểm tra máy", c13="VIỆC C"),
    row(c2="Kiểm tra nguyên liệu", c8="CA CHIỀU", c9="VIỆC D"),
    row(c8="CA TỐI", c12="VIỆC E"),
    row(c12="VIỆC F "),
    row(c0="3"),
    row(c1="Lau bàn", c9="VIỆC G"),
    row(c0="4", c1="Bàn giao ca", c4="CUỐI CA", c7="NGƯỜI THỰC HIỆN"),
    row(c1="Lưu ý: khi rảnh thì lau bàn", c9="VIỆC X"),  # cột 9 dưới "NGƯỜI THỰC HIỆN": danh sách gợi ý, bỏ
    row(c3="Người thực hiện", c4="Thời gian"),
    row(c0="1", c1="Nhận ca chiều", c4="ĐẦU CA - TRONG CA"),
    row(c3="Người thực hiện", c4="Thời gian"),
    row(c0="1", c1="Khóa cửa", c4="CUỐI CA"),
]


def test_daily_cleaning_by_day_and_shift():
    text = parse_checklist(ROWS)
    assert "Thứ 2 – Ca sáng: VIỆC A" in text
    assert "Thứ 3 – Ca sáng: VIỆC B" in text
    assert "Thứ 6 – Ca sáng: VIỆC C" in text
    assert "Thứ 2 – Ca chiều: VIỆC D" in text
    assert "Thứ 5 – Ca tối: VIỆC E; VIỆC F" in text
    assert "Thứ 2 – Ca tối: VIỆC G" in text


def test_number_on_its_own_row_joins_next_line():
    assert "3. Lau bàn" in parse_checklist(ROWS)


def test_ignores_list_below_assignee_marker():
    assert "VIỆC X" not in parse_checklist(ROWS)


def test_shift_procedures_in_order():
    text = parse_checklist(ROWS)
    sang, chieu, toi = (text.index(f"QUY TRÌNH {ca}") for ca in ("CA SÁNG", "CA CHIỀU", "CA TỐI"))
    assert sang < text.index("Mở cửa hàng") < chieu < text.index("Nhận ca chiều") < toi < text.index("Khóa cửa")


def test_procedure_keeps_phase_steps_and_subitems():
    text = parse_checklist(ROWS)
    assert "[ĐẦU CA - TRONG CA]" in text
    assert "1. Mở cửa hàng" in text
    assert "- Kiểm tra máy" in text
    assert "- Kiểm tra nguyên liệu" in text
    assert "Lưu ý: khi rảnh thì lau bàn" in text
