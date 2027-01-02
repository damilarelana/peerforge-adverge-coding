from task import shorten


def test_no_partial_word():
    assert shorten('the quick brown fox', 12) == 'the quick'
    assert shorten('short', 20) == 'short'
