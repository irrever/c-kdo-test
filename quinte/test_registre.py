#!/usr/bin/env python3
"""Tests du registre, des analyses et de la journée, sans réseau : python3 quinte/test_registre.py"""
import math
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import registre  # noqa: E402
import analyse_registre as ar  # noqa: E402
import journee  # noqa: E402


def _partant(num, nom, musique, notes, poids, corde, statut="DP", place=None, cote=None):
    return {
        "num_partant": num, "statut_part": statut, "cheval": {"nom_cheval": nom}, "musique": musique,
        "monte": {"nom_monte": "J%d" % num}, "interne_note_partant": notes,
        "pds_calc_hand_partant": poids, "place_corde_partant": corde, "num_place_arrivee": place,
        "get_last_cote_off": {"rapp_evol": cote} if cote is not None else None,
    }


def _course(arrivee=False):
    def notes(aptitudes, forme):
        return {"aptitudes": aptitudes, "forme_cheval": forme, "chronos": 0.5, "tandem": 0.5,
                "conditions": 0.5, "bruits_ecuries": 0.5}
    partants = [
        _partant(1, "ALPHA", "1a2a3a", notes(0.8, 0.7), 58, 3, place=1 if arrivee else None, cote=4.0),
        _partant(2, "BETA", "5a0a2a", notes(0.4, 0.5), 56, 1, place=3 if arrivee else None, cote=6.0),
        _partant(3, "GAMMA", "0a0a9a", notes(0.5, 0.3), 60, 5, place=2 if arrivee else None, cote=9.0),
        _partant(4, "DELTA", "8a8a8a", notes(0.6, 0.6), 54, 2, statut="NP"),
    ]
    return {"discipline": "Plat", "distance": 1900, "heure_depart_course": "15:15",
            "reunion": {"hippodrome": {"name": "DEAUVILLE"}},
            "type_statut_course_id": "finished" if arrivee else "before", "partants": partants}


def _ligne(date, numero, arrivee, p_victoire, poids="", corde="", discipline="Plat", distance="1900", cote=""):
    ligne = {champ: "" for champ in registre.CHAMPS}
    ligne.update({"date": date, "r": "1", "c": "1", "discipline": discipline, "distance": distance,
                  "partants": "3", "numero": str(numero), "nom": "H%d" % numero,
                  "arrivee": "" if arrivee is None else str(arrivee), "p_victoire": str(p_victoire),
                  "p_top3": "0.5", "rang": str(numero),
                  "poids": str(poids) if poids != "" else "", "corde": str(corde) if corde != "" else "",
                  "cote": str(cote) if cote != "" else "", "statut": "DP"})
    return ligne


class TestRegistre(unittest.TestCase):
    def setUp(self):
        self.chemin = os.path.join(tempfile.mkdtemp(), "registre.csv")

    def test_lignes_de_course(self):
        c = _course()
        lignes, probs = journee._calcul(c)
        rows = registre.lignes_de_course("2026-11-07", 1, 3, c, lignes, probs,
                                         "2026-11-07T16:50:00")
        self.assertEqual(len(rows), 3)  # le non-partant est exclu
        par_numero = {r["numero"]: r for r in rows}
        self.assertEqual(par_numero[1]["poids"], 58)
        self.assertEqual(par_numero[2]["corde"], 1)
        self.assertNotEqual(par_numero[1]["n_aptitudes"], "")
        self.assertEqual(sorted(r["rang"] for r in rows), [1, 2, 3])

    def test_ajout_sans_doublon(self):
        c = _course()
        lignes, probs = journee._calcul(c)
        rows = registre.lignes_de_course("2026-11-07", 1, 3, c, lignes, probs, None, "t")
        self.assertEqual(registre.ajouter(rows, self.chemin), 3)
        self.assertEqual(registre.ajouter(rows, self.chemin), 0)
        self.assertEqual(len(registre.lire(self.chemin)), 3)

    def test_arrivees(self):
        c = _course()
        lignes, probs = journee._calcul(c)
        rows = registre.lignes_de_course("2026-11-07", 1, 3, c, lignes, probs, None, "t")
        registre.ajouter(rows, self.chemin)
        places = {1: 1, 2: 3, 3: 2}
        self.assertEqual(registre.mettre_a_jour_arrivees("2026-11-07", 1, 3, places, self.chemin), 3)
        self.assertEqual(registre.mettre_a_jour_arrivees("2026-11-07", 1, 3, places, self.chemin), 0)
        arrivees = {r["numero"]: r["arrivee"] for r in registre.lire(self.chemin)}
        self.assertEqual(arrivees, {"1": "1", "2": "3", "3": "2"})


class TestJournee(unittest.TestCase):
    def test_places_et_arrivee(self):
        c = _course(arrivee=True)
        self.assertEqual(journee._places(c), {1: 1, 2: 3, 3: 2})
        self.assertEqual(journee._arrivee(c), [1, 3, 2])
        self.assertEqual(journee._arrivee(_course()), [])


class TestCompletion(unittest.TestCase):
    def test_completer_garde_les_courses_existantes(self):
        import json
        dossier = tempfile.mkdtemp()
        avant = journee.JOURNAL
        journee.JOURNAL = dossier
        original = journee.analyser_journee
        try:
            with open(journee.fichier("2026-11-09"), "w", encoding="utf-8") as f:
                json.dump({"date": "2026-11-09",
                           "courses": [{"r": 1, "c": 1, "statut": "before", "ordre": [2, 1]}]}, f)

            def faux_analyser(date, ignorer=frozenset()):
                self.assertIn((1, 1), ignorer)  # la course déjà présente n'est pas recalculée
                return [{"r": 3, "c": 2, "statut": "before", "ordre": [5]}], []
            journee.analyser_journee = faux_analyser
            self.assertEqual(journee.completer("2026-11-09"), 1)
            courses = json.load(open(journee.fichier("2026-11-09"), encoding="utf-8"))["courses"]
            self.assertEqual([(x["r"], x["c"]) for x in courses], [(1, 1), (3, 2)])
            self.assertEqual(courses[0]["ordre"], [2, 1])
        finally:
            journee.analyser_journee = original
            journee.JOURNAL = avant


class TestAnalyse(unittest.TestCase):
    def _jeu(self):
        rows = []
        for jour in ["2026-11-01", "2026-11-02", "2026-11-03"]:
            rows += [_ligne(jour, 1, 1, 0.5, poids=58, corde=3),
                     _ligne(jour, 2, 2, 0.3, poids=56, corde=1),
                     _ligne(jour, 3, 3, 0.2, poids=60, corde=5)]
        return rows

    def test_modele_et_hasard(self):
        resultats = ar.modele(ar.courses_arrivees(self._jeu()))
        self.assertEqual(len(resultats), 3)
        self.assertAlmostEqual(ar.moyenne([r["perte"] for r in resultats]), -math.log(0.5), places=6)
        self.assertAlmostEqual(ar.moyenne([r["hasard"] for r in resultats]), math.log(3), places=6)
        self.assertTrue(all(r["favori"] for r in resultats))

    def test_correlation_poids(self):
        rs = ar.correlations(ar.courses_arrivees(self._jeu()), "poids")
        self.assertEqual(len(rs), 3)
        # poids 58 / 56 / 60 pour les places 1 / 2 / 3 : corrélation +0,5 dans chaque course
        self.assertAlmostEqual(rs[0]["r"], 0.5, places=6)

    def test_rapport_signale_petit_echantillon(self):
        texte = ar.rapport(self._jeu())
        self.assertIn("Courses avec arrivée connue : 3", texte)
        self.assertIn("Échantillon trop petit", texte)

    def test_rapport_sans_arrivee(self):
        self.assertIn("Rien à analyser", ar.rapport([_ligne("2026-11-08", 1, None, 0.5)]))

    def test_famille(self):
        self.assertEqual(ar.famille("Plat"), "plat")
        self.assertEqual(ar.famille("Steeple Chase"), "obstacle")
        self.assertEqual(ar.famille("Haies"), "obstacle")
        self.assertEqual(ar.famille("Attelé"), "trot")


class TestBlocsPage(unittest.TestCase):
    def test_pronostic_sans_cotes(self):
        import rapport
        course = {"reunion": {"date_reunion": "2026-11-08"}}
        self.assertEqual(rapport._libelle_pronostic(course, False, None), "Pronostic du soir")
        self.assertEqual(rapport._libelle_pronostic(course, False, "2026-11-07T21:00"), "Pronostic du soir")
        self.assertIn("Pronostic figé le jour même", rapport._libelle_pronostic(course, False, "2026-11-08T11:00"))
        final = {"fige_le": "2026-11-08T13:16:19", "ordre": [6, 8, 1], "noms": {6: "ALPHA", 8: "BETA", 1: "GAMMA"}}
        bloc = rapport._resume_final_html(final)
        self.assertIn("ALPHA", bloc)
        self.assertNotIn("cote", bloc.lower())
        self.assertEqual(rapport._resume_final_html(None), "")
        self.assertNotIn("cote", rapport.GABARIT.lower())  # le gabarit de la page ne parle plus de cotes


class TestFond(unittest.TestCase):
    def test_choix_du_fond(self):
        import rapport
        bouton = rapport._bouton_fond_html()
        self.assertIn("fond-bouton", bouton)
        self.assertIn("quinte-fond", bouton)

    def test_ajout_aux_pages_publiees(self):
        import rapport
        page = ("<!doctype html><html><head><title>Quinté</title>\n<style>\nbody{}\n</style></head><body><main>"
                "<section>Entête</section>\n<div class='onglets' role='tablist'></div>\n"
                "<div class=\"vue\" data-vue=\"analyse\"></div></main></body></html>")
        avec = rapport.ajouter_fond(page)
        self.assertEqual(avec.count("id='fond-bouton'"), 1)
        self.assertEqual(rapport.ajouter_fond(avec), avec)  # une seconde passe ne change rien
        retire = avec.replace("\n" + rapport.FOND_TETE, "", 1).replace(rapport.FOND_CSS, "", 1)
        retire = retire.replace("<div class='fond-ligne'>" + rapport._bouton_fond_html() + "</div>\n", "", 1)
        self.assertEqual(retire, page)  # le reste de la page est intact


class TestSansDonnees(unittest.TestCase):
    def test_detection(self):
        import analyse_equidia as ae
        vide = [{"composantes": {"musique": None, "aptitudes": None}}] * 2
        self.assertTrue(ae.sans_donnees(vide))
        self.assertFalse(ae.sans_donnees([{"composantes": {"musique": 0.8, "aptitudes": None}}] + vide))
        self.assertFalse(ae.sans_donnees([]))

    def test_entree_sans_pronostic(self):
        course = {"conditions_txt_course": "Pour poulains de 2 ans.", "partants": [
            {"num_partant": 1, "cheval": {"nom_cheval": "DUTCHMAN"}},
            {"num_partant": 9, "cheval": {"nom_cheval": "THE PYRENEES"}}]}
        entree = journee._sans_pronostic(course)
        self.assertTrue(entree["sans_donnees"])
        self.assertEqual((entree["ordre"], entree["top"]), ([], []))
        self.assertEqual(entree["conditions"], "Pour poulains de 2 ans.")
        self.assertNotIn("cotes", entree)

    def test_marquage_et_exclusion(self):
        import analyse_equidia as ae
        chemin = os.path.join(tempfile.mkdtemp(), "registre.csv")
        partants = [_partant(n, nom, "", {}, 58, n, place=n, cote=cote)
                    for n, nom, cote in [(1, "ALPHA", 16.0), (2, "BETA", 5.7), (3, "GAMMA", 9.0)]]
        c = {"discipline": "Plat", "distance": 1500, "heure_depart_course": "12:48",
             "reunion": {"hippodrome": {"name": "SAINT-CLOUD"}}, "type_statut_course_id": "finished",
             "partants": partants}
        lignes, probs = journee._calcul(c)
        self.assertTrue(ae.sans_donnees(lignes))
        for r in (1, 2):
            registre.ajouter(registre.lignes_de_course("2026-11-08", r, 1, c, lignes, probs,
                                                       "t"), chemin)
            registre.mettre_a_jour_arrivees("2026-11-08", r, 1, {1: 1, 2: 2, 3: 3}, chemin)
        registre.inscrire_statuts("2026-11-08", {(r, 1): {1: "DP", 2: "DP", 3: "DP"} for r in (1, 2)}, chemin)
        self.assertEqual(registre.marquer_sans_donnees("2026-11-08", 1, 1, chemin), 3)
        self.assertEqual(registre.marquer_sans_donnees("2026-11-08", 1, 1, chemin), 0)  # déjà marquée
        texte = ar.rapport(registre.lire(chemin))
        self.assertIn("Courses avec arrivée connue : 1", texte)
        self.assertIn("exclues : 1", texte)

class TestConstat(unittest.TestCase):
    def test_hasard_et_analyse_sur_une_course(self):
        import math
        import constat
        c = {"cle": ("2026-11-07", 1, 3), "n": 3, "version": "v2", "K": 4.0, "gagnant": "1",
             "scores": {"1": 0.9, "2": 0.5, "3": 0.1}, "places": {"1": 1, "2": 2, "3": 3}, "famille": "plat"}
        (perte_h, top1_h, top3_h), = constat.evaluer([c], "hasard")
        self.assertAlmostEqual(perte_h, math.log(3))
        self.assertAlmostEqual(top1_h, 1 / 3)
        (perte, top1, top3), = constat.evaluer([c], "analyse")
        self.assertEqual((top1, top3), (1.0, 1.0))  # le vainqueur a la plus forte note
        self.assertLess(perte, perte_h)

    def test_bloc_versions(self):
        import random
        import constat
        import methodes
        self.assertIn("Pas encore de course terminée calculée en version 2",
                      "\n".join(constat.bloc_versions([], random.Random(1))))
        notes = {"1": [0.9] * 7, "2": [0.5] * 7, "3": [0.1] * 7}
        scores = dict(zip(["1", "2", "3"], methodes.score_v2([notes[n] for n in ("1", "2", "3")])))
        c = {"cle": ("2026-12-15", 1, 3), "n": 3, "version": "v2", "K": methodes.S_V2, "gagnant": "1",
             "scores": scores, "notes": notes, "places": {"1": 1.0, "2": 2.0, "3": 3.0}, "famille": "plat"}
        bloc = "\n".join(constat.bloc_versions([c], random.Random(1)))
        self.assertIn("Courses calculées en version 2 et terminées : 1", bloc)
        self.assertIn("| Perte du vainqueur |", bloc)
        self.assertIn("| Rappel du top 5 |", bloc)

    def test_version_d_apres_l_horodatage(self):
        import methodes
        self.assertEqual(methodes.version_de("2026-12-14T14:45:00+01:00"), "v1")
        self.assertEqual(methodes.version_de("2026-12-14T23:00:00+01:00"), "v2")
        self.assertEqual(methodes.version_de("2026-11-07T16:50:00"), "v1")  # sans fuseau : avant la v2
        self.assertEqual(methodes.sensibilite("v1"), 4.0)
        self.assertEqual(methodes.sensibilite("v2"), methodes.S_V2)


def _ligne_bilan(numero, score, arrivee):
    """Une ligne du registre, pour le bilan d'une journée (sans aucune cote)."""
    ligne = {champ: "" for champ in registre.CHAMPS}
    ligne.update({"date": "2026-11-08", "r": "1", "c": "1", "discipline": "Plat", "distance": "1900",
                  "partants": "3", "numero": str(numero), "nom": "H%d" % numero, "hippodrome": "X", "heure": "13:00",
                  "calcule_le": "2026-11-08T23:07", "score": str(score), "rang": str(numero), "p_victoire": "0.5",
                  "arrivee": str(arrivee), "statut": "DP"})
    return ligne


class TestBilanJour(unittest.TestCase):
    def test_bilan_du_jour(self):
        import constat
        lignes = [_ligne_bilan(1, 0.9, 1), _ligne_bilan(2, 0.5, 2), _ligne_bilan(3, 0.2, 3)]
        texte = constat.bilan_jour("2026-11-08", entrees=[{"r": 1, "c": 1, "ordre": [1, 2, 3]}], lignes=lignes)
        self.assertIn("| Ce qui était affiché |", texte)
        self.assertIn("100,0 %", texte)  # le n° 1 affiché gagne
        self.assertIn("1 / 1", texte)  # le vainqueur est 1er à la fois dans l'affiché et dans le nouveau réglage


class TestEssaisEtQuintes(unittest.TestCase):
    def test_variantes_de_la_note(self):
        import essais
        ligne = {"n_musique": "0.5", "n_aptitudes": "", "n_forme_cheval": "0.5", "n_chronos": "0.0",
                 "n_tandem": "0.5", "n_conditions": "0.5", "n_bruits_ecuries": "0.5"}
        # production : aptitudes absentes comptent pour 0,5, chrono 0,0 reste 0,0
        # poids : musique 0,25 ; aptitudes 0,1875 ; forme 0,1875 ; chronos 0,15 ; tandem, conditions, bruits 0,075
        self.assertAlmostEqual(essais.score(ligne, "actuel"),
                               0.25 * 0.5 + 0.1875 * 0.5 + 0.1875 * 0.5 + 0.15 * 0.0 + 0.075 * 0.5 * 3)  # 0,425
        self.assertAlmostEqual(essais.score(ligne, "chrono_0_neutre"), 0.50)
        self.assertAlmostEqual(essais.score(ligne, "absents_retires"),
                               (0.25 * 0.5 + 0.1875 * 0.5 + 0.15 * 0.0 + 0.075 * 0.5 * 3) / (0.8125))
        self.assertAlmostEqual(essais.score(ligne, "les_deux"), 0.5)

    def test_mesure_d_un_quinte(self):
        import quintes
        scores = {"1": "0.9", "2": "0.8", "3": "0.7", "4": "0.6", "5": "0.5", "6": "0.4"}
        arrivees = {"2": "1", "1": "2", "4": "3", "6": "4", "5": "5", "3": "6"}
        cotes = {"1": "10", "2": "3", "3": "20", "4": "5", "5": "8", "6": "12"}
        lignes = []
        for numero in scores:
            l = {champ: "" for champ in registre.CHAMPS}
            l.update({"numero": numero, "score": scores[numero], "arrivee": arrivees[numero],
                      "cote_depart": cotes[numero], "hippodrome": "X"})
            lignes.append(l)
        m = quintes.mesure_course(lignes)
        self.assertEqual(m["rang_median_notre"], 4)  # arrivants classés 1, 2, 4, 5 et 6 chez nous
        self.assertNotIn("rang_median_marche", m)  # le marché ne compte plus dans la mesure
        self.assertEqual(m["couv"][5], 4)
        self.assertEqual(m["couv"][6], 5)
        self.assertEqual(m["boite_complete"], 6)


if __name__ == "__main__":
    unittest.main()
