# Documentation de Sécurité

## Hiérarchie des clés
- **KEK (Key Encryption Key)** : Chiffre les DEK (Data Encryption Keys).
- **JWT Secret** : Signature des jetons de session.
- **Pseudo Key** : Génération des pseudonymes HMAC.
- **Decision Key** : Signature des décisions d'identification.

Toutes les clés sont stockées dans le dossier `secrets/` (ignoré par Git) avec des permissions restreintes (`chmod 600`).
