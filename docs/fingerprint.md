# Module d'empreintes — T09

## T09.10 — Mesures sur données réelles

**Statut au 2026-12-04 : bloqué — données et métadonnées indisponibles.**

`DATA_DIR` n'est pas configuré dans l'environnement. Le répertoire de données par défaut ne contient pas d'images d'empreintes et aucun `subjects.csv` de M4 n'y est disponible. L'absence du dataset et des métadonnées a été confirmée pour cette exécution.

Les contrôles T03 disponibles utilisent des données synthétiques et ne sont pas des mesures de performance biométrique. Ils ne sont donc pas reportés comme résultats T09.10. Aucun score ni temps d'extraction/comparaison sur données réelles n'a été calculé.

| Mesure prévue | Résultat |
|---|---|
| Paires genuines réelles | Non mesuré — dataset et règles de pairage indisponibles |
| Paires imposteurs réelles | Non mesuré — dataset et règles de pairage indisponibles |
| Score moyen genuin | Non mesuré |
| Score moyen imposteur | Non mesuré |
| Temps moyen d'extraction | Non mesuré |
| Temps moyen de comparaison | Non mesuré |

### À fournir pour reprendre l'évaluation

- Un dossier local `DATA_DIR` avec les images réelles autorisées pour cette évaluation.
- Les métadonnées de M4 indiquant les sujets, les partitions et les paires genuines/imposteurs, ainsi que les règles permettant de constituer au moins 20 paires de chaque type.
- La confirmation que les paires respectent le protocole de partition par identité du projet.

Une fois ces prérequis disponibles, exécuter le vrai pipeline T09 (`extract_template` puis `compare`) sur les 20 paires genuines et les 20 paires imposteurs. Consigner uniquement les agrégats de scores et de temps, sans identifiants, chemins ni images dans Git. Les chiffres synthétiques de T03 devront rester séparés des mesures réelles.

**Limitation :** T09.10 n'est pas validée par des résultats expérimentaux sur données réelles. Les mesures doivent être ajoutées après réception du dataset et des règles de pairage de M4.
