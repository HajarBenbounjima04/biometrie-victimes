# 1. Cas d'usage et justification de la biométrie

> **Source interne :** adapté du `Document 3 – Justification du cas d'usage (identification de victimes).pdf` et du `Document 1 – Cahier des charges` (Parties I–II). Les mentions factuelles générales sur les catastrophes restent à rattacher à une source officielle en cas de soutenance formelle.

---

## 1.1 Contexte et problématique

Le Maroc est exposé à des risques sismiques et hydrologiques majeurs (par exemple le séisme d'Al Hoceima en 2004 et le séisme du Haut Atlas du 8 septembre 2023). Dans ce type d'événement :
- les zones touchées sont parfois isolées et les infrastructures endommagées ;
- les documents d'identité peuvent être détruits, perdus ou absents ;
- le nombre de personnes blessées, inconscientes ou décédées dépasse temporairement les capacités locales de traitement.

**Problématique :** comment faciliter rapidement le **pré-tri** et l'identification de victimes sans papiers et sans témoin immédiat, tout en limitant fortement le risque d'erreur d'identification et en protégeant l'accès à un registre extrêmement sensible ?

## 1.2 Reformulation du cas d'usage à deux niveaux

Pour répondre fidèlement à la fois au sujet du module (système d'accès biométrique) et au cas d'usage retenu, le prototype est structuré en deux niveaux :

- **Niveau (a) — Accès opérateur (1:1) :** les opérateurs habilités s'authentifient de manière forte (**Argon2id + TOTP + preuve cryptographique ECDSA P-256** ; l'authentification biométrique opérateur est prévue comme cible architecturale, avec mode alternatif non biométrique documenté).
- **Niveau (b) — Interrogation du registre (1:N expérimental et confirmation 1:1) :** une fois autorisé selon son rôle RBAC, l'opérateur soumet des acquisitions de visage et/ou d'empreinte ; la plateforme compare ces sondes à un registre pseudonymisé de références, fusionne les scores et propose des candidats classés.

**Positionnement honnête :** la plateforme est un **outil d'aide au tri et à la formulation d'hypothèses**. Elle ne remplace ni l'expertise médico-légale ni la décision des autorités compétentes. **Aucune identification n'est définitive sans validation humaine (`RG-01`).**

## 1.3 Acteurs concernés

| Acteur | Rôle / intérêt | Rôle RBAC V1 |
|---|---|---|
| Administrateur | Gouverne les comptes, statuts, clés publiques (pour `IDENTIFIER`), révocation/suppression des références | `ADMIN` |
| Enrôleur | Crée et met à jour les références biométriques pseudonymisées | `ENROLLER` |
| Identificateur | Soumet les acquisitions 1:1 / 1:N et valide ou rejette humainement chaque décision | `IDENTIFIER` |
| Auditeur / DPO | Consulte le journal d'audit en lecture seule et vérifie l'intégrité de la chaîne SHA-256 | `AUDITOR` |
| Victimes et familles | Personnes concernées, titulaires de droits (représentées hors prototype) | — |
| Autorités compétentes | Responsables légaux de traitement et d'identification officielle (hors prototype) | — |

## 1.4 Ressources protégées et sensibilité

| Ressource protégée | Sensibilité | Protection exigée |
|---|---|---|
| Descripteurs (gabarits) biométriques | Très élevée | Chiffrement AES-256-GCM (DEK/KEK), jamais retournés par l'API, accès indirect via matching |
| Table de correspondance (`identity_map`) | Très élevée | Séparée de la table biométrique, libellé chiffré via HKDF, jamais exposé sur `GET /subjects` |
| Dossiers sujets (`subjects`) | Élevée | Pseudonyme HMAC-SHA256 uniquement, contrôle RBAC |
| Résultats et décisions (`decisions`) | Élevée | Rôle `IDENTIFIER`, signature HMAC d'intégrité, validation humaine |
| Journaux d'audit (`audit_log`) | Élevée (intégrité) | Append-only, chaîne SHA-256, rôle `AUDITOR` en lecture seule |
| Clés et configuration (`secrets/`, `config/`) | Critique | Hors dépôt Git, montage `:ro` en Docker, empreintes SHA-256 figées (T21.1) |

## 1.5 Comparaison avec des alternatives non biométriques

| Solution | Avantages | Inconvénients / limites | Verdict de l'équipe |
|---|---|---|---|
| **ADN** | Très fiable (référence médico-légale) | Lent, coûteux, laboratoire et références familiales nécessaires | Référence de confirmation, **pas** outil de tri rapide |
| **Dentition** | Fiable et robuste dans le temps | Exige dossiers dentaires antérieurs et experts | Complément de confirmation médico-légale |
| **Documents / objets personnels** | Immédiat si présent | Souvent absents, détruits ou appartenant à un tiers | Première piste, **jamais** une preuve unique |
| **Reconnaissance visuelle par les proches** | Simple, sans matériel | Subjective, traumatisante, source d'erreurs, impossible sur visage dégradé | À éviter comme seule preuve |
| **Registres / listes de disparus** | Aucun capteur biométrique | Lent, recoupements manuels | Utile en soutien organisationnel |
| **Mot de passe + TOTP (accès opérateurs)** | Simple, mature, non biométrique | Partage ou vol de secrets possible | **Maintenu** comme alternative / socle d'authentification |

## 1.6 Justification de la biométrie et proportionnalité

La biométrie n'est **pas** présentée comme nécessaire en soi :
1. **Pour le registre de victimes :** elle apporte une capacité de **pré-tri rapide** lorsque les papiers manquent et que la reconnaissance visuelle est impossible ou trop risquée. Elle doit être **combinée** aux méthodes de référence (ADN, dentition, procédures médico-légales).
2. **Pour la multimodalité (visage + empreinte) :** les dégradations peuvent être complémentaires (visage blessé mais empreinte exploitable, ou inversement) ; la voix est écartée (personne potentiellement inconsciente) et l'iris exige un capteur dédié.
3. **Pour la proportionnalité :** minimisation stricte (images brutes jamais conservées après extraction), pseudonymisation systématique, limitation des rôles, **aucune décision automatique** (validation humaine obligatoire) et affichage de zones (`ACCEPT` / `REVIEW` / `REJECT`) plutôt qu'un verdict binaire « oui/non ».
