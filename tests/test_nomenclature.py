"""Tests de la nomenclature de lots par defaut (0 a 17).

Usage : PYTHONPATH=src python3 -m pytest tests -q
        PYTHONPATH=src python3 -m pytest tests/test_nomenclature.py -q

Ce que l'on verifie ici :
  * l'attribution d'un lot par mots-cles (et le refus d'inventer : lot 99) ;
  * la detection d'un decoupage deja fourni par le dossier (CCTP, DPGF, projet.json) ;
  * l'application reelle sur un dossier sans aucun decoupage (data/demo_sans_lots) ;
  * la non-regression sur les dossiers qui ont leur propre decoupage (creche A1184).
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "src"))

from agent_chiffrage import decompose, ingest, nomenclature, pipeline  # noqa: E402
from agent_chiffrage.core import Ouvrage  # noqa: E402


def _ouvrage(ref="1.1", designation="", lot="", lot_libelle="", description="",
             mode_mesurage="") -> Ouvrage:
    return Ouvrage(id=f"A-{ref}", batiment="A", lot=lot, lot_libelle=lot_libelle,
                   ref_cctp=ref, designation=designation, unite="m2",
                   description=description, mode_mesurage=mode_mesurage)


class TestAttributionParMotsCles(unittest.TestCase):
    """La table de correspondance doit couvrir les 18 lots sans se tromper de voisin."""

    CAS = {
        "00": "Installation de chantier, cloture et signalisation",
        "01": "Voiles en beton arme banches",
        "04": "Charpente metallique sur mesure",
        "05": "Couverture bac acier",
        "06": "Isolation thermique par l exterieur sous enduit",
        "07": "Garde-corps metallique en acier",
        "08": "Fenetres PVC double vitrage",
        "09": "Cloisons BA13 98/48 sur ossature metallique",
        "10": "Portes interieures alveolaires",
        "11": "Carrelage gres cerame",
        "12": "Peinture murs et plafonds",
        "13": "Appareils sanitaires complets",
        "14": "Ascenseur 8 personnes",
        "15": "Points lumineux et prises",
        "16": "Reseau sprinkler et RIA",
        "17": "Voirie en enrobes",
        "99": "Reprise de l existant non identifiee",
    }

    def test_chaque_lot_de_la_nomenclature_est_atteignable(self):
        for attendu, designation in self.CAS.items():
            with self.subTest(designation=designation):
                self.assertEqual(nomenclature.lot_pour(designation), attendu)

    def test_la_nomenclature_couvre_bien_0_a_17(self):
        codes = set(nomenclature.NOMENCLATURE_DEFAUT)
        self.assertEqual(codes, {f"{i:02d}" for i in range(18)} | {"99"})

    def test_la_designation_fait_foi_sur_la_description(self):
        """« Voiles des facades conservees » reste du gros oeuvre, pas une facade."""
        self.assertEqual(
            nomenclature.lot_pour("Voiles en beton arme banches",
                                  "voiles sur les facades conservees et les pignons"), "01")

    def test_plafond_suspendu_reste_platrerie(self):
        self.assertEqual(nomenclature.lot_pour("Plafonds suspendus plaques de platre"), "09")

    def test_joint_sur_menuiserie_est_un_travail_de_facade(self):
        self.assertEqual(
            nomenclature.lot_pour("Joints d'etancheite sur menuiseries exterieures"), "06")

    def test_rien_ne_rattache_sort_en_99(self):
        self.assertEqual(nomenclature.lot_pour("Reprise de l existant non identifiee"), "99")
        self.assertEqual(nomenclature.lot_pour(""), "99")

    def test_libelle_retourne_le_libelle_du_lot(self):
        self.assertIn("ASCENSEUR", nomenclature.libelle("14"))
        self.assertIn("À RATTACHER", nomenclature.libelle("99"))


class TestDetectionDUndecoupageExistant(unittest.TestCase):
    def test_titres_de_lot_lus_dans_le_cctp(self):
        ouvrages = [_ouvrage("1.1", "Voiles", lot="02", lot_libelle="GROS OEUVRE"),
                    _ouvrage("2.1", "Cloisons", lot="06", lot_libelle="PLATRERIE")]
        self.assertTrue(nomenclature.a_un_decoupage(ouvrages))

    def test_colonne_lot_renseignee_dans_la_dpgf(self):
        class Ligne:
            lot = "02"
        self.assertTrue(nomenclature.a_un_decoupage([_ouvrage("1.1", "Voiles")], [Ligne()]))

    def test_decoupage_declare_dans_projet_json(self):
        class Projet:
            hypotheses = {"lots": ["01", "02"]}
        self.assertTrue(nomenclature.a_un_decoupage([_ouvrage("1.1", "Voiles")], [], Projet()))

    def test_dossier_muet_n_a_pas_de_decoupage(self):
        class Projet:
            hypotheses = {"seuil_confiance_validation": 0.75}
        self.assertFalse(nomenclature.a_un_decoupage(
            [_ouvrage("1.1", "Voiles"), _ouvrage("1.2", "Cloisons")], [], Projet()))

    def test_appliquer_ne_touche_pas_a_un_decoupage_existant(self):
        ouvrages = [_ouvrage("1.1", "Voiles", lot="02", lot_libelle="GROS OEUVRE"),
                    _ouvrage("1.2", "Peinture", lot="02", lot_libelle="GROS OEUVRE")]
        cadre = nomenclature.appliquer(ouvrages)
        self.assertFalse(cadre["applique"])
        self.assertEqual([o.lot for o in ouvrages], ["02", "02"])
        self.assertIn("découpage", cadre["motif"])


class TestDossierSansLots(unittest.TestCase):
    """Le dossier data/demo_sans_lots ne comporte aucun cadre de lots."""

    @classmethod
    def setUpClass(cls):
        cls.dossier = RACINE / "data" / "demo_sans_lots"
        cls.resultat = pipeline.executer(RACINE, dossier="demo_sans_lots",
                                         mode_llm="offline", verbeux=False)
        cls.cadre = cls.resultat.nomenclature

    def test_le_cctp_est_lu_sans_titre_de_lot(self):
        """Le parseur lit des articles numerotes meme sans « # LOT » ni « Article »."""
        projet = ingest.charger_projet(self.dossier / "projet.json")
        cctp = ingest.decouvrir_cctp(self.dossier, projet)
        _, (chemin, texte) = list(cctp.items())[0]
        ouvrages = decompose.parser_cctp(texte, "A", chemin.name)
        self.assertEqual(len(ouvrages), 22)
        self.assertTrue(all(not o.lot for o in ouvrages))

    def test_la_nomenclature_est_appliquee(self):
        self.assertTrue(self.cadre["applique"])
        self.assertEqual(len(self.cadre["apres"]), 14)
        self.assertEqual(self.cadre["non_classes"], ["14.1"])

    def test_les_lots_produits_appartiennent_a_la_nomenclature(self):
        lots = {o.lot for o in self.resultat.ouvrages}
        self.assertTrue(lots <= set(nomenclature.NOMENCLATURE_DEFAUT), lots)
        self.assertIn("99", lots)
        self.assertIn("99", self.resultat.ventilation)
        self.assertIn("PRÉPARATION", self.resultat.ventilation["00"]["libelle"])

    def test_le_total_reste_la_somme_des_lignes_chiffrees(self):
        total = sum(o.montant for o in self.resultat.ouvrages if o.montant)
        self.assertAlmostEqual(total, self.resultat.totaux["total_ht"], places=2)
        self.assertGreater(self.resultat.totaux["total_ht"], 0)

    def test_aucune_ligne_n_est_chiffree_sans_prix_source(self):
        for o in self.resultat.ouvrages:
            if o.montant is not None:
                self.assertIsNotNone(o.code_lib, o.id)
                self.assertIsNotNone(o.source_prix, o.id)
            if o.quantite is not None:
                self.assertTrue(o.trace_metre, o.id)

    def test_les_bandes_de_ratios_ne_sont_pas_comparees(self):
        """Les bandes de parts sont etablies sur un autre decoupage : on le dit (C20)."""
        messages = [a.message for a in self.resultat.alertes if a.code == "C20"]
        self.assertEqual(len(messages), 1)
        self.assertIn("nomenclature par défaut", messages[0])
        self.assertFalse([a for a in self.resultat.alertes if a.code == "C03"])


class TestNonRegressionDossiersDecoupes(unittest.TestCase):
    def test_creche_conserve_son_lot_02_et_son_total(self):
        resultat = pipeline.executer(RACINE, dossier="exemple_reel_creche",
                                     mode_llm="offline", verbeux=False)
        self.assertFalse(resultat.nomenclature["applique"])
        self.assertEqual({o.lot for o in resultat.ouvrages}, {"02"})
        self.assertAlmostEqual(resultat.totaux["total_ht"], 27826.65, places=2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
