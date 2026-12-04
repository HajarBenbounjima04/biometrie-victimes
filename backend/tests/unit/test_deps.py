from app.security.deps import require_challenge


def test_require_challenge_stub_exists():
    # On vérifie simplement que la fonction peut être appelée sans planter
    checker = require_challenge()
    assert checker is not None
