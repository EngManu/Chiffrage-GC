"""Tests de non-regression de l'agent economiste TCE.

Usage : PYTHONPATH=src python3 -m pytest tests -q
    ou  PYTHONPATH=src python3 tests/test_agent.py
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "src"))

from agent_chiffrage import deliverables, ingest, pipeline  # noqa: E402
from agent_chiffrage.core import parse_nombre  # noqa: E402


class TestFormats(unittest.TestCase):
    def test_parse_nombre_tolerant(self):
        self.assertEqual(parse_nombre("1 250,50"), 1250.50)
        self.assertEqual(parse_nombre("52 500 \u20ac"), 52500.0)
        self.assertEqual(parse_nombre("1.5"), 1.5)
        self.assertIsNone(parse_nombre(""))
        self.assertIsNone(parse_nombre("-"))


class TestPipelineDossierExemple(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.resultat = pipeline.executer(RACINE, mode_llm="offline", verbeux=False)
        cls.par_ref = {(o.batiment, o.ref_cctp): o for o in cls.resultat.ouvrages}

    def test_decomposition_extrait_tous_les_articles(self):
        self.assertEqual(len(self.resultat.ouvrages), 57)
        for ref in ("1.1", "2.3", "4.3", "6.1", "10.6", "11.6", "13.3", "14.2"):
            self.assertIn(("A" if ref.split(".")[0] in
                           {"1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12"}
                           else "B", ref), self.par_ref)

    def test_unites_et_regles_de_mesurage_lues(self):
        cloison = self.par_ref[("A", "6.1")]
        self.assertEqual(cloison.unite, "m2")
        self.assertIn("98/48", cloison.designation)
        self.assertTrue(cloison.mode_mesurage)

    def test_rapprochement_bibliotheque(self):
        rapproches = [o for o in self.resultat.ouvrages if o.code_lib]
        self.assertEqual(len(rapproches), len(self.resultat.ouvrages))
        for o in rapproches:
            self.assertGreaterEqual(o.score_rapprochement, 0.45, o.id)

    def test_aucun_prix_sans_source(self):
        """Garde-fou n°2 : toute ligne chiffree porte un code bibliotheque et une source."""
        for o in self.resultat.ouvrages:
            if o.montant is not None:
                self.assertIsNotNone(o.code_lib, o.id)
                self.assertIsNotNone(o.debourse_sec, o.id)
                self.assertIsNotNone(o.source_prix, o.id)

    def test_aucune_quantite_inventee(self):
        """Garde-fou n°3 : toute quantite a une origine tracee et une trace non vide."""
        for o in self.resultat.ouvrages:
            if o.quantite is not None:
                self.assertIn(o.origine_quantite,
                              {"metre_plan", "projet", "forfait", "hypothese"}, o.id)
                self.assertTrue(o.trace_metre, o.id)

    def test_prix_non_documentes_sortent_en_a_valider(self):
        sous_station = self.par_ref[("B", "13.1")]
        droits = self.par_ref[("B", "13.2")]
        for o in (sous_station, droits):
            self.assertEqual(o.statut, "a_valider")
            self.assertIsNone(o.montant)
            self.assertTrue(o.fourchette)

    def test_total_egal_somme_des_lignes(self):
        total = sum(o.montant for o in self.resultat.ouvrages if o.montant)
        self.assertAlmostEqual(total, self.resultat.totaux["total_ht"], places=2)
        self.assertGreater(self.resultat.totaux["total_ht"], 0)

    def test_ratio_et_incertitude(self):
        self.assertIsNotNone(self.resultat.prix_m2)
        self.assertEqual(self.resultat.projet.incertitude_pct, 5.0)
        self.assertTrue(1000 <= self.resultat.prix_m2 <= 2600)

    def test_signalements_attendus(self):
        """Les pieges du dossier d'exemple doivent etre remontes."""
        codes = {a.code for a in self.resultat.alertes}
        for attendu in ("C01", "C02", "C06", "C09", "C13", "C17"):
            self.assertIn(attendu, codes)
        ecart_ite = [a for a in self.resultat.alertes if a.code == "C17"]
        self.assertIn("40", ecart_ite[0].message)

    def test_aucun_point_bloquant_sur_le_dossier_de_reference(self):
        self.assertEqual(len(self.resultat.alertes_par_gravite("bloquant")), 0)

    def test_livrables_generes(self):
        with tempfile.TemporaryDirectory() as tmp:
            chemins = deliverables.tout_ecrire(Path(tmp), self.resultat)
            for chemin in chemins:
                self.assertTrue(chemin.exists(), chemin)
                self.assertGreater(chemin.stat().st_size, 100, chemin)
            journal = json.loads((Path(tmp) / "journal_execution.json").read_text(encoding="utf-8"))
            self.assertEqual(len(journal["etapes"]), 7)
            self.assertIn("garde_fous", journal)


class TestGardeFousDonnees(unittest.TestCase):
    def test_bibliotheque_entierement_sourcee(self):
        biblio = ingest.charger_bibliotheque(
            RACINE / "data" / "bibliotheque" / "bibliotheque_prix.csv")
        for ligne in biblio:
            self.assertTrue(ligne.get("source"), ligne["code_ouvrage"])
            self.assertTrue(ligne.get("code_metreur"), ligne["code_ouvrage"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
