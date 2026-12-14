# Évaluation des méthodes de classement

Protocole : quinte/docs/protocole-methode.md. Aucune cote n'est utilisée.

Sélection : 2026-11-25 au 2026-12-03. Confirmation : 2026-12-04 au 2026-12-13.

Δ = méthode − A0 (négatif = mieux pour la perte ; positif = mieux pour le rappel). Entre parenthèses : intervalle à 95 % (par jour).

| Méthode | Description | Perte vainqueur sélection | Δ perte sélection | Δ rappel top 5 sélection | Δ perte confirmation | Δ rappel top 5 confirmation |
|---|---|---|---|---|---|---|
| A0 | production : poids actuels, note absente = 0,5, K = 4 | 2.317 | +0.000 (±0.000) | +0.000 | +0.000 (±0.000) | +0.000 |
| A1 | moyenne des seules notes présentes, K = 4 | 2.303 | -0.014 (±0.024) | +0.000 | -0.034 (±0.032) | +0.000 |
| A2 | notes centrées dans la course, poids actuels, K = 4 | 2.316 | -0.002 (±0.001) | +0.003 | +0.001 (±0.002) | +0.005 |
| A2K | notes centrées, poids actuels, K appris | 2.317 | -0.001 (±0.012) | +0.003 | -0.004 (±0.022) | +0.005 |
| A3 | notes centrées, poids appris (Plackett-Luce, β ≥ 0) | 2.275 | -0.042 (±0.031) | -0.005 | -0.052 (±0.022) | +0.002 |
| A4 | A3 avec pénalité vers les poids actuels (λ = 1) | 2.277 | -0.041 (±0.029) | -0.005 | -0.052 (±0.022) | +0.002 |
| A5K | musique seule, K appris (référence) | 2.302 | -0.015 (±0.045) | -0.013 | -0.033 (±0.035) | -0.018 |
| A6 | notes centrées, poids égaux (référence) | 2.323 | +0.006 (±0.008) | -0.001 | +0.006 (±0.009) | +0.002 |

**Décision** : A3 adopté : confirmé sur la période de confirmation.
