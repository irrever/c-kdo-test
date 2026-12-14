#!/usr/bin/env python3
"""Constat réel sur les courses terminées du registre, et bilan de chaque journée.

Sur les mêmes courses, compare le hasard et notre analyse, avec la méthode en vigueur au moment de chaque calcul
(version v1 ou v2, colonne « version » du registre). Aucune cote n'est lue.
Mesures : perte du vainqueur (plus bas = mieux), taux de top 1 et de top 3. Les intervalles à 95 % viennent d'un
rééchantillonnage des courses.

Usage : python3 quinte/constat.py                    constat global (écrit quinte/journal/constat.md)
        python3 quinte/constat.py --jour AAAA-MM-JJ  bilan d'une journée (écrit quinte/journal/bilan-AAAA-MM-JJ.md)
        ... --rattraper                              relit d'abord les statuts des courses terminées
"""
import json
import math
import os
import random
import sys

import methodes

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import analyse_registre as ar  # noqa: E402
import registre  # noqa: E402

SORTIE = os.path.join(HERE, "journal", "constat.md")
TIRAGES = 2000  # rééchantillonnages pour les intervalles à 95 %
SEED = 20261109
CHANGEMENT_K = "2026-11-09T21:30"  # à partir de là, le registre porte K = 4 (8 avant)
FAMILLES = ("plat", "obstacle", "trot", "autre")
LIBELLES = {
    "hasard": "Hasard",
    "analyse": "Notre analyse",
}
COMPARAISONS = [
    ("Perte du vainqueur : notre analyse − hasard", "analyse", "hasard", 0, "perte"),
    ("Top 1 : notre analyse − hasard", "analyse", "hasard", 1, "pts"),
]


def _proba_modele(scores, K):
    """Probabilité de gagner selon le modèle : poids exp(K × note), normalisés. C'est le premier rang de la simulation."""
    m = max(scores.values())
    w = {n: math.exp(K * (s - m)) for n, s in scores.items()}
    t = sum(w.values())
    return {n: v / t for n, v in w.items()}


def _notre_analyse(c):
    """Notre analyse : la méthode de la version du calcul, recalculée sur les seules notes du registre (sans cotes).
    Avant la v2, le score enregistré intégrait encore les cotes jusqu'au 21 novembre : on ne le reprend pas."""
    if c["version"] == "v1":
        return _proba_v1(c)
    return _proba_modele(c["scores"], c["K"])


PROBABILITES = {
    "analyse": _notre_analyse,
}


def charger(lignes=None):
    """Courses terminées exploitables, avec les notes de leurs partants et leur vainqueur. Les non-partants sont
    retirés ; un cheval disqualifié qui a couru reste dans la course, sans rang. Renvoie (courses, écartées par motif)."""
    lignes = registre.lire() if lignes is None else lignes
    courses = []
    ecartees = {"statut non relevé": 0}
    sans_statut = []
    for c in ar.courses_arrivees(lignes, sans_statut=sans_statut):
        partants = c["partants"]
        gagnants = [p for p in partants if ar._nombre(p["arrivee"]) == 1]
        if len(gagnants) != 1:
            continue
        gagnant = gagnants[0]
        placés = {p["numero"] for p in partants if ar._nombre(p["arrivee"]) in (1.0, 2.0, 3.0)}
        version = methodes.version_de(c["tous"][0]["calcule_le"])
        courses.append({
            "cle": c["cle"], "calcule_le": c["tous"][0]["calcule_le"], "n": len(partants),
            "version": version, "K": methodes.sensibilite(version),
            "discipline": partants[0]["discipline"], "hippodrome": partants[0]["hippodrome"],
            "heure": partants[0]["heure"], "famille": ar.famille(partants[0]["discipline"]),
            "places": {p["numero"]: ar._nombre(p["arrivee"]) for p in partants if ar._nombre(p["arrivee"]) is not None},
            "scores": {p["numero"]: float(p["score"]) for p in partants},
            "notes": {p["numero"]: [ar._nombre(p.get("n_" + k)) for k in methodes.NOTES] for p in partants},
            # contrôle seulement : tous les partants tels qu'ils étaient au calcul, non-partants compris
            "scores_tous": {p["numero"]: float(p["score"]) for p in c["tous"]},
            "p_registre": {p["numero"]: ar._nombre(p.get("p_victoire")) for p in c["tous"]},
            "non_partants": set(c["non_partants"]),
            "gagnant": gagnant["numero"], "placés": placés,
        })
    ecartees["statut non relevé"] = len(sans_statut)
    return courses, ecartees


def evaluer(courses, cle):
    """Par course, pour une variante : (perte du vainqueur, top 1, top 3). Le hasard donne l'espérance : chaque
    cheval a une chance sur n d'être choisi."""
    sortie = []
    for c in courses:
        if cle == "hasard":
            n = c["n"]
            sortie.append((math.log(n), 1 / n, min(3, n) / n))
            continue
        p = PROBABILITES[cle](c)
        if p is None:
            sortie.append(None)
            continue
        ordre = sorted(p, key=lambda k: (-p[k], int(k)))
        pick = ordre[0]
        perte = -math.log(max(p[c["gagnant"]], 1e-9))
        top1 = 1.0 if pick == c["gagnant"] else 0.0
        top3 = 1.0 if c["gagnant"] in ordre[:3] else 0.0
        sortie.append((perte, top1, top3))
    return sortie


def moyennes(resultats):
    """Moyennes sur les courses calculées (None si une valeur manque)."""
    xs = [r for r in resultats if r is not None]
    if not xs:
        return None
    n = len(xs)
    m = [sum(r[k] for r in xs) / n if all(r[k] is not None for r in xs) else None for k in range(3)]
    return {"n": n, "perte": m[0], "top1": m[1], "top3": m[2]}


def _alignes(ra, rb):
    """Mêmes courses dans les deux listes : celles où les deux variantes sont calculées."""
    paires = [(x, y) for x, y in zip(ra, rb) if x is not None and y is not None]
    return [p[0] for p in paires], [p[1] for p in paires]


def _proba_v1(c):
    """La version 1 telle qu'elle était : poids d'origine et K = 4, recalculée sur les notes du registre."""
    numeros = list(c["scores"])
    notes = methodes.score_v1([c["notes"][n] for n in numeros], methodes.POIDS_V1)
    return dict(zip(numeros, methodes.softmax(notes, methodes.K_V1)))


def _mesures(p, c):
    """Perte du vainqueur, top 1, top 3 et rappel du top 5 d'une distribution p, sur la course c."""
    ordre = _ordre_de(p)
    g = c["gagnant"]
    reels = {n for n, r in c["places"].items() if r is not None and r <= 5}
    return (-math.log(max(p[g], 1e-9)), 1.0 if ordre[0] == g else 0.0, 1.0 if g in ordre[:3] else 0.0,
            len(reels & set(ordre[:5])) / max(len(reels), 1))


def bloc_versions(courses, rng):
    """Courses calculées en version 2 : la version 1 recalculée et la version 2 telle qu'elle a été calculée, sur les
    mêmes courses. Différences (v2 − v1) avec intervalle à 95 %, et critère fixé à l'avance (protocole)."""
    v2 = [c for c in courses if c["version"] == "v2"]
    L = ["", "## 5. Version 2 contre version 1, sur les mêmes courses", ""]
    if not v2:
        return L + ["Pas encore de course terminée calculée en version 2."]
    m1 = [_mesures(_proba_v1(c), c) for c in v2]
    m2 = [_mesures(_notre_analyse(c), c) for c in v2]
    L += ["Courses calculées en version 2 et terminées : %d." % len(v2), "",
          "| Mesure | Version 1 | Version 2 | Version 2 − version 1 [intervalle à 95 %] |",
          "|---|---:|---:|---:|"]
    for libelle, k, unite in (("Perte du vainqueur", 0, "perte"), ("Top 1", 1, "pts"), ("Top 3", 2, "pts"),
                              ("Rappel du top 5", 3, "pts")):
        moy1 = sum(x[k] for x in m1) / len(m1)
        moy2 = sum(x[k] for x in m2) / len(m2)
        d, lo, hi = intervalle(m2, m1, k, rng)
        cellule = _fr(moy1) if k == 0 else _fr(100 * moy1, 1) + " %"
        cellule2 = _fr(moy2) if k == 0 else _fr(100 * moy2, 1) + " %"
        L.append("| %s | %s | %s | %s [%s ; %s] |" % (libelle, cellule, cellule2, _ecart(d, unite),
                                                     _ecart(lo, unite), _ecart(hi, unite)))
    d_perte = intervalle(m2, m1, 0, rng)[0]
    d_top5 = intervalle(m2, m1, 3, rng)[0]
    L += ["", "Critère fixé à l'avance (quinte/docs/protocole-methode.md) : la perte doit baisser et le rappel du top 5 "
          "ne pas reculer de plus de 0,5 point. Ici : perte %s ; rappel du top 5 %s." % (
              "en baisse" if d_perte <= 0 else "en hausse",
              "sans recul notable" if d_top5 >= -0.005 else "en recul")]
    return L


def intervalle(a, b, k, rng):
    """Différence moyenne a − b sur la colonne k, avec son intervalle à 95 % (rééchantillonnage des courses)."""
    d = [x[k] - y[k] for x, y in zip(a, b)]
    n = len(d)
    tirages = sorted(sum(d[rng.randrange(n)] for _ in range(n)) / n for _ in range(TIRAGES))
    return sum(d) / n, tirages[int(0.025 * TIRAGES)], tirages[int(0.975 * TIRAGES) - 1]


def _fr(x, d=2, signe=False):
    return ar._fr(x, d, signe)


def _pourcent(x):
    return _fr(100 * x, 1, True) + " %"


def _ecart(x, unite):
    if unite == "perte":
        return _fr(x, 2, True)
    return _fr(100 * x, 1, True) + " pts"


def _ligne_tableau(nom, m):
    if not m:
        return "| %s | — | — | — |" % nom
    return "| %s | %s | %s | %s |" % (
        nom, _fr(m["perte"]) if m["perte"] is not None else "—", _fr(100 * m["top1"], 1) + " %",
        _fr(100 * m["top3"], 1) + " %")


def rapport(courses, ecartees):
    """Texte du constat global, en Markdown."""
    avec = list(courses)
    rng = random.Random(SEED)
    resultats = {k: evaluer(avec, k) for k in LIBELLES}
    ecarts = []  # contrôle sur tous les partants analysés, y compris ceux retirés avant le départ
    for c in courses:
        K = c["K"] if c["version"] == "v2" else (4.0 if c["calcule_le"] >= CHANGEMENT_K else 8.0)
        pm = _proba_modele(c["scores_tous"], K)
        ecarts += [abs(pm[n] - v) for n, v in c["p_registre"].items() if v is not None]
    L = ["# Constat réel : modèle et notre analyse", ""]
    L.append("Courses terminées exploitables : %d. Écartées : %s."
             % (len(courses), ", ".join("%s %d" % (motif, n) for motif, n in ecartees.items())))
    if ecarts:
        L.append("Contrôle : la probabilité du modèle reconstruite s'écarte de celle du registre de %s en moyenne "
                 "(%s au plus), à cause des simulations." % (_fr(sum(ecarts) / len(ecarts), 4), _fr(max(ecarts), 4)))
    L += ["", "## 1. Sur les %d courses terminées" % len(avec), "",
          "| Variante | Perte du vainqueur | Top 1 | Top 3 |",
          "|---|---:|---:|---:|"]
    for k in LIBELLES:
        L.append(_ligne_tableau(LIBELLES[k], moyennes(resultats[k])))
    if avec:
        L += ["", "## 2. Différences entre variantes, avec intervalle à 95 %", ""]
        for libelle, a, b, k, unite in COMPARAISONS:
            xa, xb = _alignes(resultats[a], resultats[b])
            if not xa:
                continue
            d, lo, hi = intervalle(xa, xb, k, rng)
            L.append("- %s : %s [intervalle %s ; %s]" % (libelle, _ecart(d, unite), _ecart(lo, unite), _ecart(hi, unite)))
        L += ["", "## 3. Perte du vainqueur par famille, sur les %d courses terminées" % len(avec), "",
              "| Famille | Courses | Hasard | Notre analyse |",
              "|---|---:|---:|---:|"]
        for f in FAMILLES:
            sous = [i for i, c in enumerate(avec) if c["famille"] == f]
            if not sous:
                continue
            cellules = []
            for k in LIBELLES:
                xs = [resultats[k][i][0] for i in sous if resultats[k][i] is not None]
                cellules.append(_fr(sum(xs) / len(xs)) if xs else "—")
            L.append("| %s | %d | %s |" % (f.capitalize(), len(sous), " | ".join(cellules)))
        L += ["", "## 4. Par version de la méthode", "",
              "| Version | Courses | Hasard : perte | Notre analyse : perte | Top 1 | Top 3 |",
              "|---|---:|---:|---:|---:|---:|"]
        for v in ("v1", "v2"):
            sous = [i for i, c in enumerate(avec) if c["version"] == v]
            if not sous:
                continue
            mh = moyennes([resultats["hasard"][i] for i in sous])
            ma = moyennes([resultats["analyse"][i] for i in sous])
            L.append("| %s | %d | %s | %s | %s | %s |" % (
                v, len(sous), _fr(mh["perte"]), _fr(ma["perte"]), _fr(100 * ma["top1"], 1) + " %",
                _fr(100 * ma["top3"], 1) + " %"))
    L += bloc_versions(avec, rng)
    L += ["", "## Réserves", "",
          "- « Notre analyse » est recalculée à partir des seules notes du registre, avec la méthode de chaque course (v1 avant le "
          "14 décembre 2026 à 16 h, heure de Paris ; v2 ensuite). Avant le 21 novembre, le score enregistré intégrait encore les cotes : il n'est pas repris."]
    return "\n".join(L) + "\n"


def _cle_course(c):
    return (int(c["cle"][1]), int(c["cle"][2]))


def _affiche_retenu(c, ordre):
    """Ce qui était affiché, sans les non-partants : ils ne courent pas, donc le pronostic ne les a pas en jeu."""
    return [n for n in ordre if n in c["scores"]]


def _evaluer_affiche(c, ordre):
    """Ce qui était affiché : le n° 1 publié, sans probabilité. Renvoie (None, top 1, top 3), comme evaluer.
    Les non-partants affichés sont retirés avant."""
    ordre = _affiche_retenu(c, ordre)
    if not ordre:
        return (None, 0.0, 0.0)
    pick = ordre[0]
    gagnant = c["gagnant"]
    return (None, 1.0 if pick == gagnant else 0.0, 1.0 if gagnant in ordre[:3] else 0.0)


def _ordre_de(p):
    """Numéros par probabilité décroissante (à égalité, le plus petit numéro d'abord)."""
    return sorted(p, key=lambda k: (-p[k], int(k)))


def _top(ordre, n=3, non_partants=frozenset()):
    """Les n premiers numéros ; un non-partant est marqué (NP)."""
    if not ordre:
        return "—"
    return "–".join(x + (" (NP)" if x in non_partants else "") for x in ordre[:n])


def _rang(ordre, numero):
    return str(ordre.index(numero) + 1) if numero in ordre else "hors pronostic"


def _analyse_affichee(c):
    """Notre analyse, recalculée sur les seuls partants qui ont couru, sans les cotes."""
    return _ordre_de(_notre_analyse(c))


def _analyse_au_calcul(c):
    """Notre analyse telle qu'elle était au calcul, avec les non-partants déclarés ensuite : contrôle seulement."""
    return _ordre_de(_proba_modele(c["scores_tous"], c["K"]))


def bilan_jour(date, entrees=None, quinte=None, lignes=None):
    """Bilan des courses terminées d'une journée : ce qui était affiché, et notre analyse recalculée sur les mêmes
    courses. entrees : les courses de la journée (journee.json).
    quinte : (r, c) du quinté du jour."""
    lignes = registre.lire() if lignes is None else lignes
    courses, ecartees = charger([x for x in lignes if x["date"] == date])
    affiche = {}
    for e in entrees or []:
        affiche[(int(e["r"]), int(e["c"]))] = [str(n) for n in (e.get("ordre") or [])]
    cq = (int(quinte[0]), int(quinte[1])) if quinte else None
    avec_affiche = [c for c in courses if affiche.get(_cle_course(c))]
    commun = list(avec_affiche)
    resultats = {
        "hasard": evaluer(commun, "hasard"),
        "affiche": [_evaluer_affiche(c, affiche[_cle_course(c)]) for c in commun],
        "analyse": evaluer(commun, "analyse"),
    }
    tous = [_evaluer_affiche(c, affiche[_cle_course(c)]) for c in avec_affiche]
    autre_que_affiche = sum(1 for c in commun
                            if _ordre_de(PROBABILITES["analyse"](c))[:1]
                            != _affiche_retenu(c, affiche[_cle_course(c)])[:1])
    raisons = ", ".join("%s %d" % (motif, n) for motif, n in ecartees.items()) or "aucune"
    L = ["# Bilan des courses du %s : ce qui était affiché, et notre analyse" % date, ""]
    L.append("Courses terminées exploitables : %d, dont %d avec un pronostic affiché. Écartées : %s."
             % (len(courses), len(commun), raisons))
    np_courses = [c for c in avec_affiche if set(affiche[_cle_course(c)][:5]) & c["non_partants"]]
    np_top3 = sum(1 for c in avec_affiche for n in affiche[_cle_course(c)][:3] if n in c["non_partants"])
    L.append("Pronostics affichés contenant un non-partant (déclaré après le calcul) : %d course(s) sur %d ; "
             "%d non-partant(s) parmi les trois premiers affichés." % (len(np_courses), len(avec_affiche), np_top3))
    L += ["", "## 1. Sur les %d courses avec pronostic affiché" % len(commun), "",
          "| Variante | Perte du vainqueur | Top 1 | Top 3 |",
          "|---|---:|---:|---:|"]
    L.append(_ligne_tableau("Hasard", moyennes(resultats["hasard"])))
    L.append(_ligne_tableau("Ce qui était affiché", moyennes(resultats["affiche"])))
    L.append(_ligne_tableau("Notre analyse", moyennes(resultats["analyse"])))
    L.append(_ligne_tableau("Ce qui était affiché, sur les %d courses avec pronostic" % len(avec_affiche),
                            moyennes(tous)))
    L += ["", "Notre analyse choisit un autre n° 1 que l'affiché dans %d course(s) sur %d."
          % (autre_que_affiche, len(commun))]
    L += ["", "## 2. Le quinté du jour", ""]
    course_q = next((c for c in courses if cq and _cle_course(c) == cq), None)
    if cq is None:
        L.append("Pas de quinté pour cette journée.")
    elif course_q is None or not course_q["places"]:
        L.append("Le quinté (R%dC%d) n'a pas encore d'arrivée enregistrée." % cq)
    else:
        arrivee = sorted(course_q["places"], key=lambda n: course_q["places"][n])
        aff = affiche.get(cq, [])
        retenu = _affiche_retenu(course_q, aff)
        analyse = _analyse_affichee(course_q)
        L.append("R%dC%d · %s · arrivée %s" % (cq[0], cq[1], course_q["hippodrome"], _top(arrivee, 5)))
        L.append("Affiché : %s. Parmi les partants affichés, dans les 5 premiers d'arrivée : %d sur %d." % (
            _top(aff, 5, course_q["non_partants"]), len(set(retenu[:5]) & set(arrivee[:5])), len(retenu[:5])))
        L.append("Notre analyse : %s (dans les 5 premiers : %d sur 5)." % (
            _top(analyse, 5), len(set(analyse[:5]) & set(arrivee[:5]))))
    L += ["", "## 3. Course par course", "",
          "| Course | Arrivée (3 premiers) | Affiché | Notre analyse | Vainqueur : rang affiché / analyse |",
          "|---|---|---|---|---|"]
    for c in sorted(courses, key=_cle_course):
        cle = _cle_course(c)
        arrivee = sorted(c["places"], key=lambda n: c["places"][n])
        aff = affiche.get(cle)
        analyse = _analyse_affichee(c)
        nom = "R%dC%d%s · %s %s" % (cle[0], cle[1], " (quinté)" if cle == cq else "", c["hippodrome"], c["heure"])
        L.append("| %s | %s | %s | %s | %s / %s |" % (
            nom, _top(arrivee), _top(aff, 3, c["non_partants"]) if aff else "—", _top(analyse),
            _rang(_affiche_retenu(c, aff), c["gagnant"]) if aff else "—", _rang(analyse, c["gagnant"])))
    L += ["", "## Contrôle", ""]
    hors_quinte = [c for c in avec_affiche if _cle_course(c) != cq]
    reproduites = sum(1 for c in hors_quinte if _analyse_au_calcul(c)[:5] == affiche[_cle_course(c)][:5])
    L.append("Notre analyse, recalculée à partir des notes enregistrées, reproduit le pronostic affiché sur %d course(s) "
             "sur %d (hors quinté)."
             % (reproduites, len(hors_quinte)))
    L += ["", "## Réserves", "",
          "- Notre analyse est recalculée ici à partir des notes du registre : c'est un contrôle, pas un "
          "pronostic en direct.",
          "- Les non-partants sont retirés des calculs et de l'ordre affiché. Un cheval disqualifié ou arrêté a couru : "
          "il reste dans les calculs, sans rang.",
          "- Une seule journée ne suffit pas à conclure : le constat global reste sur plusieurs jours."]
    return "\n".join(L) + "\n"


def _quinte_du_jour(date):
    """(r, c) du quinté du jour, d'après son journal, ou None."""
    import suivi
    chemin = suivi._fichier_pronostic(date)
    if not os.path.exists(chemin):
        return None
    with open(chemin, encoding="utf-8") as f:
        r, c = [int(x) for x in json.load(f)["course"].replace("R", "").split("C")]
    return (r, c)


def main(argv):
    if "--jour" in argv:
        date = argv[argv.index("--jour") + 1]
        import journee
        if "--rattraper" in argv:
            print("courses terminées relues pour %s : %d" % (date, journee.rattraper(date)))
        texte = bilan_jour(date, entrees=journee.charger(date), quinte=_quinte_du_jour(date))
        import essais
        import quintes
        texte += quintes.bloc_bilan(date) + essais.bloc_bilan(date)
        os.makedirs(os.path.join(HERE, "journal"), exist_ok=True)
        with open(os.path.join(HERE, "journal", "bilan-%s.md" % date), "w", encoding="utf-8") as f:
            f.write(texte)
        print(texte)
        return
    courses, ecartees = charger()
    texte = rapport(courses, ecartees)
    os.makedirs(os.path.dirname(SORTIE), exist_ok=True)
    with open(SORTIE, "w", encoding="utf-8") as f:
        f.write(texte)
    print(texte)


if __name__ == "__main__":
    main(sys.argv[1:])
