from task import mean


def test_empty_is_none():
    assert mean([]) is None
    assert mean([2, 4]) == 3
