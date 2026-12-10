# Fusion et décision biométrique

Cette interface est destinée à être validée par M2 avant son intégration aux
endpoints `/verify` et `/identify`. Elle ne reçoit que des scores calculés par
les modules biométriques; elle ne traite ni image, ni embedding, ni gabarit.

Les seuils et bornes de fusion actuellement chargés sont provisoires. Les
résultats ci-dessous illustrent le contrat, pas des performances calibrées.
Après modification des fichiers de configuration, redémarrer le processus pour
recharger les paramètres.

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
