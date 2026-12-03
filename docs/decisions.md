# Journal des décisions d'équipe

| Date | Décision | Raison | Qui |
|---|---|---|---|
| J1 | Initialisation du socle (T01) | Mise en place de l'environnement | M1 |
| J1 | `main` protégée, tout passe par PR | Éviter les conflits | Toute l'équipe |
| 2026-12-03 | T03 : retenir provisoirement l'option B (SIFT + RANSAC) comme repli | L'option A exige au moins 12 minuties sur 80 % des empreintes réelles et une séparation sur 20 paires genuines / 20 imposteurs réelles. Dataset et métadonnées M4 indisponibles : ces critères ne sont pas démontrés. Sur contrôles synthétiques uniquement : minuties, 8/10 images au seuil (scores moyens genuine-control 1,0000 / impostor-control 0,0560, AUC 1,0000) ; SIFT (0,6800 / 0,0000, AUC 1,0000). Ces résultats valident l'exécution, pas la performance biométrique ni la supériorité de SIFT. Réviser après mesure sur le dataset réel. | M3 |
