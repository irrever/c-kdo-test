# Méthode de classement des pronostics (version 2)

Ce document décrit la méthode qui calcule les pronostics du quinté publiés depuis le 15 décembre 2026. Le protocole de
comparaison et sa règle de décision sont dans [protocole-methode.md](protocole-methode.md) ; le code est dans
`methodes.py`.

L'application statique `index.html` / `engine.js` est une autre application, avec sa propre méthode à sept critères
(voir le README). Elle n'entre pas dans les pronostics publiés.

## Ce que fait la méthode

Pour chaque partant, la méthode combine sept notes, de 0 à 1. La musique est calculée ici ; les six autres sont des notes internes d'Equidia, reprises telles quelles :

| Note | Origine | Poids appris (affiché) |
|---|---|---|
| musique | calculée à partir de la musique du cheval : résultats récents, pondérés par la place et la famille de course | 61,6 % |
| aptitudes | note interne Equidia (`interne_note_partant`) | 2,1 % |
| forme_cheval | note interne Equidia | 0,0 % |
| chronos | note interne Equidia | 9,7 % |
| tandem | note interne Equidia | 7,1 % |
| conditions | note interne Equidia | 19,3 % |
| bruits_ecuries | note interne Equidia, exclue de la version 2 | 0 % |

- **Score** : moyenne des notes pondérée par les poids affichés. Une note absente prend la moyenne des partants de
  la course pour cette note.
- **Probabilité de gagner** : `softmax(S × score)`, avec `S = 4,6383` (somme des poids appris).
- **Boîte du quinté** : le top 6 du modèle. La presse est affichée pour information ; elle ne change ni la boîte ni
  l'ordre.
- **Cotes** : aucune cote n'est lue ni utilisée, à aucune étape.

Les coefficients appris (β) sont dans `methodes.py` (`BETA_V2`). Les poids affichés sont `β / S`.

## Historique

- **Version 1** (jusqu'au 14 décembre 2026, 16 h heure de Paris) : poids fixés à la main (musique 0,25, aptitudes 0,1875,
  forme 0,1875, chronos 0,15, tandem 0,075, conditions 0,075, bruits 0,075), note absente comptée 0,5,
  probabilités `softmax(4 × score)`. Les courses calculées avant le 21 novembre 2026 avaient encore un score qui
  intégrait les cotes ; cette part a été retirée le 21 novembre.
- **Version 2** (à partir du 14 décembre 2026, 16 h heure de Paris) : poids appris (voir ci-dessus), bruits d'écurie
  exclus.

Le registre ne porte pas de colonne de version. Une ligne est datée v2 si son horodatage `calcule_le` (avec fuseau)
est postérieur à `DEBUT_V2` (`methodes.py`). `methodes.version_de` et `methodes.sensibilite` appliquent cette règle.

## Comment la version 2 a été choisie

Le choix suit le protocole écrit avant toute comparation (voir `protocole-methode.md`) :

- Données : 1 792 courses terminées, du 11 novembre au 13 décembre 2026, avec les sept notes et les arrivées.
- Apprentissage en marche avant : chaque jour, les poids sont appris sur les seules courses antérieures.
- Sélection (441 courses, 25 novembre au 3 décembre) puis confirmation (562 courses, 4 au 13 décembre).

| Méthode | Δ perte, sélection | Δ perte, confirmation |
|---|---:|---:|
| A1 : notes présentes renormalisées | −0,014 (±0,024) | −0,034 (±0,032) |
| A2 : notes centrées, K = 4 | −0,002 (±0,001) | +0,001 (±0,002) |
| A2K : notes centrées, K appris | −0,001 (±0,012) | −0,004 (±0,022) |
| **A3 : notes centrées, poids appris** | **−0,042 (±0,031)** | **−0,052 (±0,022)** |
| A4 : A3 avec retour vers les poids à la main | −0,041 (±0,029) | −0,052 (±0,022) |
| A5K : musique seule, K appris | −0,015 (±0,045) | −0,033 (±0,035) |
| A6 : notes centrées, poids égaux | +0,006 (±0,008) | +0,006 (±0,009) |

Δ = perte du vainqueur de la méthode moins celle de la version 1 (A0), en moyenne par course ; entre parenthèses,
l'intervalle à 95 % par jour. Une baisse est une amélioration.

La règle fixée d'avance a retenu A3 sur la sélection, puis A3 a été confirmé sur la confirmation (perte en baisse,
rappel du top 5 sans recul). Sur les deux fenêtres, le rappel du top 5 ne change pas de plus de 0,5 point par rapport à la version 1, et le nombre
de chevaux du top 5 retrouvés dans la boîte de six ne change pas de plus de 0,01. Le gain est sur la qualité des
probabilités, pas sur la composition de la boîte.

### Amendement : bruits d'écurie exclus

La version adoptée est A3 sans la note `bruits_ecuries`. Cette note est présente dans 18 courses seulement
d'évaluation ; son poids appris (entre 1,6 et 2,5) repose sur une trentaine de courses et n'est pas identifiable. Ce
choix a été fait après la lecture des résultats, et il est daté dans le protocole. Évalué après coup sur les mêmes
fenêtres, sans la note : perte −0,039 (sélection) et −0,051 (confirmation), contre −0,042 et −0,052 avec la note.

## Limites à garder en tête

- **Échantillon** : 1 000 courses environ sur les fenêtres d'évaluation, des courses d'une même saison. L'écart de perte
  est de l'ordre de 0,04 à 0,05, avec des intervalles à 95 % de ± 0,02 à ± 0,03 par jour.
- **En échantillon** : les poids de la version 2 sont appris sur les mêmes courses que celles qui les mesurent. Les
  chiffres de la version 2 sur ces courses sont donc optimistes. La seule preuve hors échantillon est l'apprentissage
  en marche avant ci-dessus, puis le suivi à partir du 15 décembre.
- **Top 5 et boîte** : la méthode améliore la perte et les probabilités, pas la composition de la boîte de six.
- **Forme et aptitudes** : après apprentissage, la forme pèse 0 et les aptitudes 2 %. Ce sont des poids appris, à
  surveiller, pas des conclusions sur le cheval.

## Suivi à partir du 15 décembre

Le constat global (`python3 quinte/constat.py`) contient, dans sa section 5, la comparaison de la version 2 et de la
version 1 sur les mêmes courses terminées : version 1 recalculée à partir des notes du registre, version 2 telle
qu'elle a été calculée. Critère fixé d'avance : la perte doit baisser, et le rappel du top 5 ne doit pas reculer de
plus de 0,5 point. Une seule journée ne suffit pas à conclure.

Le bilan quotidien (`python3 quinte/constat.py --jour AAAA-MM-JJ`) donne, pour la journée, ce qui était affiché et
la méthode recalculée sur les mêmes courses.

## Où est le code

| Fichier | Rôle |
|---|---|
| `methodes.py` | Poids, versions, score v2, datation des versions, outils d'apprentissage |
| `analyse_equidia.py` | Pronostic d'une course : notes, scores, probabilités, simulations |
| `combine.py` | Boîte du quinté (top 6 du modèle) et information de la presse |
| `quinte_du_jour.py`, `suivi.py` | Pronostic du soir figé dans `journal/<date>.json`, avec sa version |
| `registre.py`, `journee.py` | Registre des partants, une ligne par cheval et par course, figé avant le départ |
| `constat.py` | Constat réel, bilan quotidien, comparaison des versions |
| `evaluer_methodes.py`, `ajuster_methode.py` | Protocole et apprentissage des poids (`journal/evaluation-methodes.*`) |
| `essais.py` | Variantes hors production, sur la référence v1 |

Retiré : `vigilance.py`, `candidats.py` et le suivi des cotes (`mouvement.py` ne fait plus qu'un message). Les colonnes de
cotes du registre (`cote`, `cote_depart`, `heure_cote`, `rapport_gagnant`, `rapport_place`) restent pour les anciennes
lignes et sont vides pour les nouvelles.

## Reproduire

```bash
cd quinte
python3 -m pytest -q                      # tests
python3 ajuster_methode.py                # apprentissage des poids sur le registre
python3 evaluer_methodes.py               # protocole : écrit journal/evaluation-methodes.md et .csv
python3 constat.py                        # constat global
python3 constat.py --jour 2026-12-14      # bilan d'une journée
```
