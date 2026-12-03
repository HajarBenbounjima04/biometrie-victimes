import os
import secrets

KEYS = ["kek.key", "jwt.key", "pseudo.key", "decision.key"]
SECRETS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../secrets/dev"))

def main():
    os.makedirs(SECRETS_DIR, exist_ok=True)
    print(f"Génération des clés dans : {SECRETS_DIR}")
    
    for key_name in KEYS:
        path = os.path.join(SECRETS_DIR, key_name)
        if os.path.exists(path):
            print(f"⚠️  {key_name} existe déjà, ignoré.")
            continue
        
        # 32 octets = 256 bits
        key_bytes = secrets.token_bytes(32)
        with open(path, "wb") as f:
            f.write(key_bytes)
        
        # Permissions strictes (lecture/écriture propriétaire uniquement)
        os.chmod(path, 0o600)
        print(f"✅ {key_name} généré (32 octets).")

if __name__ == "__main__":
    main()
