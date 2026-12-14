"""Tests de methodes.py : la méthode de production (version 2) et les outils d'apprentissage."""
import math
import random
import unittest

import methodes


def _courses(rng, n_courses, n_partants=8, manque=0.1):
    """Courses fictives : une liste par partant de sept notes, None quand la note manque."""
    return [[[None if rng.random() < manque else rng.random() for _ in methodes.NOTES] for _ in range(n_partants)]
            for _ in range(n_courses)]


class TestProductionV2(unittest.TestCase):
    def test_poids_affiches_et_bruits_exclus(self):
        self.assertAlmostEqual(sum(methodes.POIDS_V2.values()), 1.0, places=12)
        self.assertEqual(methodes.BETA_V2["bruits_ecuries"], 0.0)
        self.assertEqual(methodes.VERSION, "v2")

    def test_note_entre_zero_et_un(self):
        for rows in _courses(random.Random(1), 30):
            self.assertTrue(all(0.0 <= s <= 1.0 for s in methodes.score_v2(rows)))

    def test_probabilites_identiques_au_modele_centre(self):
        # la note v2 et le modèle centré β donnent les mêmes probabilités : la moyenne de course ne change rien
        for rows in _courses(random.Random(2), 30):
            p_v2 = methodes.softmax(methodes.score_v2(rows), methodes.S_V2)
            beta = [methodes.BETA_V2[k] for k in methodes.NOTES]
            lineaire = [sum(b * x for b, x in zip(beta, ligne)) for ligne in methodes.centrer(rows)]
            p_centre = methodes.softmax(lineaire, 1.0)
            self.assertLess(max(abs(a - b) for a, b in zip(p_v2, p_centre)), 1e-9)

    def test_sensibilite_de_la_version_deux(self):
        self.assertAlmostEqual(methodes.S_V2, sum(methodes.BETA_V2.values()), places=12)


class TestOutils(unittest.TestCase):
    def test_probabilites_du_top_3_somment_a_trois(self):
        p = methodes.proba_top3([0.1, 0.5, 0.9, 0.2, -0.3], scale=1.0, tirages=4000, graine=7)
        self.assertAlmostEqual(sum(p), 3.0, places=9)
        self.assertTrue(all(0.0 <= x <= 1.0 for x in p))
        self.assertGreater(p[2], p[4])  # le plus fort score est plus souvent dans les trois premiers

    def test_ajustement_retrouve_un_poids_connu(self):
        # arrivées simulées avec un seul vrai poids (sur la musique) : l'ajustement doit le retrouver
        rng = random.Random(3)
        cours = []
        for _ in range(600):
            X = [[rng.gauss(0, 1) for _ in methodes.NOTES] for _ in range(8)]
            s = [1.5 * x[0] - math.log(-math.log(rng.random())) for x in X]  # bruit de Gumbel
            ordre = sorted(range(8), key=lambda i: -s[i])
            cours.append((X, ordre[:3]))
        beta = methodes.ajuster_beta(cours, beta0=[0.0] * len(methodes.NOTES), iterations=300)
        self.assertAlmostEqual(beta[0], 1.5, delta=0.4)
        self.assertLess(max(abs(b) for b in beta[1:]), 0.3)
        self.assertTrue(all(b >= 0.0 for b in beta))


if __name__ == "__main__":
    unittest.main()


class TestVersionsDuPronostic(unittest.TestCase):
    """Une page déjà publiée se rend avec la version qui a calculé son pronostic."""

    def _course(self):
        import analyse_equidia as ae  # noqa: F401  (le module est chargé par les autres tests)
        notes = [{"aptitudes": 0.8, "chronos": 0.4}, {"aptitudes": 0.3, "forme_cheval": 0.9}, {}]
        return {"discipline": "Attelé", "partants": [
            {"num_partant": i + 1, "statut_part": "P", "cheval": {"nom_cheval": "C%d" % (i + 1)},
             "interne_note_partant": n} for i, n in enumerate(notes)]}

    def test_v1_suit_la_formule_de_production(self):
        import analyse_equidia as ae
        lignes = ae.analyser(self._course(), "v1")
        attendu = methodes.score_v1([[l["composantes"].get(c) for c in methodes.NOTES] for l in lignes])
        for l, s in zip(lignes, attendu):
            self.assertAlmostEqual(l["score"], s)

    def test_v2_par_defaut(self):
        import analyse_equidia as ae
        lignes = ae.analyser(self._course())
        attendu = methodes.score_v2([[l["composantes"].get(c) for c in methodes.NOTES] for l in lignes])
        for l, s in zip(lignes, attendu):
            self.assertAlmostEqual(l["score"], s)

    def test_version_du_pronostic_fige(self):
        import rapport
        self.assertEqual(rapport._version_du_pronostic(None), methodes.VERSION)
        figé_v1 = {"chevaux": [{"numero": 1}], "modele": {"sensibilite_K": 4.0}}
        self.assertEqual(rapport._version_du_pronostic(figé_v1), "v1")
        figé_v2 = {"chevaux": [{"numero": 1}], "modele": {"version": "v2"}}
        self.assertEqual(rapport._version_du_pronostic(figé_v2), "v2")

    def test_poids_de_chaque_version(self):
        self.assertEqual(methodes.poids_de("v1"), methodes.POIDS_V1)
        self.assertEqual(methodes.poids_de("v2"), methodes.POIDS_V2)
