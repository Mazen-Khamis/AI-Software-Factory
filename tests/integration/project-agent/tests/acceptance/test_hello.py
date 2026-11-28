from hello import hello


def test_hello_returns_a_greeting():
    assert hello().startswith("Hello")


def test_farewell_returns_a_farewell():
    from hello import farewell

    assert farewell().startswith("Goodbye")
