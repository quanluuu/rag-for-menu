from datetime import date

from sheets import dates_in_question

SAT = date(2026, 11, 28)  # Thứ 7


def test_relative_days():
    assert dates_in_question("chiều nay ai làm", SAT) == [SAT]
    assert dates_in_question("hôm nay ai làm", SAT) == [SAT]
    assert dates_in_question("sáng mai ai làm", SAT) == [date(2026, 11, 29)]
    assert dates_in_question("ngày mốt ai làm", SAT) == [date(2026, 11, 30)]
    assert dates_in_question("hôm qua ai làm tối", SAT) == [date(2026, 11, 27)]


def test_weekday_this_week_and_next_week():
    assert dates_in_question("tối thứ 5 ai làm", SAT) == [date(2026, 11, 26)]
    assert dates_in_question("thu 5 ai lam", SAT) == [date(2026, 11, 26)]
    assert dates_in_question("chủ nhật ai làm", SAT) == [date(2026, 11, 29)]
    assert dates_in_question("thứ 3 tuần sau ai làm", SAT) == [date(2026, 12, 1)]
    assert dates_in_question("thứ hai tuần sau", SAT) == [date(2026, 11, 30)]


def test_whole_week():
    this_week = [date(2026, 11, 23 + i) for i in range(7)]
    assert dates_in_question("Nv A tuần này làm những ngày nào", SAT) == this_week
    next_week = [date(2026, 11, 30)] + [date(2026, 12, 1 + i) for i in range(6)]
    assert dates_in_question("lịch tuần sau", SAT) == next_week


def test_explicit_date():
    assert dates_in_question("29/11 ai làm", SAT) == [date(2026, 11, 29)]


def test_several_days():
    assert dates_in_question("thứ 2 và thứ 4 ai làm sáng", SAT) == [date(2026, 11, 23), date(2026, 11, 25)]


def test_no_day_mentioned():
    assert dates_in_question("Nv A làm những ngày nào", SAT) == []
    assert dates_in_question("Bạc xỉu pha sao", SAT) == []
