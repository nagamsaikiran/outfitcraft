from app.passwords import hash_password, is_right


def test_only_the_right_password_is_accepted() -> None:
    password_hash = hash_password("four plain words here")

    assert is_right("four plain words here", password_hash)
    assert not is_right("four plain words", password_hash)
    # Nobody has an account without a password.
    assert not is_right("nobody has this password", None)


def test_the_same_password_never_looks_the_same() -> None:
    assert hash_password("four plain words here") != hash_password(
        "four plain words here"
    )
