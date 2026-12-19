# Cohérence API, absence de fuite et latence — TEST gelé (T21.5)

Rapport agrégé généré avec une base SQLite temporaire isolée et des clés de
test en mémoire. Aucun pseudonyme, chemin d'image, gabarit ni score brut n'est
reproduit ici.

## Sonde API

- Sondes totales : `28` (/verify : `20`, /identify : `8`)
- Réponses 200 : `16`
- Erreurs d'acquisition comptées : `8` (FACE_DECODE_ERROR: 2, FACE_NONE: 1, FP_DECODE_ERROR: 2, FP_LOW_CONTRAST: 1, PROBE_MISSING: 2)
- Erreurs d'acquisition avec message générique attendu : `8/8`
- Requêtes en échec ayant créé une décision : `0`

## Cohérence API / hors ligne

- Requêtes réussies comparées au calcul hors ligne direct : `16`
- Requêtes cohérentes : `16/16`
- Écart absolu maximal sur les scores : `0.000000000` (tolérance `1e-05`)
- Paires de `scores_test.csv` recoupées : `4` ; écarts : `0` ; écart maximal : `0.000000000`
- Cohérence mono-modalité : `8` requêtes vérifiées, `0` écart(s)

## Absence de fuite

- Réponses scannées : `28`
- Littéraux interdits testés (identités, chemins, noms de fichiers) : `629`
- Violations détectées : `0`

## Latence

- Références synthétiques dupliquées non biométriques : `500` (graine `20261219`), références actives totales : `502`
- Sonde de référence : mono-modale visage (`face_only`) ; profil bimodal informatif mesuré une fois.
- `/verify` 1:1 — 20 mesures : médiane `0.610065 s`, p95 `0.645287 s`, max `0.650202 s` (limite `< 3.0 s` : OK)
- `/identify` 1:N — 5 mesures : médiane `0.693423 s`, p95 `0.711245 s`, max `0.711906 s` (limite `< 5.0 s` : OK)
- Profil bimodal informatif (hors cible, 1 mesure) : `/verify` `4.130004 s`, `/identify` `5.120989 s`
- Portée : TestClient ASGI en processus, serveur préchauffé, `ENV=test` avec `challenge_stub` ; hors réseau, TLS et défi crypto réel.

## Vérifications

- `freeze_intact` : OK
- `all_probes_expected_status` : OK
- `all_successful_probes_consistent` : OK
- `acquisition_codes_match_expected` : OK
- `acquisition_messages_are_mapped` : OK
- `failed_requests_created_no_decision` : OK
- `single_modality_consistent` : OK
- `scores_test_cross_check_passed` : OK
- `no_leak_detected` : OK
- `verify_latency_within_limit` : OK
- `identify_latency_within_limit` : OK

## Limites

- La latence mesure le chemin applicatif FastAPI/DB/modèles en processus (TestClient), hors réseau, TLS, proxy et vérification cryptographique réelle du défi (challenge_stub).
- La mesure de référence utilise une sonde mono-modale visage ; le profil bimodal (extraction visage + empreinte) est mesuré une fois à titre informatif et n'est pas soumis aux cibles, l'extraction d'empreinte du module M2 figé s'ajoutant au coût visage.
- Les 500 références de latence sont synthétiques et dupliquées, explicitement non biométriques : elles testent la mise à l'échelle du traitement et ne mesurent aucune performance d'identification réelle.
- La cohérence API/hors ligne porte sur les 4 échantillons TEST valides (2 sujets) ; elle ne vaut pas validation statistique.
- L'environnement isolé utilise une base SQLite temporaire et des clés générées en mémoire ; la base de production n'est pas sollicitée.
