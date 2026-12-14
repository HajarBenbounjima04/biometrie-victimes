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

## Hiérarchie des clés et protection des données

- **KEK (Key Encryption Key)** : Clé maîtresse de 256 bits, stockée hors du dépôt (dans `secrets/`). Elle ne sert qu'à chiffrer les DEK.
- **DEK (Data Encryption Key)** : Générée aléatoirement pour chaque gabarit biométrique. Chiffre le gabarit avec AES-256-GCM.
- **Pseudonymisation** : Les identifiants des victimes sont hachés avec HMAC-SHA256 (clé dédiée) et tronqués pour former un pseudonyme unique (ex: `P-ABCD...`). Aucun nom n'est stocké dans la table des sujets.
- **Identité** : Si un libellé est fourni, il est chiffré avec une clé dérivée de la KEK (HKDF, `info=b"identity"`) et stocké dans une table séparée (`identity_map`), accessible uniquement par les administrateurs.

**Limites** : L'effacement cryptographique (destruction de la DEK) ne couvre pas les sauvegardes faites avant la suppression. En production, un coffre-fort de clés (Vault) sera nécessaire (V3).

## Défi-réponse cryptographique (T12)
- **Enregistrement de la clé** : L'opérateur enregistre sa clé publique ECDSA P-256 (SPKI DER base64) via `POST /operators/{id}/pubkey`.
- **Émission du nonce** : `GET /auth/challenge` génère un nonce aléatoire (128 bits) valable 60 secondes, avec un maximum de 5 nonces actifs par opérateur.
- **Signature** : Le client signe le message `nonce|timestamp|METHOD|path` avec sa clé privée.
- **Vérification** : Le serveur vérifie la signature (conversion P1363 → DER) et consomme le nonce de manière atomique (protection anti-rejeu).
- **Routes protégées** : Toutes les routes sensibles (création d'opérateur, enrôlement, vérification, identification, validation) exigent un défi valide.

## Communications sécurisées (TLS)

- **Reverse Proxy Caddy** : Écoute en HTTPS sur le port 8443 et redirige tout le trafic HTTP (port 8080) vers HTTPS avec un code 308.
- **Certificats** : Générés localement avec `mkcert` pour le développement (dossier `certs/` ignoré par Git).
- **En-têtes de sécurité** :
  - `Strict-Transport-Security` (HSTS) : Force le navigateur à utiliser HTTPS.
  - `Content-Security-Policy` (CSP) : Restreint les sources de scripts et de styles.
  - `X-Content-Type-Options: nosniff` : Empêche le navigateur de deviner le type MIME.
  - `Referrer-Policy: no-referrer` : Ne transmet pas l'URL de provenance.
  - `Permissions-Policy` : Restreint l'accès à la caméra.
- **En-tête `Server`** : Supprimé pour ne pas révéler la technologie utilisée (Caddy).
- **TLS 1.1** : Refusé (seuls TLS 1.2 et 1.3 sont acceptés).

## Mode dégradé (limite V1)

Pour la V1, le mode dégradé a été désactivé par défaut (`degraded = False` dans les jetons JWT). 
Cela signifie que l'authentification par mot de passe + TOTP suffit pour toutes les actions, sans vérification biométrique supplémentaire de l'opérateur.

**Justification :** Débloquer le frontend (M4) et simplifier la V1.

**Limite :** L'exigence F-02b (privilèges réduits en mode secours) n'est pas pleinement respectée. 
En V2, une route `POST /auth/biometric` permettra à l'opérateur de lever le mode dégradé après vérification biométrique.

**Sécurité résiduelle :** Les routes sensibles restent protégées par le RBAC (`require_role`) et le défi-réponse anti-rejeu (`require_challenge`).