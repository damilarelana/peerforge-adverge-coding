from task import parse


def test_ignores_malformed():
    assert parse(['a=1', 'nonsense', 'b=2']) == {'a': '1', 'b': '2'}
