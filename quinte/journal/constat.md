# Constat réel : modèle et notre analyse

Courses terminées exploitables : 2104. Écartées : statut non relevé 15.
Contrôle : la probabilité du modèle reconstruite s'écarte de celle du registre de 0,0013 en moyenne (0,0055 au plus), à cause des simulations.

## 1. Sur les 2104 courses terminées

| Variante | Perte du vainqueur | Top 1 | Top 3 |
|---|---:|---:|---:|
| Hasard | 2,39 | 9,6 % | 28,8 % |
| Notre analyse | 2,29 | 20,1 % | 47,7 % |

## 2. Différences entre variantes, avec intervalle à 95 %

- Perte du vainqueur : notre analyse − hasard : -0,10 [intervalle -0,12 ; -0,09]
- Top 1 : notre analyse − hasard : +10,5 pts [intervalle +8,7 pts ; +12,1 pts]

## 3. Perte du vainqueur par famille, sur les 2104 courses terminées

| Famille | Courses | Hasard | Notre analyse |
|---|---:|---:|---:|
| Plat | 842 | 2,31 | 2,25 |
| Obstacle | 249 | 2,20 | 2,12 |
| Trot | 1013 | 2,51 | 2,37 |

## 4. Par version de la méthode

| Version | Courses | Hasard : perte | Notre analyse : perte | Top 1 | Top 3 |
|---|---:|---:|---:|---:|---:|
| v1 | 2062 | 2,39 | 2,29 | 20,1 % | 47,7 % |
| v2 | 42 | 2,46 | 2,29 | 19,0 % | 47,6 % |

## 5. Version 2 contre version 1, sur les mêmes courses

Courses calculées en version 2 et terminées : 42.

| Mesure | Version 1 | Version 2 | Version 2 − version 1 [intervalle à 95 %] |
|---|---:|---:|---:|
| Perte du vainqueur | 2,37 | 2,29 | -0,08 [-0,16 ; -0,01] |
| Top 1 | 21,4 % | 19,0 % | -2,4 pts [-7,1 pts ; +0,0 pts] |
| Top 3 | 42,9 % | 47,6 % | +4,8 pts [+0,0 pts ; +11,9 pts] |
| Rappel du top 5 | 53,8 % | 54,3 % | +0,5 pts [-2,4 pts ; +3,3 pts] |

Critère fixé à l'avance (quinte/docs/protocole-methode.md) : la perte doit baisser et le rappel du top 5 ne pas reculer de plus de 0,5 point. Ici : perte en baisse ; rappel du top 5 sans recul notable.

## Réserves

- « Notre analyse » est recalculée à partir des seules notes du registre, avec la méthode de chaque course (v1 avant le 14 décembre 2026 à 16 h, heure de Paris ; v2 ensuite). Avant le 21 novembre, le score enregistré intégrait encore les cotes : il n'est pas repris.
