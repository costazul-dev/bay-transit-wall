from display.render import PANEL_HEIGHT, row_top


def test_three_rows_fill_panel_top_to_bottom():
    tops = [row_top(index, 3, 18) for index in range(3)]
    assert tops == [0, 23, 46]
    assert tops[-1] + 18 == PANEL_HEIGHT


def test_single_row_sits_at_top():
    assert row_top(0, 1, 18) == 0
