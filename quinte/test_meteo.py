"""Météo du quinté : une panne de l'API ne doit pas effacer la météo déjà relevée."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rapport  # noqa: E402

RELEVE = {"pluie_7j": 6.3, "pluie_48h": 2.7, "pluie_jour": 0.0, "vent_max": 14.6, "temp": 8.4,
          "terrain": "probablement bon"}


class TestMeteo(unittest.TestCase):
    def setUp(self):
        self.dossier = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dossier, True)
        self.fichier = os.path.join(self.dossier, "meteo.json")
        patch = mock.patch.object(rapport, "METEO_FICHIER", self.fichier)
        patch.start()
        self.addCleanup(patch.stop)

    def test_releve_reussi_est_enregistre(self):
        with mock.patch.object(rapport, "_meteo_course", return_value=RELEVE):
            texte = rapport._texte_meteo("Chantilly", "2026-12-14")
        self.assertIn("Température moyenne : 8.4 °C", texte)
        with open(self.fichier, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["2026-12-14|CHANTILLY"], texte)

    def test_panne_reprend_le_dernier_releve(self):
        with open(self.fichier, "w", encoding="utf-8") as f:
            json.dump({"2026-12-14|CHANTILLY": "Texte relevé avant la panne."}, f)
        with mock.patch.object(rapport, "_meteo_course", side_effect=rapport.MeteoIndisponible("quota")):
            self.assertEqual(rapport._texte_meteo("Chantilly", "2026-12-14"), "Texte relevé avant la panne.")

    def test_panne_sans_releve_affiche_indisponible(self):
        with mock.patch.object(rapport, "_meteo_course", side_effect=rapport.MeteoIndisponible("quota")):
            self.assertEqual(rapport._texte_meteo("Chantilly", "2026-12-14"), rapport.AUCUNE_METEO)

    def test_hippodrome_sans_coordonnees(self):
        with mock.patch.object(rapport, "_meteo_course", return_value=None):
            self.assertEqual(rapport._texte_meteo("Nulle part", "2026-12-14"), rapport.AUCUNE_METEO)
        self.assertFalse(os.path.exists(self.fichier))

    def test_erreur_http_leve_meteo_indisponible(self):
        with mock.patch("urllib.request.urlopen", side_effect=OSError("HTTP 429")):
            with self.assertRaises(rapport.MeteoIndisponible):
                rapport._meteo_course("Chantilly", "2026-12-14")


if __name__ == "__main__":
    unittest.main()
