# Protocole de comparaison des méthodes de classement

Rédigé le 14 décembre 2026, avant tout calcul de comparaison. Il fixe les données, les méthodes, les mesures et la
règle de décision. Il ne se modifie qu'en étant daté, avec la raison du changement.

## Données

- Registre `quinte/journal/registre.csv` : une ligne par cheval et par course, figée avant le départ (sept notes,
  score, place officielle, statut). **Aucune cote n'est utilisée**, ni pour apprendre, ni pour évaluer.
- Courses du 11 novembre au 13 décembre 2026. Les courses du 14 décembre sont exclues : elles ne sont pas toutes
  arrivées au moment du calcul.
- Exclues : les courses marquées « sans données » ; les courses sans cinq places officielles ; les non-partants (NP) :
  le classement porte sur les partants seulement.

## Méthodes comparées

- **A0 (production)** : note = somme des poids actuels × notes, une note absente compte 0,5 ; probabilités =
  softmax(4 × note).
- **A1** : moyenne pondérée des seules notes présentes (poids renormalisés) ; softmax(4 × note).
- **A2** : notes centrées dans chaque course (écart à la moyenne des partants qui ont la note ; une note absente
  compte 0) ; poids actuels ; softmax(4 × note).
- **A2K** : A2, mais K est choisi sur les courses d'apprentissage parmi 1, 2, 3, 4, 6, 8, 12.
- **A3** : A2, mais les poids β sont appris par vraisemblance de Plackett-Luce sur les trois premières places,
  avec β ≥ 0 et sans K (l'échelle est dans β).
- **A4** : A3 avec une pénalité λ = 1 vers 4 × poids actuels (vraisemblance − ½ λ ‖β − β₀‖²).
- **A5K** (référence) : musique seule, note absente = 0,5, K choisi comme en A2K.
- **A6** (référence) : A2 avec des poids égaux (1/7) ; softmax(4 × note).

## Apprentissage en marche avant

Pour chaque jour d'évaluation D, K et β sont appris sur les courses du 11 novembre à la veille de D, puis appliqués
aux courses de D. Aucune course de D ou postérieure n'entre dans l'apprentissage de D.

## Périodes

- Apprentissage initial : 11 au 24 novembre (aucune évaluation).
- **Sélection** : 25 novembre au 3 décembre. Sert à choisir un candidat.
- **Confirmation** : 4 au 13 décembre. Ne sert jamais à choisir ; elle vérifie le candidat choisi.

## Mesures

Sur chaque course d'évaluation :
- perte du vainqueur : −ln p(vainqueur), p étant la probabilité de la première place ;
- rappel top 3 et top 5 : part des trois (ou cinq) premiers arrivés que la méthode place dans ses trois (ou cinq)
  premiers ;
- boîte de 6 : nombre des cinq premiers arrivés figurant dans le top 6 de la méthode (hasard : 5 × 6 / n) ;
- Brier du top 3 : probabilités de top 3 estimées par 4 000 arrivées simulées (graine fixe).

Chaque mesure est moyennée sur les courses de la période. La référence du hasard est calculée, pas tirée.

## Règle de décision (fixée d'avance)

1. **Sélection** : un candidat est éligible si sa perte du vainqueur est inférieure d'au moins 0,010 à celle de A0,
   et si son rappel top 5 n'est pas inférieur de plus de 0,005 à celui de A0.
2. **Retenu** : le candidat éligible qui gagne le plus sur la sélection. Si aucun n'est éligible, A0 reste.
3. **Confirmation** : le candidat retenu est adopté seulement si, sur la confirmation, sa perte n'est pas supérieure à
   celle de A0 et si son rappel top 5 n'est pas inférieur de plus de 0,005 à celui de A0.
4. Sinon, A0 reste en production. Aucune autre variante n'est essayée sur ces mêmes données.

## Hors protocole

La boîte du quinté (le top 6 du modèle) et la suppression de la règle « à éviter » ne dépendent pas de ce test : elles
viennent de l'analyse du 14 décembre (la règle « à éviter » n'a aucun appui, voir le constat), et elles sont mesurées
ensuite, avec la même règle de confirmation, sur les quintés à venir.

## Amendement du 14 décembre 2026 (après l'évaluation)

Écrit après le calcul de la règle de décision, sur les mêmes fenêtres. Il ne change ni les méthodes comparées ni les périodes.

- La note `bruits_ecuries` est présente dans 18 courses d'évaluation seulement (8 en sélection, 10 en confirmation). Son
  poids appris, entre 1,6 et 2,5 selon les jours, repose sur une trentaine de courses et n'est pas identifiable.
- La version adoptée (`BETA_V2` dans `methodes.py`) fixe ce poids à 0 : c'est A3 sans `bruits_ecuries`.
- Évaluée après coup sur les mêmes fenêtres, cette variante donne une perte de −0,039 (sélection) et de −0,051
  (confirmation), contre −0,042 et −0,052 avec la note. Ce n'est pas une confirmation indépendante : la confirmation
  a déjà servi à décider. La vraie confirmation est l'apprentissage en marche avant à partir du 15 décembre (section 5
  du constat).
- Les coefficients de production sont appris sur les 1 792 courses du 11 novembre au 13 décembre : leurs chiffres sur
  ces courses sont en échantillon.

## Sécurité

- Un pronostic figé (page avant course, pronostic du soir) n'est jamais modifié.
- Chaque pronostic écrit après un changement porte la version de la méthode.
- Les essais restent hors production tant que la règle de décision n'est pas remplie.
