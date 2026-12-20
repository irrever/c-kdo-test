#!/usr/bin/env python3
"""Analyse d'une course Equidia (quinté) à partir d'une page enregistrée.

Usage :
    curl -sS -o course.html "https://www.equidia.fr/courses/AAAA-MM-JJ/R1/C1"
    python3 quinte/analyse_equidia.py course.html

Les cotes (cote_*, rapports, enjeux) ne sont jamais lues.
Sortie : tableau des notes, probabilités d'arrivée (Monte Carlo) et jeu conseillé.
"""
import itertools
import json
import math
import random
import re
import sys

import methodes

# Méthode en vigueur : voir methodes.py (version v2 : poids appris, sans cotes, bruits_ecuries exclu).
# POIDS = poids affichés (somme 1) ; SENSIBILITE = netteté des probabilités, softmax(SENSIBILITE × note).
# La version 1 (poids à la main, musique à 25 %) reste dans methodes.POIDS_V1, pour l'historique.
POIDS = methodes.POIDS_V2
SENSIBILITE = methodes.S_V2
SIMULATIONS = 200_000
SEED = 20261105

# Musique corrigée. Une course compte selon sa place, mais : une course de même discipline que celle du jour pèse
# deux fois plus qu'une autre ; un incident (T, A, R) n'est pas une mauvaise course ; un passé court est ramené vers
# le neutre (0,5). Dix courses au plus, les plus récentes d'abord.
PLACE_SCORE = {1: 1.0, 2: 0.8, 3: 0.6, 4: 0.45, 5: 0.3, 6: 0.2, 7: 0.12, 8: 0.08, 9: 0.05, 10: 0.03}
SCORE_INCIDENT = 0.4      # T, A, R
SCORE_DISQUALIFIE = 0.2   # D
DECROISSANCE = 0.85
COURSES_MUSIQUE = 10
MASSE_NEUTRE = 1.0        # poids du neutre quand le passé est court
FAMILLE_LETTRE = {"p": "plat", "h": "obstacle", "s": "obstacle", "c": "obstacle", "a": "trot", "m": "trot"}


def charger_etat(html_path):
    html = open(html_path, encoding="utf-8").read()
    m = re.search(r'<script id="serverApp-state" type="application/json">(.*?)</script>', html, re.S)
    if not m:
        raise SystemExit("Bloc serverApp-state introuvable : page non reconnue.")
    etat = json.loads(m.group(1))
    trouves = []

    def parcourir(o):
        if isinstance(o, dict):
            if "partants" in o and "distance" in o and "num_course_pmu" in o:
                trouves.append(o)
            for v in o.values():
                parcourir(v)
        elif isinstance(o, list):
            for v in o:
                parcourir(v)

    parcourir(etat)
    if not trouves:
        raise SystemExit("Aucune course avec partants dans la page.")
    return trouves[0]


def _famille(discipline):
    """Famille de la course : plat, obstacle, trot ou autre. Même règle que analyse_registre.famille."""
    d = (discipline or "").lower()
    if "plat" in d:
        return "plat"
    if "haie" in d or "steeple" in d or "cross" in d or "obstacle" in d:
        return "obstacle"
    if "attel" in d or "mont" in d or "trot" in d:
        return "trot"
    return "autre"


def score_musique(musique, famille=None):
    """Note 0..1 à partir de la musique, la plus récente d'abord. Les marqueurs d'année (25) sont ignorés.

    Une course de même famille que la course du jour compte pour 1, une autre pour 0,5. Un incident (T, A, R)
    compte pour 0,4 et un disqualifié (D) pour 0,2. Renvoie (note, nombre de courses retenues), ou (None, 0).
    """
    runs = [(val, disc) for year, val, disc in re.findall(r"\((\d\d)\)|(D|T|A|R|\d+)([a-z]?)", musique or "")
            if not year][:COURSES_MUSIQUE]
    if not runs:
        return None, 0
    somme = masse = 0.0
    for i, (val, disc) in enumerate(runs):
        if val.isdigit() and int(val) > 0:
            s = PLACE_SCORE.get(int(val), 0.0)
        elif val in ("T", "A", "R"):
            s = SCORE_INCIDENT
        elif val == "D":
            s = SCORE_DISQUALIFIE
        else:
            s = 0.0
        poids = DECROISSANCE ** i
        if famille is not None and FAMILLE_LETTRE.get(disc) != famille:
            poids *= 0.5
        somme += poids * s
        masse += poids
    return (somme + MASSE_NEUTRE * 0.5) / (masse + MASSE_NEUTRE), len(runs)


def valeur_note(partant, cle):
    v = (partant.get("interne_note_partant") or {}).get(cle)
    return None if v is None else float(v)


def ligne_partant(course, p):
    """Données du modèle pour un partant : musique et notes par critère, sans note globale. La note globale se calcule
    ensuite, sur l'ensemble des partants."""
    musique = (p.get("cheval") or {}).get("musique") or p.get("musique")
    m_score, nb = score_musique(musique, _famille(course.get("discipline")))
    composantes = {"musique": m_score}
    for cle in ["aptitudes", "forme_cheval", "chronos", "tandem", "conditions", "bruits_ecuries"]:
        composantes[cle] = valeur_note(p, cle)
    return {
        "numero": p["num_partant"],
        "nom": p["cheval"]["nom_cheval"],
        "driver": (p.get("monte") or {}).get("nom_monte"),
        "entraineur": (p.get("entraineur") or {}).get("nom_entraineur"),
        "musique": musique,
        "nb_courses_musique": nb,
        "score": None,
        "composantes": composantes,
        "manquants": [cle for cle in methodes.NOTES if composantes.get(cle) is None],
    }


def analyser(course, version=None):
    """Lignes du modèle, de la meilleure note à la moins bonne. version : « v1 » ou « v2 » (par défaut, la méthode
    courante). Une page déjà publiée se rend avec la version qui a calculé son pronostic, pour rester identique."""
    version = version or methodes.VERSION
    lignes = []
    for p in course["partants"]:
        if p.get("statut_part") == "NP":
            continue  # non-partant exclu (les disqualifiés à l'arrivée restent des partants)
        lignes.append(ligne_partant(course, p))
    # Calcul après la boucle. Version 2 : une note absente prend la moyenne des partants. Version 1 : elle compte 0,5.
    rows = [[l["composantes"].get(cle) for cle in methodes.NOTES] for l in lignes]
    notes = methodes.score_v1(rows) if version == "v1" else methodes.score_v2(rows)
    for l, note in zip(lignes, notes):
        l["score"] = note
    # Tri déterministe : d'abord par note, puis par numéro. Ainsi le résultat ne dépend pas de l'ordre de la page.
    lignes.sort(key=lambda x: (-x["score"], x["numero"]))
    return lignes


def lignes_figees(course, figes):
    """Lignes du pronostic figé : tous les partants du figement, avec la note et l'ordre du journal. Rien n'est
    recalculé. Un partant déclaré non-partant depuis reste dans la liste ; ses critères sont lus sur sa fiche."""
    par_numero = {p["num_partant"]: p for p in course["partants"]}
    lignes = []
    for c in figes:
        p = par_numero.get(c["numero"])
        if p is not None:
            l = ligne_partant(course, p)
        else:
            l = {"numero": c["numero"], "nom": c["nom"], "driver": None, "entraineur": None, "musique": None,
                 "nb_courses_musique": 0, "score": None, "composantes": {}, "manquants": list(methodes.NOTES)}
        l["score"] = c["score"]
        lignes.append(l)
    lignes.sort(key=lambda x: (-x["score"], x["numero"]))
    return lignes


def sans_donnees(lignes):
    """Vrai si le modèle ne connaît rien des partants : aucun n'a de musique ni de note. Les notes sont alors
    toutes neutres, et le classement ne dit rien (course de débutants, par exemple)."""
    return bool(lignes) and all(all(v is None for v in l["composantes"].values()) for l in lignes)


def simuler(lignes, n=SIMULATIONS, sensibilite=None):
    """Simule des ordres d'arrivée (Plackett-Luce) et renvoie les comptages utiles. sensibilite : netteté des
    probabilités de la version du pronostic (par défaut, la version courante)."""
    k = SENSIBILITE if sensibilite is None else sensibilite
    rng = random.Random(SEED)
    s0 = lignes[0]["score"]
    poids = [math.exp(k * (l["score"] - s0)) for l in lignes]
    nums = [l["numero"] for l in lignes]
    ordres = []
    for _ in range(n):
        restants = list(range(len(nums)))
        w = poids[:]
        ordre = []
        for _k in range(min(5, len(nums))):
            total = sum(w[i] for i in restants)
            r = rng.random() * total
            acc = 0.0
            for i in restants:
                acc += w[i]
                if acc >= r:
                    ordre.append(i)
                    restants.remove(i)
                    break
        ordres.append(tuple(nums[i] for i in ordre))
    return ordres


def probabilites(ordres, lignes):
    n = len(ordres)
    top3, top5, victoire = {}, {}, {}
    for o in ordres:
        victoire[o[0]] = victoire.get(o[0], 0) + 1
        for x in o[:3]:
            top3[x] = top3.get(x, 0) + 1
        for x in o[:5]:
            top5[x] = top5.get(x, 0) + 1
    p = lambda d, k: d.get(k, 0) / n
    return {
        "victoire": {l["numero"]: p(victoire, l["numero"]) for l in lignes},
        "top3": {l["numero"]: p(top3, l["numero"]) for l in lignes},
        "top5": {l["numero"]: p(top5, l["numero"]) for l in lignes},
    }


def jeux(ordres, lignes):
    """Probabilité de réussite de chaque jeu courant, à partir des simulations."""
    n = len(ordres)
    nums = [l["numero"] for l in lignes]
    res = {}

    def proba(fn):
        return sum(1 for o in ordres if fn(o)) / n

    # Simples
    res["Simple gagnant n°%d" % nums[0]] = proba(lambda o: o[0] == nums[0])
    res["Simple placé n°%d" % nums[0]] = proba(lambda o: nums[0] in o[:3])
    # Couplé
    a, b = nums[0], nums[1]
    res["Couplé gagnant ordre %d-%d" % (a, b)] = proba(lambda o: o[0] == a and o[1] == b)
    res["Couplé gagnant désordre %d-%d" % (a, b)] = proba(lambda o: {a, b} <= set(o[:2]))
    res["Couplé placé %d-%d (désordre)" % (a, b)] = proba(lambda o: {a, b} <= set(o[:3]))
    # Trio : 3 premiers désordre (box) et ordre
    for k in (4, 5):
        box = set(nums[:k])
        res["Trio désordre box %d (%s)" % (k, ",".join(str(x) for x in nums[:k]))] = proba(lambda o: set(o[:3]) <= box)
    res["Trio ordre %d-%d-%d" % tuple(nums[:3])] = proba(lambda o: o[:3] == tuple(nums[:3]))
    # Quarté (4 premiers) désordre
    for k in (5, 6):
        box = set(nums[:k])
        res["Quarté désordre box %d" % k] = proba(lambda o: set(o[:4]) <= box)
    # Quinté désordre
    for k in (5, 6, 7):
        box = set(nums[:k])
        res["Quinté désordre box %d" % k] = proba(lambda o: set(o[:5]) <= box)
    # Quinté ordre (ordre exact des 5 premiers du classement)
    res["Quinté ordre %s" % "-".join(str(x) for x in nums[:5])] = proba(lambda o: o[:5] == tuple(nums[:5]))
    return res


BUDGET_COMBINAISONS = 10  # nombre maximal de combinaisons pour la recommandation par type de pari
TAILLES_BOX = {
    # type : (nombre de rangs couverts, tailles de box testées)
    "Tiercé": (3, [3, 4, 5, 6]),
    "Quarté": (4, [4, 5, 6, 7]),
    "Quinté": (5, [5, 6, 7, 8, 9]),
}


def combinaisons_en_box(ordres, lignes):
    """Probabilité de chaque box de tiercé, quarté et quinté (désordre), avec le nombre de combinaisons.

    Un box de k chevaux gagne si les N premiers de l'arrivée sont tous dans les k chevaux choisis.
    Nombre de combinaisons = C(k, N).
    """
    from math import comb
    n = len(ordres)
    nums = [l["numero"] for l in lignes]
    resultats = {}
    for type_pari, (rangs, tailles) in TAILLES_BOX.items():
        liste = []
        for k in tailles:
            if k > len(nums):
                continue
            box = set(nums[:k])
            p = sum(1 for o in ordres if set(o[:rangs]) <= box) / n
            nb = comb(k, rangs)
            liste.append({"box": k, "chevaux": nums[:k], "combinaisons": nb,
                          "probabilite": p, "par_combinaison": p / nb})
        resultats[type_pari] = liste
    return resultats


def recommandation_par_type(combinaisons):
    """Pour chaque type de pari, la taille de box la plus probable dans le budget de combinaisons."""
    rec = {}
    for type_pari, liste in combinaisons.items():
        dans_budget = [b for b in liste if b["combinaisons"] <= BUDGET_COMBINAISONS]
        if dans_budget:
            rec[type_pari] = max(dans_budget, key=lambda b: b["probabilite"])
    return rec


def main(chemin):
    course = charger_etat(chemin)
    lignes = analyser(course)
    ordres = simuler(lignes)
    prob = probabilites(ordres, lignes)
    rep = jeux(ordres, lignes)

    rd = course.get("reunion", {}).get("hippodrome", {}).get("name")
    print("%s R%sC%s — %s — %s m — %s" % (
        rd, course["reunion"]["num_reunion"], course["num_course_pmu"],
        course.get("libcourt_prix_course"), course["distance"], course.get("discipline")))
    print("Partants déclarés : %d" % len(lignes))
    print()
    print("%-3s %-20s %-16s %-7s %-7s %-7s %-7s" % ("N°", "Cheval", "Driver", "Note", "1er%", "Top3%", "Top5%"))
    for l in lignes:
        n = l["numero"]
        print("%-3d %-20s %-16s %-7.3f %-7.1f %-7.1f %-7.1f" % (
            n, l["nom"][:20], (l["driver"] or "")[:16], l["score"],
            100 * prob["victoire"][n], 100 * prob["top3"][n], 100 * prob["top5"][n]))
    print()
    print("Probabilités des jeux (sur %d simulations) :" % SIMULATIONS)
    for k, v in sorted(rep.items(), key=lambda kv: -kv[1]):
        print("  %6.2f %%  %s" % (100 * v, k))
    print()
    ordre_probable = [l["numero"] for l in lignes[:5]]
    print("Ordre probable du quinté :", "-".join(str(x) for x in ordre_probable))
    return lignes, prob, rep


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])
