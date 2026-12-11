# scripts/verify_audit.py
"""Script CLI de vérification de l'intégrité du journal d'audit (exit 0=OK, 1=KO)."""

import os
import sys

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../backend")))

from app.audit.verify import verify_chain  # noqa: E402
from app.core.db import SessionLocal, init_db  # noqa: E402


def main() -> int:
    init_db()
    db = SessionLocal()
    try:
        report = verify_chain(db)
    finally:
        db.close()

    if report.ok:
        print(f"OK: chaîne d'audit valide ({report.checked} entrées vérifiées).")
        return 0

    print(
        f"KO: rupture détectée à l'entrée id={report.first_bad_id} "
        f"(raison={report.reason}, vérifiées={report.checked})."
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
