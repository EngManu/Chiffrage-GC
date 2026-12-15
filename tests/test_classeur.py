"""Tests du classeur relie par formules et du dossier d'exemple reel."""
from __future__ import annotations

import csv
import shutil
from pathlib import Path

import pytest
from openpyxl import load_workbook

from agent_chiffrage import deliverables, pipeline, verify

RACINE = Path(__file__).resolve().parents[1]
DOSSIER = "exemple_reel_creche"

CORRIGE = {  # quantites du corrige du dossier Eduscol (lot 02, traitement des facades)
    "2.3.1": 332.93, "2.3.2": 1.0, "2.3.4": 159.56, "2.3.5": 110.08,
    "2.3.6.1": 221.81, "2.3.6.2": 54.21, "2.3.6.3": 11.32, "2.3.7": 147.47,
}


@pytest.fixture(scope="module")
def resultat():
    return pipeline.executer(RACINE, dossier=DOSSIER, mode_llm="offline", verbeux=False)


@pytest.fixture(scope="module")
def classeur(tmp_path_factory, resultat):
    dossier = tmp_path_factory.mktemp("livrables")
    chemin = dossier / "DPGF_chiffree.xlsx"
    deliverables.ecrire_classeur(chemin, resultat)
    return chemin, resultat


def test_quantites_conformes_au_corrige(resultat):
    """Le metre de l'agent reproduit le corrige du dossier au centieme."""
    par_ref = {o.ref_cctp: o.quantite for o in resultat.ouvrages}
    for ref, attendu in CORRIGE.items():
        assert par_ref[ref] == pytest.approx(attendu, abs=0.02), f"ecart sur {ref}"


def test_lignes_non_quantifiees_signalees(resultat):
    """Les deux lignes du lot sans quantitatif sortent en 'a valider', non comblees."""
    par_ref = {o.ref_cctp: o for o in resultat.ouvrages}
    for ref in ("2.2.2.11", "2.2.2.12"):
        assert par_ref[ref].quantite is None
        assert par_ref[ref].statut == "a_valider"
        assert par_ref[ref].montant is None


def test_structure_du_classeur(classeur):
    chemin, _ = classeur
    wb = load_workbook(chemin)
    assert wb.sheetnames == ["Notice", "DPGF", "Synthese", "Analyse", "Variantes",
                             "Metre", "Ressources", "Controles", "Hypotheses",
                             "Offres", "Echeancier"]
    assert {"FG", "MARGE", "TVA", "SURFACE", "INCERT", "SEUIL"} <= set(wb.defined_names)


def test_dpgf_entierement_formule(classeur):
    """Quantite, prix, montant et statut sont des formules, pas des valeurs figees."""
    chemin, resultat = classeur
    ws = load_workbook(chemin)["DPGF"]
    lignes = [r for r in range(5, ws.max_row + 1)
              if isinstance(ws.cell(row=r, column=2).value, str)
              and str(ws.cell(row=r, column=5).value).startswith("=")]
    assert len(lignes) == len(resultat.ouvrages)
    for r in lignes:
        assert "SUMIFS" in ws.cell(row=r, column=5).value
        assert "INDEX" in ws.cell(row=r, column=8).value
        assert ws.cell(row=r, column=9).value.startswith("=")      # PU vente
        assert ws.cell(row=r, column=10).value.startswith("=")     # montant
        assert ws.cell(row=r, column=11).value.startswith("=")     # statut


def test_metre_trace_les_cas_particuliers(classeur):
    """La feuille Metre porte les tableaux de baies et leurs commentaires."""
    chemin, resultat = classeur
    ws = load_workbook(chemin)["Metre"]
    commentaires = [str(ws.cell(row=r, column=16).value or "")
                    for r in range(5, ws.max_row + 1)]
    assert any("tableau" in c.lower() for c in commentaires)
    assert any("voussure" in c.lower() for c in commentaires)


def test_ressources_permettent_de_saisir_un_prix(classeur):
    chemin, _ = classeur
    ws = load_workbook(chemin)["Ressources"]
    entete = [ws.cell(row=4, column=c).value for c in range(1, 14)]
    assert "Prix unitaire saisi (facultatif)" in entete
    assert "Déboursé sec retenu" in entete
    ligne = 5
    assert str(ws.cell(row=ligne, column=7).value).startswith("=")   # DS calcule
    assert str(ws.cell(row=ligne, column=9).value).startswith("=")   # DS retenu


def test_recalcul_du_classeur_sans_ecart(classeur):
    """Les formules recalculees donnent exactement le resultat du moteur Python."""
    chemin, resultat = classeur
    verdict = verify.verifier_classeur(chemin, resultat)
    if not verdict["recalcul_disponible"]:  # pragma: no cover
        pytest.skip("moteur de recalcul indisponible")
    ecarts = [c for c in verdict["comparaisons"] if c["verdict"] == "ECART"]
    assert not ecarts, ecarts
    assert len(verdict["comparaisons"]) >= 15


def test_livrables_complets(tmp_path, resultat):
    chemins = deliverables.tout_ecrire(tmp_path, resultat)
    noms = {p.name for p in chemins}
    assert {"DPGF_chiffree.xlsx", "DPGF_chiffree_valeurs.xlsx", "note_hypotheses.md",
            "note_decision.md", "points_a_valider.csv", "rapport_controles.md",
            "tracabilite_metre.csv", "journal_execution.json",
            "verification_classeur.md"} <= noms
    assert all(p.exists() and p.stat().st_size > 0 for p in chemins)


# --------------------------------------------------------------------------- #
# Récapitulatif de la feuille Controles : plage jamais inversée
# --------------------------------------------------------------------------- #
def test_le_recapitulatif_des_controles_utilise_une_plage_valide(classeur):
    """Régression : la plage COUNTIF était calculée depuis la ligne du récapitulatif.

    Avec peu d'alertes, elle devenait inversée (« A5:A3 »), ce qui faisait échouer le
    moteur de formules et privait le dossier de sa preuve de recalcul.
    """
    import re
    chemin, _ = classeur
    wb = load_workbook(chemin, data_only=False)
    ws = wb["Controles"]
    formules = [c.value for row in ws.iter_rows() for c in row
                if isinstance(c.value, str) and "COUNTIF" in c.value]
    assert formules, "le récapitulatif doit compter les alertes par gravité"
    for formule in formules:
        debut, fin = re.findall(r"\$A\$(\d+)", formule)
        assert int(debut) <= int(fin), formule


def test_un_dossier_sans_alerte_reste_verifiable(tmp_path, resultat):
    """Sans aucune alerte, le récapitulatif écrit 0 : aucune formule dégénérée."""
    from agent_chiffrage import workbook as module_workbook
    from copy import deepcopy
    sans_alerte = deepcopy(resultat)
    sans_alerte.alertes = []
    chemin = tmp_path / "sans_alerte.xlsx"
    module_workbook.ecrire_classeur(chemin, sans_alerte)
    wb = load_workbook(chemin, data_only=False)
    ws = wb["Controles"]
    valeurs = [c.value for row in ws.iter_rows() for c in row
               if isinstance(c.value, str) and "COUNTIF" in c.value]
    assert valeurs == []
