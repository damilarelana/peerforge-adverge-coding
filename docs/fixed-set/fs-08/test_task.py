from task import change


def test_zero_old_is_none():
    assert change(0, 5) is None
    assert change(10, 15) == 0.5
