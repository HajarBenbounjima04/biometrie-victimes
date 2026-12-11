from app.security.deps import require_challenge


def test_require_challenge_exists():
    # On vérifie simplement que la fonction existe et peut être importée
    assert require_challenge is not None