# Vérification 1:1, identification 1:N et validation humaine (T15)

Tous les endpoints exigent le rôle `IDENTIFIER`, un jeton valide et le défi cryptographique (T12).
Les images sont lues en mémoire (5 Mo max) et jamais écrites sur disque ; les réponses ne contiennent
que des pseudonymes, des scores, des zones et des rangs (jamais de gabarit).

Champs d'image : `face` et `fingerprint` (les alias `image` et `finger`, utilisés par le frontend, sont acceptés).

| Endpoint | Entrée (multipart / JSON) | Réponse |
|---|---|---|
| `POST /subjects` | `face` et/ou `fingerprint`, `label` optionnel | `pseudonym`, `modality`, `version`, `quality`, `templates` |
| `PUT /subjects/{pseudonym}` | `face` et/ou `fingerprint` | idem (nouvelle version par modalité fournie) |
| `POST /verify` | `pseudonym`, `face` et/ou `fingerprint` | `decision_id`, `zone`, `fused_score`, `mode`, `face_score`, `finger_score`, `thresholds_version` |
| `POST /identify` | `face` et/ou `fingerprint`, `top_k` (1–20, défaut 5) | `query_id`, `zone`, `candidates[]` : `decision_id`, `pseudonym`, `rank`, `zone`, `ambiguous`, `fused_score`, `face_score`, `finger_score` |
| `POST /decisions/{id}/validate` | JSON `{"decision": "CONFIRMED" \| "REJECTED", "comment": "..."}` (`outcome` accepté comme alias de `decision`) | `decision_id`, `outcome`, `status` |

En 1:N, **une décision signée est créée par candidat** (même `query_id`) : l'humain confirme ou rejette
chaque candidat séparément ; valider l'un ne modifie pas les autres.

## Fonctionnement
1. Extraction du gabarit de la sonde (`biometrics.face`, `biometrics.fingerprint`).
2. Déchiffrement **en mémoire** des gabarits actifs et scores par modalité (`services/matching.py`).
   Un gabarit stocké corrompu est ignoré (journalisé) sans bloquer la recherche.
3. Fusion et zones (`app.decision`, T14) : `ACCEPT` / `REVIEW` / `REJECT`. En 1:N, le meilleur candidat
   est « ambigu » si la marge avec le deuxième est inférieure à `delta` : la zone globale est alors `REVIEW`.
4. La décision est enregistrée avec une **signature HMAC** (clé dédiée). `validate` vérifie cette signature :
   une décision modifiée en base est refusée (409) et journalisée (`SIGNATURE_INVALID`, raison `decision_integrity`).
5. Seul un humain clôt une décision (`outcome`, `validated_by`, `validated_at`) ; une décision ne se valide qu'une fois.

## Erreurs
`422` `{"error":"acquisition_failed","code":...}` : image inexploitable (`FACE_*`, `FP_*`), `PROBE_MISSING`
(aucune image), `NO_COMPARABLE_TEMPLATE` (le sujet n'a pas de gabarit pour la modalité fournie).
`404` sujet inconnu ou révoqué ; `409` décision déjà validée ou altérée ; `403` rôle insuffisant.

## Limites
- Les seuils (`config/thresholds.json`) sont calibrés sur le faible jeu `dev`; les cibles effectives et la marge `delta` provisoire sont documentées dans `eval/results/threshold_calibration.json`. Ils ne sont pas validés pour la production et restent à geler en T21.1.
- Le 1:N compare la sonde à tous les gabarits actifs (balayage linéaire) : expérimental, adapté à une petite galerie.
- Le journal passe par `audit_port.record`, à brancher sur T11.

## Liste des sujets (page Admin)

`GET /subjects?limit=10&offset=0` (rôles ADMIN, ENROLLER, AUDITOR) renvoie
`{items: [{pseudonym, status, created_at}], total, limit, offset}`. `limit` est borné à 1–100.
Ni libellé d'identité ni gabarit n'est exposé ; les sujets effacés n'apparaissent pas.
