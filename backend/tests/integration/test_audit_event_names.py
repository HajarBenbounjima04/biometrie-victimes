"""Les événements d'audit émis par les routes M2 doivent appartenir au catalogue commun (T11)."""

import pathlib
import re

CATALOGUE = {
    "ENROLL_SUBJECT", "ENROLL_FAILED", "REENROLL_FAILED", "TEMPLATE_UPDATED", "REVOKE_SUBJECT",
    "DELETE_SUBJECT", "VERIFY", "IDENTIFY", "DECISION_VALIDATED", "SIGNATURE_INVALID",
}
ROUTES = pathlib.Path(__file__).resolve().parents[2] / "app" / "api" / "routes"


def test_audit_events_of_m2_routes_are_in_the_shared_catalogue():
    used = set()
    for name in ("subjects.py", "matching.py", "decisions.py"):
        text = (ROUTES / name).read_text()
        used |= set(re.findall(r'record\(\s*"([A-Z_]+)"', text))
        used |= set(re.findall(r'_(?:prepare|read_probe)\([^)]*?"([A-Z_]+)"', text, re.S))
    assert used, "aucun appel record() détecté"
    assert used <= CATALOGUE, f"événements hors catalogue : {sorted(used - CATALOGUE)}"
