# 2. Analyse juridique et éthique

> **Avertissement impératif :** aucune affirmation de ce chapitre ne déclare le prototype « conforme à la loi n° 09-08 ». Les éléments ci-dessous distinguent strictement :
> - **✅ Faits issus de sources officielles consultées** (textes/délibérations publiés sur `cndp.ma` et références citées),
> - **❓ Points à confirmer avec le conseil juridique / la CNDP**,
> - **Distinction nette** entre le prototype académique (jeux publics locaux `LFW` / `FVC Set B`) et un déploiement réel.

---

## 2.1 Cadre général : loi n° 09-08 et décret d'application

- **Loi n° 09-08** relative à la protection des personnes physiques à l'égard du traitement des données à caractère personnel, promulguée par le **Dahir n° 1-09-15 du 18 février 2009** (B.O. n° 5714 du 5 mars 2009, mentionné dans le cahier des charges et sur `cndp.ma`).
- **Décret d'application n° 2-09-165 du 21 mai 2009** (mentionné dans les délibérations de la CNDP).
- **Autorité de contrôle :** Commission Nationale de contrôle de la protection des Données à caractère Personnel (**CNDP**, <https://www.cndp.ma/>).
- **Convention 108 :** le Maroc a adhéré à la Convention 108 le 28 mai 2019 (mention dans la délibération D-120-2020 citée dans le cahier des charges).

## 2.2 Statut des données personnelles et biométriques (article 1er)

- **Donnée à caractère personnel (article 1er, loi n° 09-08)** : toute information de quelque nature qu'elle soit et indépendamment de son support (y compris le son et l'image) concernant une personne physique identifiée ou identifiable.
- **Données sensibles (article 1er, loi n° 09-08)** : la définition textuelle vise les données révélant l'origine raciale ou ethnique, les opinions politiques, les convictions religieuses ou philosophiques, l'appartenance syndicale, ou relatives à la santé (y compris les données génétiques).
- **Nuance importante sur la biométrie :** bien que les données biométriques ne figurent pas toutes littéralement dans l'énumération de l'article 1er, elles permettent l'identification unique d'une personne et font l'objet en pratique d'un **encadrement renforcé** par la CNDP.
- **Position prudente du projet :** les gabarits biométriques sont techniquement traités comme des **données à très haut risque** (chiffrement enveloppe, pseudonymisation, séparation strictement contrôlée).
- **❓ À confirmer avec le conseil juridique / la CNDP :** qualification exacte retenue par la CNDP pour un registre post-catastrophe combinant visage et empreinte.

## 2.3 Encadrement CNDP de la biométrie et de la reconnaissance faciale

| Texte officiel | Date | Objet vérifié | Portée / limite pour notre cas |
|---|---|---|---|
| **Délibération n° 478-2013** | 1er novembre 2013 | Conditions nécessaires à l'utilisation des dispositifs biométriques pour le **contrôle d'accès** (exclut le simple pointage ; réservé aux zones hautement sensibles si les alternatives ne suffisent pas). | Encadre le contrôle d'accès, **pas** directement l'identification de victimes. **❓ Applicabilité à confirmer avec la CNDP.** |
| **Délibération n° D-194-2019** | 30 août 2019 | Moratoire de 7 mois sur la **reconnaissance faciale** (à compter de septembre 2019) pour mener une consultation élargie face aux risques pour la vie privée. | Rappelle la sensibilité particulière de la modalité faciale au Maroc. |
| **Délibération n° D-97-2020** | 26 mars 2020 | Prolongation du moratoire sur la reconnaissance faciale (initialement jusqu'au 31 décembre 2020), avec examen au cas par cas de solutions utiles à la gestion de la crise sanitaire Covid-19 / état d'urgence sanitaire et réflexion vers un tiers de confiance national. | **❓ Statut actuel post-2020 et applicabilité exacte à un contexte de catastrophe naturelle à confirmer auprès de la CNDP.** |

## 2.4 Autorisation préalable (article 12)

- En vertu de l'**article 12** de la loi n° 09-08, certains traitements présentant des risques particuliers (notamment les données sensibles, génétiques ou dispositifs biométriques d'identification/contrôle d'accès selon la doctrine CNDP) sont soumis à une **autorisation préalable** de la CNDP (et non à une simple déclaration).
- **Conclusion prudente :** tout déploiement réel d'une plateforme biométrique d'identification nécessiterait le dépôt préalable d'une demande d'autorisation auprès de la CNDP. **Aucune autorisation n'existe pour ce prototype académique.**

## 2.5 Champ d'application, base légale en urgence et personnes décédées

- **Champ d'application (article 2, loi n° 09-08)** : couvre les traitements effectués par un responsable établi au Maroc ou recourant à des moyens situés au Maroc. Sont notamment exclus les besoins exclusivement personnels/domestiques et les traitements relevant de la défense nationale, de la sécurité intérieure/extérieure de l'État ou de législations particulières.
- **Consentement et exceptions (article 4, loi n° 09-08)** : le traitement exige en principe le consentement indubitable de la personne concernée, **sauf** exceptions légales prévues notamment pour :
  - le respect d'une obligation légale,
  - la **sauvegarde de l'intérêt vital** de la personne concernée (urgence où la personne est hors d'état de consentir),
  - l'exécution d'une **mission d'intérêt public** ou relevant de l'exercice de l'autorité publique.
- **Personnes décédées :** la loi n° 09-08 vise la protection des **personnes physiques** vivantes ; elle ne comporte pas de régime post-mortem détaillé comparable à d'autres législations. La CNDP a abordé la question des comptes numériques des défunts dans des échanges prospectifs avec des plateformes, mais l'identification médico-légale relève de cadres sectoriels (procédure pénale, état civil).
- **❓ À confirmer avec le conseil juridique / la CNDP :**
  - base légale exacte mobilisable en situation de catastrophe naturelle (intérêt vital vs mission d'intérêt public vs cadre légal spécifique),
  - régime applicable aux données biométriques de personnes décédées et droits des ayants droit.

## 2.6 Transferts internationaux (articles 43 et 44)

- **Article 43 (principe) :** interdit le transfert de données à caractère personnel vers un État étranger n'assurant pas un **niveau de protection suffisant** selon les critères validés par la CNDP.
- **Article 44 (dérogations) :** autorise certains transferts sous conditions strictes (consentement exprès, sauvegarde de la vie humaine, intérêt public important, ou autorisation/garanties contractuelles validées par la CNDP).
- **Dans le prototype V1 :** **aucun transfert hors de l'environnement local** n'est effectué (exécution locale/Docker Compose, `SQLite` locale, `DATA_DIR` local hors Git). Seul le téléchargement ponctuel des poids publics `buffalo_l` (`scripts/download_models.py`) sollicite Internet, sans envoi de données biométriques.

## 2.7 Prototype académique versus déploiement réel

| Dimension | Prototype académique (V1) | Déploiement réel (préalables indispensables) |
|---|---|---|
| Données | Jeux publics de recherche (`LFW`, `FVC Set B`) stockés localement (`DATA_DIR`), aucune victime réelle | Données réelles : base légale établie, information, autorisation préalable CNDP (art. 12) |
| Responsable de traitement | Équipe étudiante (encadrement ENSET) | Autorité publique compétente légalement mandatée |
| Conservation | Durées de démonstration (`RG-05` : brut 0 s, nonces 60 s / 5 min démo, réf. 30 j, logs 12 mois) | Durées fixées réglementairement et validées avec la CNDP |
| Hébergement | Poste local / Docker Compose | Hébergement qualifié, localisation et sous-traitance validées (art. 43–44) |
| Droits des personnes | Procédures documentées et endpoints cycle de vie (`F-20` à `F-23`) | Mise en œuvre effective (accès, rectification, opposition, voies de recours) |

## 2.8 Enjeux éthiques

- **Dignité des victimes et des familles :** l'identification post-catastrophe touche à la sphère la plus sensible ; le système reste un outil d'aide au tri, jamais un substitut aux autorités.
- **Conséquence grave d'une fausse identification (1:N) :** risque de remise erronée à une famille ou d'inhumation erronée → **validation humaine obligatoire (`RG-01`)**, affichage de zones et drapeau d'ambiguïté (`delta`).
- **Consentement impossible pour les personnes inconscientes :** impose une base légale claire et un contrôle institutionnel fort en déploiement réel.
- **Biais et équité :** l'absence de métadonnées démographiques dans le prototype **ne prouve pas** l'absence de biais (voir chapitre 6).
- **Risque de détournement de finalité (*function creep*) :** prévention par finalité unique documentée, séparation des rôles (`RBAC`), journalisation chaînée inaltérable et absence de stockage des images brutes.

## 2.9 Sources officielles consultées

- CNDP — portail officiel : <https://www.cndp.ma/>
- Loi n° 09-08 (Dahir n° 1-09-15 du 18 février 2009) et définitions (articles 1, 2, 4, 12, 43, 44) : références officielles consultées via `cndp.ma`.
- Délibération CNDP n° 478-2013 (1er novembre 2013) — contrôle d'accès biométrique.
- Délibération CNDP n° D-194-2019 (30 août 2019) — moratoire sur la reconnaissance faciale.
- Délibération CNDP n° D-97-2020 (26 mars 2020) — prolongation du moratoire et adaptations Covid-19.
- **Réserve de vérification :** les numéros exacts d'URL de PDF spécifiques sur `cndp.ma` étant servis via redirections, les textes intégraux doivent être annexés/revérifiés avant toute soumission institutionnelle.
