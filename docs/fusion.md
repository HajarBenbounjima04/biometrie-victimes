# Fusion et décision biométrique

Cette interface est destinée à être validée par M2 avant son intégration aux
endpoints `/verify` et `/identify`. Elle ne reçoit que des scores calculés par
les modules biométriques; elle ne traite ni image, ni embedding, ni gabarit.

Les seuils et bornes de fusion actuellement chargés sont provisoires. Les
résultats ci-dessous illustrent le contrat, pas des performances calibrées.
Après modification des fichiers de configuration, redémarrer le processus pour
recharger les paramètres.

## Formules de fusion

Pour chaque modalité `m`, le score est ramené à `[0, 1]` avec les bornes
provisoires chargées :

```text
s'_m = clip((s_m - min_m) / (max_m - min_m), 0, 1)
```

Les bornes courantes sont `[-1, 1]` pour le cosinus visage et `[0, 1]` pour le
score empreinte. Lorsque les deux scores sont disponibles :

```text
S = w_face * s'_face + w_fingerprint * s'_fingerprint
```

Les poids courants sont provisoirement `0.5` chacun. Si une modalité est
absente, le score normalisé de l'autre modalité est utilisé seul, sans
appliquer son poids. Si les deux sont absentes, la fonction lève `ValueError`.
Les valeurs hors bornes sont clippées avant la fusion; les valeurs non finies
sont rejetées.

## Vérification 1:1

Exemple d'appel :

```python
from app.decision.service import decide_verification

result = decide_verification(face=0.8, fingerprint=0.6)
payload = result.model_dump(mode="json")
```

Résultat JSON avec la configuration provisoire actuelle :

```json
{
  "zone": "ACCEPT",
  "fused_score": 0.75,
  "mode": "BOTH",
  "thresholds_version": "provisional-v1"
}
```

Le score visage `0.8` est normalisé à `0.9` sur `[-1, 1]`; le score empreinte
`0.6` reste `0.6` sur `[0, 1]`. Avec les poids provisoires `0.5/0.5`, le score
fusionné vaut `0.75`, égal au seuil haut provisoire.

## Zones de décision

Pour une comparaison bimodale, le seuil haut est `t_high`. En mode mono-modal,
il devient `min(1, t_high + single_modality_bump)`. Les zones sont définies
ainsi :

| Condition sur le score fusionné `S` | Zone |
| --- | --- |
| `S < t_low` | `REJECT` |
| `t_low <= S < seuil haut effectif` | `REVIEW` |
| `S >= seuil haut effectif` | `ACCEPT` |

`t_low` est inclus dans `REVIEW`; le seuil haut effectif est inclus dans
`ACCEPT`. Les seuils courants (`t_low=0.4`, `t_high=0.75`,
`single_modality_bump=0.1`) sont provisoires. En identification 1:N, les
résultats sont ordonnés par score décroissant, puis pseudonyme. Le premier
candidat est marqué ambigu si la marge entre les deux premiers scores est
strictement inférieure à `delta`; une revue manuelle est alors nécessaire.

## Identification 1:N

Exemple d'appel avec deux candidats suffisamment proches pour rendre le
meilleur résultat ambigu :

```python
from app.decision.service import decide_identification
from app.decision.types import CandidateScores

candidates = [
    CandidateScores(pseudonym="subject-a", fingerprint=0.80),
    CandidateScores(pseudonym="subject-b", fingerprint=0.77),
]
results = decide_identification(candidates, top_k=5)
payload = [candidate.model_dump(mode="json") for candidate in results]
```

Résultat JSON :

```json
[
  {
    "pseudonym": "subject-a",
    "fused_score": 0.8,
    "zone": "REVIEW",
    "rank": 1,
    "ambiguous": true
  },
  {
    "pseudonym": "subject-b",
    "fused_score": 0.77,
    "zone": "REVIEW",
    "rank": 2,
    "ambiguous": false
  }
]
```

Seul le candidat en tête est marqué ambigu lorsque la marge entre les deux
meilleurs scores est inférieure à `delta`; sa sortie doit être orientée vers
une revue manuelle. Les références révoquées doivent être exclues en amont par
le stockage. Les réponses ne contiennent que scores, pseudonymes, zones,
rangs, indicateur d'ambiguïté et version des seuils.

## Journalisation du chargement des seuils

M2/M4 peut injecter son hook d'audit au démarrage. Le service charge alors les
seuils, appelle le hook avec l'événement `THRESHOLDS_LOADED` et leur version,
puis réutilise cette configuration pour les appels suivants :

```python
from app.decision.service import initialize_decision_service

def audit_hook(event: str, details: dict[str, str]) -> None:
    # Adapter vers le système de journalisation fourni par M2/M4.
    ...

initialize_decision_service(audit_hook=audit_hook)
```

Le service ne se connecte pas directement à une base de données. Sans hook,
l'initialisation reste valide et charge les seuils normalement.

## Limites et sécurité

- Les bornes, poids et seuils sont provisoires; ils doivent être calibrés sur
  les données de développement puis remplacés en T18. Les exemples ne sont
  pas des mesures de performance.
- Le module consomme des scores uniquement; acquisition, embeddings,
  gabarits, chiffrement et stockage relèvent d'autres modules.
- Les références révoquées doivent être exclues en amont par le stockage.
- Les sorties 1:N contiennent le pseudonyme nécessaire au classement, mais
  aucune image ni donnée biométrique brute.
- L'intégrité des décisions s'appuie sur HMAC-SHA256 et une clé dédiée fournie
  par le gestionnaire de clés; aucune clé n'est stockée dans ce module.

## Vérification indépendante M4

Le relecteur M4 exécute les tests de fusion depuis le répertoire `backend`
(testeur différent de l'auteur) :

```powershell
python -m pytest tests/biometrics/fusion tests/decision -q
```

Cas attendus : normalisation min-max et clipping; fusion bimodale pondérée;
chacune des deux modalités seule; aucune modalité rejetée; bornes inclusives
des zones; classement stable et ambiguïté lorsque la marge est inférieure à
`delta`; intégrité HMAC vérifiée après signature et rejet d'un payload altéré.
