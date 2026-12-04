import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../backend')))

from app.core.db import SessionLocal, init_db
from app.storage.models import Operator, Role, OperatorStatus
from app.security.passwords import hash_password
from app.security.totp import generate_totp_secret, encrypt_totp_secret, get_provisioning_uri

def create_first_admin(username, password):
    init_db()
    db = SessionLocal()
    
    existing = db.query(Operator).filter(Operator.username == username).first()
    if existing:
        print(f"❌ L'opérateur {username} existe déjà.")
        return

    raw_totp = generate_totp_secret()
    enc_totp = encrypt_totp_secret(raw_totp)
    
    admin = Operator(
        username=username,
        pwd_hash=hash_password(password),
        totp_secret_enc=enc_totp,
        role=Role.ADMIN,
        status=OperatorStatus.ACTIVE
    )
    db.add(admin)
    db.commit()
    
    uri = get_provisioning_uri(raw_totp, username)
    
    print(f"✅ Admin {username} créé avec succès !")
    print(f"🔑 Secret TOTP (à usage unique) : {raw_totp}")
    print(f"🔗 URI pour le QR Code : {uri}")
    
    db.close()

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python scripts/create_admin.py <username> <password>")
        sys.exit(1)
    create_first_admin(sys.argv[1], sys.argv[2])
