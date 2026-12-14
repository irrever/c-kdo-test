#!/usr/bin/env python3
"""Ajuste les poids de la méthode en vigueur (v2) sur le registre, et vérifie la convergence.

Usage : python3 quinte/ajuster_methode.py [AAAA-MM-JJ]   (dernier jour inclus ; 13 décembre 2026 par défaut)

Les poids appris sont recopiés dans quinte/methodes.py (BETA_V2). Le critère bruits_ecuries est exclu : présent chez
2,4 % des partants, son poids ne se mesure pas (protocole, amendement du 14 décembre 2026).
Aucune cote n'est lue.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import methodes as m  # noqa: E402
import evaluer_methodes as ev  # noqa: E402


def ajuster(fin=ev.FIN):
    cours = [c for c in ev.charger() if ev.DEBUT <= c["date"] <= fin]
    beta0 = [m.K_V1 * m.POIDS_V1[k] for k in m.NOTES]
    b = m.NOTES.index("bruits_ecuries")
    jeu = []
    for c in cours:
        X = m.centrer(c["notes"])
        X = [x[:b] + [0.0] + x[b + 1:] for x in X]
        jeu.append((X, c["ordre"]))
    beta = m.ajuster_beta(jeu, beta0, lam=0.0, iterations=3000)
    beta[b] = 0.0
    return cours, beta


if __name__ == "__main__":
    fin = sys.argv[1] if len(sys.argv) > 1 else ev.FIN
    cours, beta = ajuster(fin)
    print("courses :", len(cours), "| du", ev.DEBUT, "au", fin)
    for k, v in zip(m.NOTES, beta):
        print("  %-15s %.4f" % (k, v))
    print("somme des poids appris :", round(sum(beta), 4))
    print("BETA_V2 =", {k: round(v, 4) for k, v in zip(m.NOTES, beta)})
