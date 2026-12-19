from task import merge


def test_merges():
    assert merge([1, 3], [2, 4]) == [1, 2, 3, 4]
