import uuid
import pytest
from app.storage.pseudonym import make_pseudonym

def test_pseudonym_format():
    test_uuid = uuid.uuid4()
    pseudonym = make_pseudonym(test_uuid)
    
    assert pseudonym.startswith("P-")
    assert len(pseudonym) == 18 # "P-" + 16 caractères
    # On vérifie que ce sont bien des caractères base32 (majuscules et chiffres 2-7)
    assert all(c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567" for c in pseudonym[2:])

def test_pseudonym_determinism():
    test_uuid = uuid.uuid4()
    p1 = make_pseudonym(test_uuid)
    p2 = make_pseudonym(test_uuid)
    
    # Le même UUID doit donner le même pseudonyme
    assert p1 == p2

def test_different_uuids_give_different_pseudonyms():
    p1 = make_pseudonym(uuid.uuid4())
    p2 = make_pseudonym(uuid.uuid4())
    
    assert p1 != p2

def test_no_collision_on_10k_uuids():
    pseudonyms = set()
    for _ in range(10000):
        p = make_pseudonym(uuid.uuid4())
        assert p not in pseudonyms # Détection de collision
        pseudonyms.add(p)
