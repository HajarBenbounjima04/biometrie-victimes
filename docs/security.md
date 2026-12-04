# Documentation de Sécurité

## Hiérarchie des clés
- **KEK (Key Encryption Key)** : Chiffre les DEK (Data Encryption Keys).
- **JWT Secret** : Signature des jetons de session.
- **Pseudo Key** : Génération des pseudonymes HMAC.
- **Decision Key** : Signature des décisions d'identification.

Toutes les clés sont stockées dans le dossier `secrets/` (ignoré par Git) avec des permissions restreintes (`chmod 600`).

## Authentification et Sessions
- **Mots de passe** : Hachage Argon2id (mémoire 64MB, itérations 3). Politique de 12 à 128 caractères.
- **TOTP** : Secret chiffré en base avec une clé dérivée de la KEK (HKDF-SHA256). Protection contre le rejeu par suivi du `step` temporel.
- **Sessions JWT** : 
  - `pre_token` (5 min) : après mot de passe, avant TOTP.
  - `access_token` (15 min) : session complète.
  - `refresh_token` (8h) : rotation à chaque utilisation (l'ancien est révoqué en base).
- **Verrouillage** : 5 échecs de connexion → blocage du compte pendant 15 minutes.

## RBAC (Contrôle d'Accès)
Une table centrale (`PERMISSIONS` dans `security/rbac.py`) définit les droits par rôle (ADMIN, ENROLLER, IDENTIFIER, AUDITOR). Refus par défaut pour toute action non listée. Le statut de l'opérateur est vérifié en base à chaque requête (une suspension est immédiate).

## Rate Limiting
Limitation à 10 requêtes par minute par IP sur `/auth/login` et `/auth/totp` via `slowapi`.
