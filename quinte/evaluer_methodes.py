#!/usr/bin/env python3
"""Compare les méthodes de classement selon le protocole quinte/docs/protocole-methode.md.

Usage : python3 quinte/evaluer_methodes.py

Lit le registre (aucune cote), refait chaque jour d'évaluation avec les seules courses antérieures (apprentissage en
marche avant), puis applique la règle de décision du protocole. Écrit quinte/journal/evaluation-methodes.md et .csv.
"""
import collections
import csv
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import methodes as m  # noqa: E402

REGISTRE = os.path.join(HERE, "journal", "registre.csv")
RAPPORT = os.path.join(HERE, "journal", "evaluation-methodes.md")
SORTIE_CSV = os.path.join(HERE, "journal", "evaluation-methodes.csv")

DEBUT = "2026-11-11"                 # premier jour de l'apprentissage (notes actuelles)
SELECTION = ("2026-11-25", "2026-12-03")
CONFIRMATION = ("2026-12-04", "2026-12-13")
FIN = "2026-12-13"                   # le 14 décembre n'est pas complet au moment du calcul
TIRAGES = 4000

# Règle de décision (protocole)
ECART_PERTE_MINI = -0.010            # gain minimal de perte du vainqueur, sur la sélection
TOLERANCE_RAPPEL = -0.005            # recul toléré du rappel top 5

METHODES = collections.OrderedDict([
    ("A0", "production : poids actuels, note absente = 0,5, K = 4"),
    ("A1", "moyenne des seules notes présentes, K = 4"),
    ("A2", "notes centrées dans la course, poids actuels, K = 4"),
    ("A2K", "notes centrées, poids actuels, K appris"),
    ("A3", "notes centrées, poids appris (Plackett-Luce, β ≥ 0)"),
    ("A4", "A3 avec pénalité vers les poids actuels (λ = 1)"),
    ("A5K", "musique seule, K appris (référence)"),
    ("A6", "notes centrées, poids égaux (référence)"),
])


def _note(v):
    return None if v in ("", None) else float(v)


def charger(chemin=REGISTRE):
    """Courses utilisables : sans « sans données », toutes les places 1 à 5 renseignées, statuts connus.
    Les non-partants sont retirés : le classement porte sur les partants."""
    groupes = collections.defaultdict(list)
    with open(chemin, encoding="utf-8", newline="") as f:
        for x in csv.DictReader(f, delimiter=";"):
            if DEBUT <= x["date"] <= FIN:
                groupes[(x["date"], x["r"], x["c"])].append(x)
    courses = []
    for (date, r, c), rows in sorted(groupes.items()):
        if any(x["sans_donnees"] == "1" for x in rows) or any(not x["statut"] for x in rows):
            continue
        partants = [x for x in rows if x["statut"] != "NP"]
        places = {int(x["arrivee"]): i for i, x in enumerate(partants) if x["arrivee"].isdigit()}
        if not all(k in places for k in range(1, 6)):
            continue
        notes = [[_note(x["n_" + k]) for k in m.NOTES] for x in partants]
        courses.append({"date": date, "r": r, "c": c, "notes": notes,
                        "ordre": [places[k] for k in range(1, 6)]})
    return courses


def _mesures(scores, K, ordre, graine):
    """Mesures d'une course pour une méthode. scores : score par partant ; K : échelle des probabilités."""
    n = len(scores)
    p = m.softmax([K * s for s in scores], 1.0)
    gagnant = ordre[0]
    rang = sorted(range(n), key=lambda i: -scores[i])
    reel3, reel5 = set(ordre[:3]), set(ordre[:5])
    p3 = m.proba_top3(scores, scale=K, tirages=TIRAGES, graine=graine)
    brier = sum((p3[i] - (1.0 if i in reel3 else 0.0)) ** 2 for i in range(n)) / n
    return {
        "n": n,
        "nll": -math.log(max(p[gagnant], 1e-12)),
        "rec1": 1.0 if rang[0] == gagnant else 0.0,
        "rec3": len(set(rang[:3]) & reel3) / 3.0,
        "rec5": len(set(rang[:5]) & reel5) / 5.0,
        "box6": len(set(rang[:6]) & reel5),
        "box6_hasard": 5.0 * 6.0 / n,
        "brier3": brier,
        "p3": list(zip(p3, [1.0 if i in reel3 else 0.0 for i in range(n)])),
    }


def evaluer():
    courses = charger()
    jours = sorted({c["date"] for c in courses if SELECTION[0] <= c["date"] <= CONFIRMATION[1]})
    beta0 = [m.K_V1 * m.POIDS_V1[k] for k in m.NOTES]
    enregistrements = []
    graine = 0
    for jour in jours:
        train = [c for c in courses if DEBUT <= c["date"] < jour]
        test = [c for c in courses if c["date"] == jour]
        if not train or not test:
            continue
        # Apprentissage, uniquement sur les courses antérieures au jour
        lots_a2 = [(m.score_centre(c["notes"]), c["ordre"][0]) for c in train]
        lots_musique = [(m.score_musique(c["notes"]), c["ordre"][0]) for c in train]
        k_a2k = m.choisir_k(lots_a2)
        k_a5k = m.choisir_k(lots_musique)
        cours_beta = [(m.centrer(c["notes"]), c["ordre"]) for c in train]
        beta3 = m.ajuster_beta(cours_beta, beta0, lam=0.0)
        beta4 = m.ajuster_beta(cours_beta, beta0, lam=1.0)
        for c in test:
            rows = c["notes"]
            X = m.centrer(rows)
            scores = {
                "A0": (m.score_v1(rows), m.K_V1),
                "A1": (m.score_renorm(rows), m.K_V1),
                "A2": (m.score_centre(rows), m.K_V1),
                "A2K": (m.score_centre(rows), k_a2k),
                "A3": ([sum(b * x for b, x in zip(beta3, xi)) for xi in X], 1.0),
                "A4": ([sum(b * x for b, x in zip(beta4, xi)) for xi in X], 1.0),
                "A5K": (m.score_musique(rows), k_a5k),
                "A6": (m.score_centre(rows, m.poids_egaux()), m.K_V1),
            }
            for nom, (s, K) in scores.items():
                graine += 1
                mes = _mesures(s, K, c["ordre"], graine)
                mes.update({"date": jour, "course": "%s-%s" % (c["r"], c["c"]), "methode": nom, "K": K})
                enregistrements.append(mes)
    return enregistrements


def _moyenne(valeurs):
    return sum(valeurs) / len(valeurs) if valeurs else float("nan")


def _par_fenetre(enr, debut, fin, methode):
    return [e for e in enr if e["methode"] == methode and debut <= e["date"] <= fin]


def _ecart(enr, methode, cle, fenetre):
    """Écart moyen par course (méthode − A0) sur une fenêtre, et son erreur type calculée par jour."""
    valeurs = {}
    for e in enr:
        if fenetre[0] <= e["date"] <= fenetre[1] and e["methode"] in ("A0", methode):
            valeurs[(e["date"], e["course"], e["methode"])] = e[cle]
    par_jour = collections.defaultdict(list)
    for (jour, course, nom), v in valeurs.items():
        if nom == methode and (jour, course, "A0") in valeurs:
            par_jour[jour].append(v - valeurs[(jour, course, "A0")])
    if not par_jour:
        return float("nan"), float("nan")
    toutes = [x for v in par_jour.values() for x in v]
    moyenne = _moyenne(toutes)
    moyennes_jour = [_moyenne(v) for v in par_jour.values()]
    if len(moyennes_jour) > 1:
        var = sum((x - _moyenne(moyennes_jour)) ** 2 for x in moyennes_jour) / (len(moyennes_jour) - 1)
        erreur = math.sqrt(var / len(moyennes_jour))
    else:
        erreur = float("nan")
    return moyenne, erreur


def rapport(enr):
    lignes = []
    lignes.append("| Méthode | Description | Perte vainqueur sélection | Δ perte sélection | Δ rappel top 5 sélection "
                  "| Δ perte confirmation | Δ rappel top 5 confirmation |")
    lignes.append("|---|---|---|---|---|---|---|")
    resultats = {}
    for nom, desc in METHODES.items():
        perte_sel = _moyenne([e["nll"] for e in _par_fenetre(enr, *SELECTION, nom)])
        dperte_sel, e_sel = _ecart(enr, nom, "nll", SELECTION)
        drec_sel, _ = _ecart(enr, nom, "rec5", SELECTION)
        dperte_conf, e_conf = _ecart(enr, nom, "nll", CONFIRMATION)
        drec_conf, _ = _ecart(enr, nom, "rec5", CONFIRMATION)
        resultats[nom] = {"dperte_sel": dperte_sel, "drec_sel": drec_sel, "dperte_conf": dperte_conf,
                          "drec_conf": drec_conf, "erreur_sel": e_sel, "erreur_conf": e_conf}
        lignes.append("| %s | %s | %.3f | %+.3f (±%.3f) | %+.3f | %+.3f (±%.3f) | %+.3f |" % (
            nom, desc, perte_sel, dperte_sel, 1.96 * e_sel if e_sel == e_sel else float("nan"),
            drec_sel, dperte_conf, 1.96 * e_conf if e_conf == e_conf else float("nan"), drec_conf))
    # Règle de décision
    eligibles = [n for n in METHODES if n != "A0"
                 and resultats[n]["dperte_sel"] <= ECART_PERTE_MINI
                 and resultats[n]["drec_sel"] >= TOLERANCE_RAPPEL]
    retenu = min(eligibles, key=lambda n: resultats[n]["dperte_sel"]) if eligibles else None
    if retenu is None:
        decision = "Aucun candidat éligible sur la sélection : A0 reste en production."
    else:
        r = resultats[retenu]
        if r["dperte_conf"] <= 0 and r["drec_conf"] >= TOLERANCE_RAPPEL:
            decision = "%s adopté : confirmé sur la période de confirmation." % retenu
        else:
            decision = "%s éligible sur la sélection, non confirmé : A0 reste en production." % retenu
    return "\n".join(lignes), decision, resultats, retenu


def ecrire(enr, tableau, decision):
    with open(SORTIE_CSV, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["date", "methode", "K", "n", "perte_vainqueur", "rappel_top1", "rappel_top3", "rappel_top5",
                    "boite6_arrivees", "boite6_hasard", "brier_top3"])
        for e in enr:
            w.writerow([e["date"], e["methode"], "%.2f" % e["K"], e["n"], "%.6f" % e["nll"], e["rec1"],
                        "%.4f" % e["rec3"], "%.4f" % e["rec5"], e["box6"], "%.4f" % e["box6_hasard"],
                        "%.6f" % e["brier3"]])
    with open(RAPPORT, "w", encoding="utf-8") as f:
        f.write("# Évaluation des méthodes de classement\n\n")
        f.write("Protocole : quinte/docs/protocole-methode.md. Aucune cote n'est utilisée.\n\n")
        f.write("Sélection : %s au %s. Confirmation : %s au %s.\n\n" % (SELECTION + CONFIRMATION))
        f.write("Δ = méthode − A0 (négatif = mieux pour la perte ; positif = mieux pour le rappel). "
                "Entre parenthèses : intervalle à 95 % (par jour).\n\n")
        f.write(tableau + "\n\n")
        f.write("**Décision** : " + decision + "\n")


if __name__ == "__main__":
    enr = evaluer()
    tableau, decision, _, _ = rapport(enr)
    print(tableau)
    print()
    print("Décision :", decision)
    ecrire(enr, tableau, decision)
    print("écrit :", RAPPORT, SORTIE_CSV)
