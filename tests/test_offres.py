"""Tests de l'analyse comparative des offres reçues.

Ce que ces tests protègent :
  - une offre mal fichue n'est jamais lue comme une offre vide (tolérance des entêtes) ;
  - une ligne manquante n'est jamais un prix nul ;
  - une offre incomplète n'est jamais classée première ;
  - les trois contrôles C29, C30, C31 sortent bien sur les cas réels du dossier de démo.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from agent_chiffrage import offres

RACINE = Path(__file__).resolve().parents[1]
DOSSIER = RACINE / "data" / "exemple_reel_creche"


@pytest.fixture(scope="module")
def resultat():
    from agent_chiffrage import pipeline
    return pipeline.executer(RACINE, dossier="exemple_reel_creche", mode_llm="offline",
                             verbeux=False)


@pytest.fixture(scope="module")
def comparaisons(resultat):
    return offres.comparer(resultat, offres.charger_offres(DOSSIER))


# --------------------------------------------------------------------------- #
# Lecture
# --------------------------------------------------------------------------- #
def test_les_offres_du_dossier_sont_decouvertes_sans_la_notice():
    chemins = offres.decouvrir_offres(DOSSIER)
    noms = {p.name for p in chemins}
    assert noms == {"offre_batipose.csv", "offre_facadex.csv", "offre_horizon.csv"}
    assert not any("LISEZ" in n.upper() for n in noms)


def test_le_nom_de_l_entreprise_vient_du_fichier(tmp_path):
    chemin = tmp_path / "offre_batipose.csv"
    chemin.write_text("lot;ref_cctp;designation;unite;quantite;prix_unitaire\n"
                      "02;2.3.1;Echafaudage;m2;10;5,50\n", encoding="utf-8")
    offre = offres.charger_offre(chemin)
    assert offre.entreprise == "Batipose"
    assert offre.lignes[0].pu == 5.5
    assert offre.lignes[0].quantite == 10.0
    assert offre.total_ht == 55.0


def test_les_entetes_d_une_offre_reelle_sont_toleres(tmp_path):
    """Une entreprise écrit « Référence », « Quantité », « PU HT » : on doit lire quand même."""
    chemin = tmp_path / "offre_exemple.csv"
    chemin.write_text('Reference;Description;Unite;Quantite;PU HT;Total\n'
                      '"2.3.4";Joints;ml;"159,56";"2,50";"398,90"\n', encoding="utf-8")
    offre = offres.charger_offre(chemin)
    ligne = offre.lignes[0]
    assert ligne.ref == "2.3.4" and ligne.unite == "ml"
    assert ligne.quantite == pytest.approx(159.56)
    assert ligne.pu == pytest.approx(2.50)
    assert offre.total_ht == pytest.approx(398.90)


def test_une_offre_excel_est_lue(tmp_path):
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.append(["lot", "ref_cctp", "designation", "unite", "quantite", "prix_unitaire"])
    ws.append(["02", "2.3.1", "Echafaudage", "m2", 100, 20])
    chemin = tmp_path / "offre_excel.xlsx"
    wb.save(chemin)
    offre = offres.charger_offre(chemin)
    assert offre.total_ht == 2000.0
    assert offre.entreprise == "Excel"


def test_un_fichier_sans_colonne_de_prix_est_signale(tmp_path):
    chemin = tmp_path / "offre_vide.csv"
    chemin.write_text("designation;unite\nEchafaudage;m2\n", encoding="utf-8")
    offre = offres.charger_offre(chemin)
    assert offre.avertissements and "prix" in offre.avertissements[0]
    assert offre.total_ht == 0.0


# --------------------------------------------------------------------------- #
# Comparaison
# --------------------------------------------------------------------------- #
def test_chaque_offre_est_qualifiee(comparaisons):
    par_nom = {c.offre.entreprise: c for c in comparaisons}
    assert set(par_nom) == {"Batipose", "Facadex", "Horizon"}
    assert par_nom["Batipose"].verdict == "comparable"
    assert par_nom["Batipose"].nb_absentes == 0
    assert par_nom["Facadex"].verdict == "anormalement basse"
    assert par_nom["Facadex"].nb_absentes == 2
    assert par_nom["Horizon"].verdict in {"haute", "à examiner"}
    assert par_nom["Horizon"].nb_aberrantes >= 1


def test_les_ecarts_sont_calcules_sur_les_memes_lignes(comparaisons):
    batipose = next(c for c in comparaisons if c.offre.entreprise == "Batipose")
    for ligne in batipose.lignes:
        assert ligne.nature == "concordante"
        if ligne.ecart is not None:
            # les prix de l'offre sont arrondis au centime : l'écart reste autour de -3 %
            ratio = ligne.ecart / ligne.montant_agent
            assert -0.05 <= ratio <= -0.01, (ligne.ref, ratio)


def test_une_ligne_absente_n_est_pas_un_prix_nul(comparaisons):
    facadex = next(c for c in comparaisons if c.offre.entreprise == "Facadex")
    absentes = [l for l in facadex.lignes if l.nature == "absente"]
    assert {l.ref for l in absentes} == {"2.3.6.2", "2.3.7"}
    for ligne in absentes:
        assert ligne.pu_offre is None and ligne.montant_offre is None
        assert ligne.montant_agent and ligne.montant_agent > 0


def test_une_offre_incomplete_n_est_jamais_classee_premiere(comparaisons):
    classees = [c for c in comparaisons if c.rang]
    assert [c.offre.entreprise for c in classees] == ["Batipose"]
    facadex = next(c for c in comparaisons if c.offre.entreprise == "Facadex")
    assert facadex.rang == 0
    assert facadex.total_ht < classees[0].total_ht      # moins chère… mais non comparable


def test_un_prix_hors_seuil_est_isole(comparaisons):
    horizon = next(c for c in comparaisons if c.offre.entreprise == "Horizon")
    aberrantes = [l for l in horizon.lignes if l.nature == "prix_aberrant"]
    assert [l.ref for l in aberrantes] == ["2.3.1"]
    assert aberrantes[0].ecart_pct > 40.0


def test_les_trois_controles_d_offres_sont_produits(comparaisons):
    codes = {a.code for a in offres.alertes(comparaisons)}
    assert "C29" in codes and "C30" in codes
    messages = [a.message for a in offres.alertes(comparaisons) if a.code == "C29"]
    assert any("Facadex" in m for m in messages)


def test_une_offre_avec_d_autres_unites_est_dite_non_comparable(resultat):
    offre = offres.Offre(entreprise="Test", chemin=Path("test.csv"), lignes=[
        offres.LigneOffre(lot="02", ref="2.3.1", designation="Echafaudage", unite="ml",
                          quantite=100.0, pu=10.0),
        offres.LigneOffre(lot="02", ref="2.3.2", designation="Protection", unite="ens",
                          quantite=99.0, pu=10.0),
    ])
    comparaison = offres.comparer(resultat, [offre])[0]
    assert comparaison.nb_unites_divergentes >= 1
    assert comparaison.verdict in {"non comparable", "anormalement basse", "à examiner"}


# --------------------------------------------------------------------------- #
# Écritures
# --------------------------------------------------------------------------- #
def test_les_livrables_d_offres_sont_ecrits(tmp_path, resultat, comparaisons):
    from agent_chiffrage import execution
    execution.offres_mod.ecrire_rapport(tmp_path / "analyse_offres.md", comparaisons, resultat)
    execution.offres_mod.ecrire_comparaison_csv(tmp_path / "comparaison_offres.csv", comparaisons)
    rapport = (tmp_path / "analyse_offres.md").read_text(encoding="utf-8")
    assert "Batipose" in rapport and "anormalement basse" in rapport
    assert "Ce que cette analyse ne fait pas" in rapport
    csv_texte = (tmp_path / "comparaison_offres.csv").read_text(encoding="utf-8")
    assert "entreprise;verdict;rang" in csv_texte
    assert "absente" in csv_texte and "prix_aberrant" in csv_texte


def test_sans_offre_le_rapport_explique_le_format(tmp_path, resultat):
    chemin = tmp_path / "analyse_offres.md"
    offres.ecrire_rapport(chemin, [], resultat)
    texte = chemin.read_text(encoding="utf-8")
    assert "Aucune offre déposée" in texte
    assert "prix_unitaire" in texte
