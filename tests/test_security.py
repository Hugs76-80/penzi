from app.utils import security


def test_codes_are_six_digits():
    for _ in range(50):
        code = security.generate_code()
        assert len(code) == 6
        assert code.isdigit()


def test_a_code_hashes_differently_for_another_phone_or_purpose():
    base = security.hash_code("254711111111", "SIGNUP", "123456")
    assert len(base) == 64
    assert base == security.hash_code("254711111111", "SIGNUP", "123456")
    assert base != security.hash_code("254722222222", "SIGNUP", "123456")
    assert base != security.hash_code("254711111111", "SIGNIN", "123456")


def test_tokens_are_long_and_unique():
    first, second = security.new_token(), security.new_token()
    assert first != second
    assert len(first) >= 40


def test_a_token_hash_is_stable_and_is_not_the_token():
    token = security.new_token()
    assert security.hash_token(token) == security.hash_token(token)
    assert security.hash_token(token) != token
