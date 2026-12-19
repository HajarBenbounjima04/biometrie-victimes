# 8. Limites et perspectives (feuille de route V2 / V3)

---

## 8.1 Synthèse des limites du prototype V1

### Limites techniques
- **Contrôle qualité empreintes et latence :** le filtre `FP_LOW_CONTRAST` rejette `114/120` empreintes FVC Set B sur `test` (et `102/120` sur `dev` en T09.10) ; le profil bimodal mesuré à titre informatif atteint `4.130004 s` (`/verify`) et `5.120989 s` (`/identify`).
- **Absence de *liveness* / anti-spoofing :** aucune détection d'attaque de présentation physique n'est implémentée.
- **Sécurité opérationnelle simplifiée :** clés locales sur disque (`secrets/dev/`), `SQLite` mono-fichier, absence de mTLS/PKI X.509, `degraded = False` par défaut dans les jetons JWT, purge des données manuelle.
- **Scalabilité 1:N :** déchiffrement en mémoire et balayage linéaire de tous les gabarits actifs.
- **Image Docker standard :** le build léger n'inclut pas InsightFace/ONNX Runtime par défaut (option `--build-arg INSTALL_FACE=true`).

### Limites fonctionnelles et méthodologiques
- **Sujets chimériques (`LFW` + `FVC Set B`) :** l'indépendance artificielle entre modalités peut surestimer le gain potentiel de la fusion.
- **Très faible effectif TEST valide :** `4` échantillons (`2` sujets, `3` paires genuines, `3` paires imposteurs) — aucun intervalle de confiance bootstrap rapporté, identification 1:N indisponible sur TEST (`available: false`), zone `REVIEW` quasi vide (`1.0` ULP).
- **Conditions non représentatives d'une catastrophe :** images de presse/laboratoire sans lésions, poussière, humidité ni acquisitions post-mortem. `SOCOFing` absent localement.
- **Biais non évalués :** aucune métadonnée démographique réelle disponible (`absence_of_data_is_not_absence_of_bias: true`).

### Limites juridiques et organisationnelles
- **Aucune conformité réglementaire revendiquée :** prototype sans mandat d'autorité publique, sans autorisation préalable CNDP (art. 12), sans évaluation juridique tranchée sur l'urgence ou les personnes décédées.
- **Licence des poids InsightFace (`buffalo_l`) :** usage académique/recherche uniquement (`❓` à vérifier avant tout usage hors prototype).

---

## 8.2 Préalables obligatoires avant tout déploiement réel

1. **Mandat institutionnel** désignant le responsable de traitement (autorité compétente).
2. **Autorisation préalable de la CNDP** (art. 12 de la loi n° 09-08) et clarification juridique de la base légale en situation de catastrophe et du statut des personnes décédées.
3. **PIA complète** et audit de sécurité indépendant (pentest, revue cryptographique, tests de charge).
4. **Évaluation sur données réelles représentatives et dégradées** (avec cadre éthique/légal) et **audit des biais** par sous-groupes.
5. **Capteurs qualifiés, *liveness* actif/passif** et articulation obligatoire avec les procédures médico-légales de référence (ADN, odontologie, Interpol DVI).
6. **Hébergement qualifié** (localisation conforme aux articles 43–44), gestion matérielle des clés (HSM/Vault) et formation continue des opérateurs.

---

## 8.3 Feuille de route V2 et V3

| Version | Évolutions principales | Références cahier des charges | Objectif |
|---|---|---|---|
| **V2** (fiabilité & sécurité) | *Liveness* passive ; mini-PKI X.509 + mTLS ; activation réelle du mode dégradé (`POST /auth/biometric`) ; purge automatique ; migration `PostgreSQL` ; recalibration empreintes et optimisation d'extraction ; fusion par régression logistique ; tests `OWASP ZAP` et tests de charge ; alertes de volume interne ; jeux de données plus larges avec métadonnées explicites | `F-24`, `F-41`, `F-42`, `F-02b` | Fiabiliser la biométrie, compléter la chaîne de confiance et disposer d'une évaluation statistiquement robuste |
| **V3** (industrialisation) | Coffre de clés (Vault / HSM) et rotation automatisée ; gabarits biométriques révocables / indexation sécurisée 1:N ; 3e modalité (si pertinent hors inconscience) ; observabilité SIEM ; mode hors ligne résilient ; dossier réglementaire CNDP et PIA complète | `F-43`, `F-44` | Préparer un cadre industrialisable et auditable par des tiers |
