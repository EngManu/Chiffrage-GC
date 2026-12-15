"""Tests de l'échéancier prévisionnel.

Ce que ces tests protègent : le montant réparti égale toujours le montant chiffré, la
source de la répartition est toujours dite, et un planning fourni n'est jamais « corrigé »
en silence.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from agent_chiffrage import echeancier

RACINE = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def resultat():
    from agent_chiffrage import pipeline
    return pipeline.executer(RACINE, dossier="exemple_reel_creche", mode_llm="offline",
                             verbeux=False)


def test_la_repartition_conserve_le_montant(resultat):
    ech = echeancier.construire(resultat)
    assert ech.total_ht == pytest.approx(resultat.totaux["total_ht"], abs=0.05)
    assert sum(m.montant for m in ech.mois) == pytest.approx(ech.total_ht, abs=0.05)
    assert ech.mois[-1].cumul_pct == pytest.approx(100.0, abs=0.1)


def test_sans_planning_l_hypothese_est_dite(resultat):
    ech = echeancier.construire(resultat)
    assert ech.source == "hypothèse de répartition"
    assert "hypothèse" in ech.note.lower()
    assert 1 <= ech.duree_mois <= 12 * 2


def test_le_planning_du_dossier_est_respecte(resultat):
    planning = echeancier.charger_planning(RACINE / "data" / "exemple_reel_creche")
    assert planning["02"] == (2, 3)          # démarré en M2, sur 3 mois
    ech = echeancier.construire(resultat, planning)
    lot = ech.lots[0]
    assert (lot.mois_debut, lot.duree_mois, lot.origine) == (2, 3, "planning")
    assert ech.source.startswith("planning fourni")
    assert ech.mois[0].montant == 0.0        # rien avant le démarrage réel
    assert ech.mois[1].montant == pytest.approx(ech.total_ht / 3, abs=0.5)


def test_le_planning_ne_ment_pas_sur_les_lots_absents(resultat):
    """Un lot non planifié est placé après, et son origine reste « hypothèse »."""
    ech = echeancier.construire(resultat, {"99": (1, 2)})
    assert all(l.origine == "hypothèse" for l in ech.lots)
    assert ech.source.startswith("planning fourni")


def test_les_points_de_repere_sont_calcules(resultat):
    ech = echeancier.construire(resultat, {"02": (1, 4)})
    resume = ech.resume()
    assert resume["duree_mois"] == 4
    assert resume["mois_pic"]["mois"] in {1, 2, 3, 4}
    assert resume["mois_80"]["cumul_pct"] >= 80.0
    assert len(resume["mois"]) == 4 and len(resume["lots"]) == 1


def test_un_dossier_sans_montant_n_invente_pas_d_echeancier(tmp_path):
    from agent_chiffrage.pipeline import Resultat
    from agent_chiffrage.core import Projet

    projet = Projet(code="X", nom="vide", phase="DCE", devise="EUR", date_reference="",
                    batiments=[], coefficients={}, hypotheses={}, bareme_incertitude={})
    resultat = Resultat(projet=projet, ouvrages=[], dpgf=[], releves=[], alertes=[], totaux={},
                        ventilation={}, journal_decomposition=[], journal_execution=[],
                        textes_cctp={}, provider="test")
    resultat.totaux["total_ht"] = 0.0
    ech = echeancier.construire(resultat)
    assert ech.mois == [] and ech.source == "indisponible"
    assert "aucun échéancier" in ech.note.lower()


def test_les_fichiers_sont_ecrits(tmp_path, resultat):
    ech = echeancier.construire(resultat, {"02": (2, 3)})
    echeancier.ecrire_csv(tmp_path / "echeancier_previsionnel.csv", ech)
    echeancier.ecrire_rapport(tmp_path / "echeancier.md", ech, resultat)
    csv_texte = (tmp_path / "echeancier_previsionnel.csv").read_text(encoding="utf-8")
    assert "mois;montant_ht;cumul_ht" in csv_texte
    rapport = (tmp_path / "echeancier.md").read_text(encoding="utf-8")
    assert "Échéancier prévisionnel" in rapport
    assert "Ce que cet échéancier ne fait pas" in rapport
    assert "planning fourni" in rapport


def test_le_classeur_porte_la_feuille_echeancier(tmp_path, resultat):
    from openpyxl import load_workbook
    from agent_chiffrage import deliverables
    ech = echeancier.construire(resultat, {"02": (2, 3)})
    chemin = tmp_path / "classeur.xlsx"
    deliverables.ecrire_classeur(chemin, resultat, echeancier=ech)
    wb = load_workbook(chemin)
    assert "Echeancier" in wb.sheetnames and "Offres" in wb.sheetnames
    ws = wb["Echeancier"]
    formules = [c.value for row in ws.iter_rows() for c in row
                if isinstance(c.value, str) and c.value.startswith("=")]
    assert any("SUM(" in f for f in formules)      # cumul et total restent des formules
    # aucune plage inversée
    import re
    for f in formules:
        for debut, fin in re.findall(r"\$?[A-Z]{1,2}\$?(\d+):\$?[A-Z]{1,2}\$?(\d+)", f):
            assert int(debut) <= int(fin), f
