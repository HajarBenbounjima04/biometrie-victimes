# T02 - Spike modèle visage (InsightFace)

Rapport généré par `eval/spikes/t02_spike_face.py` (résultats de l'exécution, non éditables).

- Python 3.12.7 - Linux x86_64
- insightface 2.1 - onnxruntime 1.32.0 - opencv 5.1.0.95 - numpy 2.4.6
- Modèle : buffalo_l (détection + ArcFace), CPU. Licence des poids : ❓ à vérifier (usage recherche) avant toute autre utilisation.
- Chargement du modèle : 1.1 s

| Image | Détection | Embedding | Visage (px) | Score détecteur | Temps (ms) |
|---|---|---|---|---|---|
| Alexandra-Vodjanikova_1.jpg | ok | 512-d | 105x134 | 0.85 | 256 |
| Alexandra-Vodjanikova_2.jpg | ok | 512-d | 104x135 | 0.85 | 259 |
| Carlos-Moya_1.jpg | ok | 512-d | 115x146 | 0.79 | 236 |
| Carlos-Moya_2.jpg | ok | 512-d | 99x131 | 0.84 | 264 |
| Greg-Rusedski_1.jpg | ok (2 visages, plus grand retenu) | 512-d | 88x140 | 0.82 | 381 |
| Greg-Rusedski_2.jpg | ok | 512-d | 90x142 | 0.84 | 237 |
| Queen-Latifah_1.jpg | ok (2 visages, plus grand retenu) | 512-d | 101x133 | 0.87 | 345 |
| Queen-Latifah_2.jpg | ok | 512-d | 107x138 | 0.85 | 256 |
| Steven-Seagal_1.jpg | ok | 512-d | 94x132 | 0.89 | 234 |
| Steven-Seagal_2.jpg | ok | 512-d | 95x136 | 0.88 | 238 |

Embeddings 512-d produits : **10/10** (seuil de réussite : 9).

Images contenant plusieurs visages (2) : Greg-Rusedski_1.jpg, Queen-Latifah_1.jpg. Le module T08 les rejette (règle « un seul visage », cahier IV.2) ; pour l'évaluation (T18/T21), la politique à adopter pour ces images LFW reste à décider et à documenter.

Similarité cosinus - genuines (n=5) : min 0.555 / moyenne 0.652 / max 0.712
Similarité cosinus - impostors (n=40) : min -0.094 / moyenne 0.015 / max 0.092

Ces chiffres portent sur très peu d'images : ils valident le fonctionnement, pas la performance (FAR/FRR/EER = T18/T21).

## Décision

**InsightFace retenu pour la V1.**
