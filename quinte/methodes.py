#!/usr/bin/env python3
"""Méthodes de classement des partants : la production et les candidats du protocole.

Une méthode reçoit les partants d'une course, chacun avec ses sept notes dans l'ordre NOTES (None si la note manque),
et renvoie un score par partant. La probabilité de la première place est softmax(K × score). Pour les méthodes
apprises, les poids β sont déjà à l'échelle : K vaut 1.

Aucune cote n'entre dans ce module. Protocole : quinte/docs/protocole-methode.md.
numpy n'est importé qu'à l'apprentissage et au tirage des arrivées, pour que la production reste légère.
"""
import math

NOTES = ("musique", "aptitudes", "forme_cheval", "chronos", "tandem", "conditions", "bruits_ecuries")

# Poids de la version 1 (en production jusqu'au 14 décembre 2026) : musique 25 %, les six notes Equidia 75 %.
POIDS_V1 = {
    "musique": 0.25,
    "aptitudes": 0.1875,
    "forme_cheval": 0.1875,
    "chronos": 0.15,
    "tandem": 0.075,
    "conditions": 0.075,
    "bruits_ecuries": 0.075,
}
K_V1 = 4.0          # netteté des probabilités de la version 1
NEUTRE = 0.5        # valeur d'une note absente dans la version 1


def _vecteur(poids):
    return [poids[k] for k in NOTES]


def centrer(rows):
    """Écart de chaque note à la moyenne des partants qui ont cette note, dans la course. Une note absente vaut 0.
    rows : une liste par partant, de sept valeurs (None si absente). Renvoie une liste de même forme."""
    moyennes = []
    for j in range(len(NOTES)):
        vals = [r[j] for r in rows if r[j] is not None]
        moyennes.append(sum(vals) / len(vals) if vals else None)
    sortie = []
    for r in rows:
        sortie.append([(r[j] - moyennes[j]) if (r[j] is not None and moyennes[j] is not None) else 0.0
                       for j in range(len(NOTES))])
    return sortie


def score_v1(rows, poids=POIDS_V1):
    """Version 1 (production) : somme pondérée, une note absente compte 0,5."""
    w = _vecteur(poids)
    return [sum(w[j] * (r[j] if r[j] is not None else NEUTRE) for j in range(len(NOTES))) for r in rows]


def score_renorm(rows, poids=POIDS_V1):
    """Moyenne pondérée des seules notes présentes : les poids sont renormalisés pour chaque cheval."""
    w = _vecteur(poids)
    sortie = []
    for r in rows:
        num = den = 0.0
        for j in range(len(NOTES)):
            if r[j] is not None:
                num += w[j] * r[j]
                den += w[j]
        sortie.append(num / den if den > 0 else NEUTRE)
    return sortie


def score_centre(rows, poids=POIDS_V1):
    """Notes centrées dans la course, poids donnés. Une note absente compte 0 (la moyenne de la course)."""
    w = _vecteur(poids)
    return [sum(w[j] * x[j] for j in range(len(NOTES))) for x in centrer(rows)]


def score_musique(rows):
    """Référence : la musique seule, une absence comptant 0,5."""
    return [r[0] if r[0] is not None else NEUTRE for r in rows]


def poids_egaux():
    return {k: 1.0 / len(NOTES) for k in NOTES}


def softmax(scores, K):
    m = max(scores)
    e = [math.exp(K * (s - m)) for s in scores]
    t = sum(e)
    return [x / t for x in e]


def perte_gagnant(lots, K):
    """Perte moyenne du vainqueur sur des courses. lots : liste de (scores, index du vainqueur)."""
    total = 0.0
    for scores, gagnant in lots:
        p = softmax(scores, K)[gagnant]
        total += -math.log(max(p, 1e-12))
    return total / len(lots)


def choisir_k(lots, grille=(1, 2, 3, 4, 6, 8, 12)):
    """K de la grille qui donne la plus faible perte du vainqueur sur les courses d'apprentissage."""
    return min(grille, key=lambda K: perte_gagnant(lots, K))


def _pad(cours):
    """cours : liste de (X, ordre), X = centrer(rows), ordre = indices des trois premiers. Matrices complétées."""
    import numpy as np
    n_courses = len(cours)
    nmax = max(len(X) for X, _ in cours)
    X = np.zeros((n_courses, nmax, len(NOTES)))
    M = np.zeros((n_courses, nmax), dtype=bool)
    O = np.zeros((n_courses, 3), dtype=int)
    for i, (x, o) in enumerate(cours):
        X[i, :len(x), :] = np.asarray(x, dtype=float)
        M[i, :len(x)] = True
        O[i, :] = o[:3]
    return X, M, O


def _vraisemblance(beta, X, M, O):
    """Log-vraisemblance Plackett-Luce des trois premières places, et son gradient par rapport à beta."""
    import numpy as np
    s = X @ beta
    ll = 0.0
    g = np.zeros(beta.shape)
    risque = M.copy()
    lignes = np.arange(X.shape[0])
    for t in range(3):
        sm = np.where(risque, s, -np.inf)
        mx = sm.max(axis=1, keepdims=True)
        e = np.where(risque, np.exp(sm - mx), 0.0)
        tot = e.sum(axis=1, keepdims=True)
        pi = e / tot
        lse = (mx + np.log(tot)).ravel()
        choisi = O[:, t]
        ll += float(np.sum(s[lignes, choisi] - lse))
        xbar = np.einsum("rn,rnk->rk", pi, X)
        g += np.sum(X[lignes, choisi, :] - xbar, axis=0)
        risque[lignes, choisi] = False
    return ll, g


def ajuster_beta(cours, beta0, lam=0.0, iterations=300):
    """Poids β ≥ 0 maximisant la vraisemblance Plackett-Luce des trois premières places, moins ½ λ ‖β − β0‖².
    Montée de gradient projetée avec retour arrière : la vraisemblance ne baisse jamais d'une itération à l'autre."""
    import numpy as np
    X, M, O = _pad(cours)
    b0 = np.asarray(beta0, dtype=float)

    def objectif(b):
        ll, g = _vraisemblance(b, X, M, O)
        ll -= 0.5 * lam * float(np.sum((b - b0) ** 2))
        return ll, g - lam * (b - b0)

    beta = b0.copy()
    ll, g = objectif(beta)
    eta = 1.0 / max(1.0, float(np.abs(g).max()))
    for _ in range(iterations):
        while True:
            nb = np.maximum(beta + eta * g, 0.0)
            nll, ng = objectif(nb)
            if nll >= ll or eta < 1e-14:
                break
            eta *= 0.5
        if nll < ll:
            break
        ecart = float(np.abs(nb - beta).max())
        beta, ll, g = nb, nll, ng
        eta *= 2.0
        if ecart < 1e-9:
            break
    return [float(x) for x in beta]


def proba_top3(scores, scale=1.0, tirages=4000, graine=0):
    """Probabilité que chaque partant finisse dans les trois premiers, par tirages de Plackett-Luce.
    Tirage de Gumbel : trier scores × scale + bruit de Gumbel donne un ordre d'arrivée Plackett-Luce."""
    import numpy as np
    rng = np.random.default_rng(graine)
    s = np.asarray(scores, dtype=float) * scale
    u = np.clip(rng.random((tirages, len(s))), 1e-12, 1 - 1e-12)
    cle = s[None, :] - np.log(-np.log(u))
    haut = np.argpartition(-cle, 2, axis=1)[:, :3]
    freq = np.zeros(len(s))
    for col in range(3):
        np.add.at(freq, haut[:, col], 1.0)
    return list(freq / tirages)


# ---------------------------------------------------------------------------------------------------------------------
# Méthode en vigueur (version v2), à partir de la course du 15 décembre 2026.
# Poids appris par Plackett-Luce sur les trois premières places, du 11 novembre au 13 décembre 2026 (quinte/
# ajuster_methode.py). Le critère bruits_ecuries est exclu : présent chez 2,4 % des partants, son poids ne se mesure
# pas. Décision et chiffres : quinte/docs/protocole-methode.md et quinte/journal/evaluation-methodes.md.
# ---------------------------------------------------------------------------------------------------------------------
VERSION = "v2"
BETA_V2 = {
    "musique": 2.8595,
    "aptitudes": 0.0995,
    "forme_cheval": 0.0001,
    "chronos": 0.4513,
    "tandem": 0.3315,
    "conditions": 0.8964,
    "bruits_ecuries": 0.0,
}
S_V2 = sum(BETA_V2.values())                     # sensibilité des probabilités : softmax(S × note)
POIDS_V2 = {k: v / S_V2 for k, v in BETA_V2.items()}   # poids affichés, somme 1


def poids_de(version):
    """Poids affichés de la version donnée (v1 ou v2)."""
    return POIDS_V2 if version == "v2" else POIDS_V1


def score_v2(rows):
    """Note de chaque partant, entre 0 et 1 : moyenne des notes pondérée par POIDS_V2.

    Une note absente prend la moyenne des partants de la course. Le classement et les probabilités
    softmax(S_V2 × note) sont ceux du modèle centré : la moyenne de la course ne change pas l'ordre.
    rows : une liste par partant, de sept valeurs dans l'ordre NOTES (None si absente)."""
    moyennes = []
    for j in range(len(NOTES)):
        vals = [r[j] for r in rows if r[j] is not None]
        moyennes.append(sum(vals) / len(vals) if vals else NEUTRE)
    w = [POIDS_V2[k] for k in NOTES]
    return [sum(w[j] * (r[j] if r[j] is not None else moyennes[j]) for j in range(len(NOTES))) for r in rows]


# Date de bascule : les lignes du registre calculées à partir de là portent la version 2 (heure de Paris).
DEBUT_V2 = "2026-12-14T16:00:00+01:00"


def version_de(calcule_le):
    """Version de la méthode qui a calculé une ligne du registre, d'après son horodatage (ISO, avec fuseau)."""
    import datetime as dt
    try:
        t = dt.datetime.fromisoformat(calcule_le)
    except (TypeError, ValueError):
        return "v1"
    if t.tzinfo is None:
        return "v1"  # horodatage sans fuseau : antérieur à la version 2
    return "v2" if t >= dt.datetime.fromisoformat(DEBUT_V2) else "v1"


def sensibilite(version):
    """Sensibilité K des probabilités de la version : K_V1 pour la v1, S_V2 pour la v2."""
    return S_V2 if version == "v2" else K_V1
