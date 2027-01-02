from task import key


def test_normalises():
    assert key('  Foo   Bar ') == 'foo bar'
