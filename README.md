# Plateforme biométrique multimodale de confiance numérique

Projet académique réalisé dans le cadre du module **Biométrie et Confiance Numérique** à l'ENSET Mohammedia – Université Hassan II de Casablanca.

## 1. Présentation du projet

Ce projet consiste à développer un prototype expérimental de plateforme d'identification biométrique multimodale sécurisée, appliqué à un registre d'identification de victimes de catastrophes naturelles au Maroc.

La plateforme combine deux modalités biométriques :
- **Visage** : extraction et comparaison de descripteurs faciaux.
- **Empreinte digitale** : extraction et comparaison de minuties.

Elle permet :
- L'authentification sécurisée des opérateurs habilités.
- La vérification biométrique 1:1.
- L'identification expérimentale 1:N.
- La fusion des scores biométriques.
- La traçabilité des opérations et la validation humaine des candidats.

**Important :** il s'agit d'un prototype académique et expérimental, non destiné à un déploiement opérationnel. Aucune donnée biométrique de personnes réelles ne sera utilisée.

## 2. Architecture technique

Le projet adopte une architecture de **monolithe modulaire**, sans microservices, organisée autour de cinq modules backend :

- `security` : authentification, sessions, RBAC et protection anti-rejeu.
- `biometrics` : traitement du visage, des empreintes et fusion des scores.
- `decision` : seuils et gestion des décisions.
- `storage` : persistance et chiffrement des références biométriques.
- `audit` : journalisation et vérification de l'intégrité.

### Stack technique

| Composant | Technologie |
|---|---|
| Backend | Python 3.11 |
| API | FastAPI, Pydantic v2 |
| ORM / Base de données | SQLAlchemy 2, SQLite |
| Traitement du visage | InsightFace, ONNX Runtime |
| Traitement des empreintes | OpenCV, fingerprint-enhancer |
| Fusion | NumPy, scikit-learn |
| Authentification | Argon2id, PyJWT, pyotp |
| Cryptographie | cryptography |
| Frontend | React, Vite, WebCrypto |
| Tests | pytest, httpx, pytest-cov |
| Analyse de sécurité | Bandit, pip-audit |
| Conteneurisation | Docker Compose |
| Intégration continue | GitHub Actions |

*Certaines bibliothèques biométriques restent soumises à validation technique et de licence.*

## 3. Structure cible du projet

```text
biometrie-victimes/
│
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── security/
│   │   ├── biometrics/
│   │   │   ├── face/
│   │   │   ├── fingerprint/
│   │   │   └── fusion/
│   │   ├── decision/
│   │   ├── storage/
│   │   ├── audit/
│   │   └── core/
│   │
│   └── tests/
│       ├── unit/
│       ├── integration/
│       ├── security/
│       └── biometrics/
│
├── frontend/
│   └── src/
│       ├── pages/
│       ├── components/
│       ├── crypto/
│       └── api/
│
├── eval/
│
├── infra/
│   └── certs/
│
├── Docs/
│
├── docker-compose.yml
├── .gitignore
└── README.md
```

Cette arborescence représente l'organisation cible de la V1, pas nécessairement l'état actuel de tous les fichiers.

## 4. Sécurité et confiance numérique

La sécurité constitue une priorité du projet.

Les principaux mécanismes prévus sont :

- Hachage des mots de passe avec Argon2id.
- Authentification multifacteur avec TOTP.
- Gestion des rôles et des autorisations (RBAC).
- Sessions sécurisées avec JWT.
- Chiffrement des références biométriques avec AES-256-GCM.
- Pseudonymisation avec HMAC-SHA256.
- Preuve cryptographique par ECDSA P-256.
- Protection contre les attaques par rejeu.
- Journal d'audit chaîné par SHA-256.
- Communications sécurisées par TLS.

Les données biométriques brutes ne doivent pas être conservées après leur extraction.

## 5. Évaluation expérimentale

L'évaluation repose sur des jeux de données publics ou synthétiques :

- LFW pour les visages.
- SOCOFing pour les empreintes digitales.
- Sujets chimériques pour les expérimentations multimodales.

Les performances seront évaluées à l'aide de métriques telles que FAR, FRR, EER, ROC/DET et CMC.

Les seuils et résultats seront déterminés à partir des expérimentations réellement exécutées.

## 6. Organisation du travail

Le projet est réalisé par une équipe de quatre membres :

| Membre | Responsabilité principale |
|---|---|
| M1 | Sécurité et socle backend |
| M2 | Visage et API |
| M3 | Empreintes, fusion et décision |
| M4 | Frontend et conformité |

Le développement suit un planning V1 de 10 jours, organisé en tâches identifiées de T01 à T25.

Chaque module doit être testé par un membre différent de son auteur.

## 7. Gestion du projet

- **Versionnement :** Git et GitHub.
- **Branches :** branches de fonctionnalités dédiées.
- **Intégration continue :** GitHub Actions (lint et tests).
- **Conteneurisation :** Docker Compose.
- **Dépendances :** versions épinglées dans `requirements.txt`.
- **Protection des données :** aucun secret, certificat privé ou dataset biométrique ne doit être versionné.

## 8. Documentation

Les documents de référence du projet sont disponibles dans le dossier `Docs/` :

- Cahier des charges.
- Planning et diagrammes de Gantt.
- Justification du cas d'usage.
- `PROJECT_CONTEXT.md` : référence technique et organisationnelle pour le développement.

---

**Projet académique – ENSET Mohammedia**

**Module : Biométrie et Confiance Numérique**

**Version : V1 – Prototype expérimental**
