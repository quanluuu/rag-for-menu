from datetime import date

import pytest

from sheets import parse_schedule, schedule_text

# Cấu trúc giống tab lịch thật (tháng 11/2026), tên + giờ giả.
# Cột 2..15 = 7 ngày × (IN, OUT); cột 16-17 = TỔNG GIỜ, HỖ TRỢ.
E = [""] * 18


def row(*cells):
    return list(cells) + [""] * (18 - len(cells))


def days(*dd):  # dòng ngày: cột 2, 4, ..., 14
    r = E.copy()
    for k, d in enumerate(dd):
        if d:
            r[2 + 2 * k] = d
    return r


ROWS = [
    row("Tên", "VỊ TRÍ"),
    days("", "", "", "", "", "", "01/11"),
    row("NV A", "QC", "", "", "", "", "", "", "", "", "", "", "", "", "11:00", "12:00"),
    row("TÊN", "VỊ TRÍ"),
    days("02/11", "03/11", "04/11", "05/11", "06/11", "07/11", "08/11"),
    row("NV A", "QC", "07:30:00", "09:00:00"),
    row("", "", "15:00:00", "16:00:00"),  # ca gãy: dòng thứ 2 của NV A
    row(" NV B", "BARISTA", "", "", "8:15", "10:00:00", "", "", "", "", "", "", "", "", "", "", "9:00:00", "99 đ"),
    row("TÊN", "VỊ TRÍ"),
    days("30/11", "01/12", "02/12", "03/12", "04/12", "05/12", "06/12"),
    row("NV B", "BARISTA", "", "", "13:00:00", "14:00:00"),
    row("Tháng 7/2026"),  # bảng tổng giờ cuối tab: bỏ
    row("1", "NV A", "", "", "110:00:00"),
]


def test_parses_shifts_by_date():
    d, _ = parse_schedule(ROWS, 11, 2026)
    assert d[date(2026, 11, 1)] == [("Nv A", "11:00", "12:00")]
    assert d[date(2026, 11, 3)] == [("Nv B", "08:15", "10:00")]


def test_split_shift_keeps_both_lines():
    d, _ = parse_schedule(ROWS, 11, 2026)
    assert d[date(2026, 11, 2)] == [("Nv A", "07:30", "09:00"), ("Nv A", "15:00", "16:00")]


def test_week_spanning_next_month():
    d, _ = parse_schedule(ROWS, 11, 2026)
    assert d[date(2026, 12, 1)] == [("Nv B", "13:00", "14:00")]
    assert d[date(2026, 11, 30)] == []


def test_ignores_totals_support_and_summary_table():
    d, _ = parse_schedule(ROWS, 11, 2026)
    text = str(d)
    assert "99" not in text and "110" not in text and "09:00:00" not in text


def test_roles():
    _, roles = parse_schedule(ROWS, 11, 2026)
    assert roles == {"Nv A": "QC", "Nv B": "BARISTA"}


def test_wrong_year_is_rejected():
    # 02/11/2025 không phải thứ Hai -> tab này không phải tháng 11/2025
    with pytest.raises(ValueError):
        parse_schedule(ROWS, 11, 2025)


def test_text_shows_this_week_and_next_from_monday():
    d, roles = parse_schedule(ROWS, 11, 2026)
    t = schedule_text(d, roles, today=date(2026, 11, 4))
    assert (
        "Thứ 2 02/11:\n"
        "  Có mặt buổi sáng: Nv A 07:30–09:00\n"
        "  Có mặt buổi chiều: Nv A 15:00–16:00\n"
        "  Ca sáng: Nv A 07:30–09:00\n"
        "  Ca chiều: Nv A 15:00–16:00"
    ) in t
    assert "01/11" not in t  # trước thứ Hai tuần này
    assert "30/11" not in t  # quá tuần sau
    assert "Nv A: QC" in t
    t = schedule_text(d, roles, today=date(2026, 12, 1))
    assert "Thứ 2 30/11: (không ai)" in t
    assert "Thứ 3 01/12:\n  Có mặt buổi chiều: Nv B 13:00–14:00\n  Ca chiều: Nv B 13:00–14:00" in t


def test_text_only_asked_days():
    d, roles = parse_schedule(ROWS, 11, 2026)
    t = schedule_text(d, roles, today=date(2026, 11, 4), only=[date(2026, 11, 3), date(2026, 11, 20)])
    assert "Thứ 3 03/11:" in t
    assert "02/11" not in t
    assert "Thứ 6 20/11: chưa có lịch trên sheet" in t


def test_text_when_no_schedule():
    assert "chưa có lịch" in schedule_text({}, {}, today=date(2026, 11, 4)).lower()


def test_shift_labels_shop_rule():
    # Quy tắc quán: vào 07:30 (hoặc sớm hơn) = sáng; ra 21:30 (hoặc muộn hơn) = tối; còn lại = chiều
    from sheets import shift_labels
    assert shift_labels("07:30", "15:30") == ["Ca sáng"]
    assert shift_labels("13:30", "21:30") == ["Ca tối"]
    assert shift_labels("17:30", "22:30") == ["Ca tối"]
    assert shift_labels("12:30", "19:30") == ["Ca chiều"]
    assert shift_labels("08:00", "12:00") == ["Ca chiều"]
    assert shift_labels("07:30", "22:30") == ["Ca sáng", "Ca tối"]
    assert shift_labels("", "") == ["Không rõ ca"]


def test_lists_everyone_present_in_each_part_of_day():
    shifts = {date(2026, 11, 2): [("Nv C", "18:30", "22:30"), ("Nv D", "07:30", "15:30"), ("Nv E", "13:30", "21:30")]}
    t = schedule_text(shifts, {}, today=date(2026, 11, 2))
    assert (
        "Thứ 2 02/11:\n"
        "  Có mặt buổi sáng: Nv D 07:30–15:30\n"
        "  Có mặt buổi chiều: Nv D 07:30–15:30; Nv E 13:30–21:30\n"
        "  Có mặt buổi tối: Nv E 13:30–21:30; Nv C 18:30–22:30\n"
        "  Ca sáng: Nv D 07:30–15:30\n"
        "  Ca tối: Nv E 13:30–21:30; Nv C 18:30–22:30"
    ) in t
