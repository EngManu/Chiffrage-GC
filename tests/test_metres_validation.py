"""Tests du métré modifiable et soumis à validation (v0.8).

Ce que ces tests protègent — les quatre promesses faites à l'utilisateur :
  1. **rien n'est injecté** : le métré relevé n'entre jamais dans la DPGF, il est comparé ;
  2. **tout est modifiable**, grandeur par grandeur (sol, murs, plafond, plinthes) ;
  3. **tout est soumis à validation** explicite, signée (qui, quand) ;
  4. **un visa périmé ne fait pas illusion** : une modification postérieure repasse la
     grandeur en « à revalider » et sort l'alerte C37.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from agent_chiffrage import metres_validation as visa
from agent_chiffrage import plans

RACINE = Path(__file__).resolve().parents[1]
DEMO = RACINE / "data" / "exemple_reel_creche"
PX = 100.0


def carre(cote_m: float) -> list[list[float]]:
    c = cote_m * PX
    return [[0, 0], [c, 0], [c, c], [0, c]]


def local(**kwargs) -> plans.Local:
    base = dict(id="L1", nom="Bureau", type="bureau", points=carre(4.0), hauteur=2.5,
                sol="souple", murs="peinture", plafond="dalle", plinthes=True)
    base.update(kwargs)
    return plans.Local(**base)


class Ouvrage:
    """Ouvrage de DPGF minimal, tel que le pipeline le rend."""

    def __init__(self, lot, unite, quantite):
        self.lot, self.unite, self.quantite = lot, unite, quantite


class Resultat:
    def __init__(self, ouvrages):
        self.ouvrages = ouvrages


# --------------------------------------------------------------------------- #
# Les quatre grandeurs, calculées puis retenues
# --------------------------------------------------------------------------- #
def test_les_quatre_grandeurs_sont_proposees_et_chiffrees():
    valeurs = visa.valeurs(local(), PX)
    assert set(valeurs) == set(visa.GRANDEURS) == {"surface_sol", "surface_murs",
                                                   "surface_plafond", "lineaire_plinthes"}
    assert valeurs["surface_sol"]["calculee"] == pytest.approx(16.0)
    assert valeurs["surface_murs"]["calculee"] == pytest.approx(40.0)
    assert valeurs["surface_plafond"]["calculee"] == pytest.approx(16.0)
    assert valeurs["lineaire_plinthes"]["calculee"] == pytest.approx(16.0)
    assert all(v["statut"] == "à valider" for v in valeurs.values())


def test_une_correction_change_la_valeur_retenue_pas_la_calculee():
    piece = local()
    visa.corriger(piece, "surface_sol", 15.2, "trémie et gaine déduites")
    v = visa.valeurs(piece, PX)["surface_sol"]
    assert v["calculee"] == pytest.approx(16.0)   # la mesure sur plan reste la trace
    assert v["retenue"] == pytest.approx(15.2)
    assert v["ecart"] == pytest.approx(-0.8)
    assert v["motif"] == "trémie et gaine déduites"
    assert v["statut"] == "corrigée, à valider"


def test_une_correction_dans_la_tolerance_ne_declasse_pas_la_grandeur():
    piece = local()
    visa.corriger(piece, "surface_sol", 16.0, "arrondi de saisie")
    assert visa.valeurs(piece, PX)["surface_sol"]["statut"] == "à valider"


def test_reprendre_le_calcul_efface_correction_et_visa():
    piece = local()
    visa.corriger(piece, "surface_murs", 38.0, "épaisseur d'enduit")
    visa.valider_local(piece, PX, par="A. Martin", le="12/12/2026 09:00")
    visa.reprendre_calcul(piece, "surface_murs")
    v = visa.valeurs(piece, PX)["surface_murs"]
    assert v["retenue"] == pytest.approx(40.0) and v["statut"] == "à valider"
    # les autres grandeurs gardent leur visa
    assert visa.valeurs(piece, PX)["surface_sol"]["statut"] == "validée"


# --------------------------------------------------------------------------- #
# Validation : signée, datée, périmable
# --------------------------------------------------------------------------- #
def test_le_visa_porte_un_nom_et_une_date():
    piece = local()
    visa.valider_local(piece, PX, par="A. Martin", le="12/12/2026 09:00")
    for v in visa.valeurs(piece, PX).values():
        assert v["statut"] == "validée"
        assert v["valide_par"] == "A. Martin" and v["valide_le"] == "12/12/2026 09:00"


def test_une_modification_apres_visa_repasse_en_a_revalider():
    piece = local()
    visa.valider_local(piece, PX, par="A. Martin", le="12/12/2026 09:00")
    visa.corriger(piece, "lineaire_plinthes", 12.0, "portes non équipées")
    v = visa.valeurs(piece, PX)["lineaire_plinthes"]
    assert v["statut"] == "à revalider"
    assert v["valide_le"] == "12/12/2026 09:00"   # la trace du visa précédent demeure
    # les grandeurs intactes restent validées
    assert visa.valeurs(piece, PX)["surface_sol"]["statut"] == "validée"


def test_on_peut_devalider_une_grandeur_sans_toucher_aux_autres():
    piece = local()
    visa.valider_local(piece, PX, par="A. Martin", le="12/12/2026 09:00")
    visa.devalider_local(piece, ["surface_plafond"])
    statuts = {c: v["statut"] for c, v in visa.valeurs(piece, PX).items()}
    assert statuts["surface_plafond"] == "à valider"
    assert statuts["surface_sol"] == "validée"


def test_l_etat_d_un_local_retient_le_statut_le_plus_defavorable():
    piece = local()
    visa.valider_local(piece, PX, par="A. Martin", le="12/12/2026 09:00")
    visa.corriger(piece, "surface_murs", 39.0, "cloison à retirer")
    assert visa.etat_local(visa.valeurs(piece, PX)) == "à revalider"
    assert visa.etat_local(visa.valeurs(local(), PX)) == "à valider"


# --------------------------------------------------------------------------- #
# Synthèse : 36 grandeurs sur le plan de démonstration
# --------------------------------------------------------------------------- #
def test_la_synthese_compte_les_grandeurs_du_dossier_de_demonstration():
    annotations = plans.charger_annotations(DEMO)
    synthese = visa.synthese_validation(annotations)
    attendu = sum(len(a.locaux) for a in annotations) * len(visa.GRANDEURS)
    assert synthese["total"] == attendu == 36
    assert sum(synthese["par_statut"].values()) == attendu
    assert 0.0 <= synthese["part_validee"] <= 100.0
    assert synthese["termine"] is (synthese["validees"] == attendu)


# --------------------------------------------------------------------------- #
# Le regard sur la DPGF : comparaison, jamais injection
# --------------------------------------------------------------------------- #
def test_la_comparaison_ne_touche_pas_aux_quantites_de_la_dpgf():
    annotations = plans.charger_annotations(DEMO)
    synthese = plans.synthese(annotations)
    ouvrages = [Ouvrage("11", "m2", 1000.0), Ouvrage("12", "m2", 400.0)]
    avant = [(o.lot, o.quantite) for o in ouvrages]
    lignes = visa.comparer_dpgf(synthese, Resultat(ouvrages))
    assert [(o.lot, o.quantite) for o in ouvrages] == avant
    assert all(l["statut"] in ("concordant", "écart à examiner", "lot hors périmètre DPGF",
                               "aucun relevé sur ce lot") for l in lignes)


def test_un_ecart_de_plus_de_15_pour_cent_est_signale_pas_corrige():
    annotations = plans.charger_annotations(DEMO)
    synthese = plans.synthese(annotations)
    releve_11 = synthese["par_lot"]["11"]["m2"]
    # la DPGF annonce 10 % de plus que le relevé : écart 9 %, sous le seuil
    lignes = visa.comparer_dpgf(synthese, Resultat([Ouvrage("11", "m2", releve_11 / 0.91)]))
    solde = next(l for l in lignes if l["lot"] == "11" and l["unite"] == "m2")
    assert solde["statut"] == "concordant" and abs(solde["ecart_pct"]) < visa.SEUIL_ECART_DPGF
    # la DPGF annonce 65 % du relevé : écart 35 %, au-dessus du seuil → à examiner
    lignes = visa.comparer_dpgf(synthese, Resultat([Ouvrage("11", "m2", releve_11 * 0.65)]))
    solde = next(l for l in lignes if l["lot"] == "11" and l["unite"] == "m2")
    assert solde["statut"] == "écart à examiner" and solde["ecart_pct"] > 15
    assert visa.alertes_regard(lignes)[0].code == "C39"


def test_un_lot_releve_absent_de_la_dpgf_est_hors_perimetre_pas_une_erreur():
    annotations = plans.charger_annotations(DEMO)
    synthese = plans.synthese(annotations)
    lignes = visa.comparer_dpgf(synthese, Resultat([Ouvrage("11", "m2", 1000.0)]))
    autres = [l for l in lignes if l["lot"] != "11"]
    assert autres and all(l["statut"] == "lot hors périmètre DPGF" for l in autres)
    assert all(l["ecart_pct"] is None for l in autres)


def test_les_totaux_du_regard_se_recoupent():
    annotations = plans.charger_annotations(DEMO)
    synthese = plans.synthese(annotations)
    lignes = visa.comparer_dpgf(synthese, Resultat([Ouvrage("11", "m2", 900.0)]))
    totaux = visa.totaux_regard(lignes)
    assert totaux["lignes"] == len(lignes)
    assert totaux["concordantes"] + totaux["signalees"] == totaux["comparables"]
    assert (totaux["comparables"] + totaux["hors_perimetre"]
            + totaux["sans_releve"] == totaux["lignes"])


# --------------------------------------------------------------------------- #
# Alertes C36–C39
# --------------------------------------------------------------------------- #
def _codes(alertes) -> set[str]:
    """Codes des contrôles sortis (AlerteReleve est un objet, pas un dictionnaire)."""
    return {a.code for a in alertes}


def _annotation(piece) -> list:
    return [plans.AnnotationPlan(plan="plan.pdf", page=0, echelle=PX, locaux=[piece])]


def test_c36_signale_une_correction_sans_motif():
    piece = local()
    visa.corriger(piece, "surface_sol", 15.0, "")   # pas de motif
    assert "C36" in _codes(visa.alertes(_annotation(piece)))


def test_c37_signale_une_valeur_modifiee_apres_visa():
    piece = local()
    visa.valider_local(piece, PX, par="A. Martin", le="12/12/2026 09:00")
    visa.corriger(piece, "surface_sol", 15.0, "gaine technique")
    assert "C37" in _codes(visa.alertes(_annotation(piece)))


def test_c38_dit_ce_qui_reste_a_valider_et_se_tait_quand_tout_est_valide():
    piece = local()
    assert "C38" in _codes(visa.alertes(_annotation(piece)))
    visa.valider_local(piece, PX, par="A. Martin", le="12/12/2026 09:00")
    assert "C38" not in _codes(visa.alertes(_annotation(piece)))


def test_les_alertes_de_validation_sont_exposees_par_la_note():
    """Sur un relevé non validé, la note doit dire qu'il reste à valider (C38)."""
    annotations = plans.charger_annotations(DEMO)
    assert "C38" in _codes(plans.alertes_releves(annotations))
    piece = local()
    visa.corriger(piece, "surface_sol", 15.0, "")
    assert {"C36", "C38"} <= _codes(plans.alertes_releves(_annotation(piece)))


# --------------------------------------------------------------------------- #
# Exports
# --------------------------------------------------------------------------- #
def test_les_exports_ecrivent_les_trois_pieces(tmp_path):
    annotations = plans.charger_annotations(DEMO)
    chemins = [
        visa.ecrire_metres_valides(tmp_path / "metres_valides.csv", annotations),
        visa.ecrire_comparaison(tmp_path / "comparaison.csv",
                                visa.comparer_dpgf(plans.synthese(annotations),
                                                   Resultat([Ouvrage("11", "m2", 900.0)]))),
        visa.ecrire_journal(tmp_path / "journal.json", annotations),
    ]
    assert all(Path(c).is_file() and Path(c).stat().st_size > 0 for c in chemins)
    with chemins[0].open(encoding="utf-8-sig", newline="") as f:
        lignes = list(csv.DictReader(f, delimiter=";"))
    assert len(lignes) == 36
    for colonne in ("local", "grandeur", "valeur_calculee", "valeur_retenue", "ecart",
                    "motif", "statut", "valide_par", "valide_le"):
        assert colonne in lignes[0], colonne
    journal = json.loads(Path(chemins[2]).read_text(encoding="utf-8"))
    assert set(journal) >= {"evenements", "synthese"}
    assert journal["synthese"]["total"] == 36


def test_la_note_porte_la_section_au_regard_et_la_mentionne_sans_la_report(tmp_path):
    """La note doit montrer la comparaison **et** dire qu'elle ne touche pas à la DPGF."""
    annotations = plans.charger_annotations(DEMO)
    releve_11 = plans.synthese(annotations)["par_lot"]["11"]["m2"]
    sortie = plans.ecrire_livrables(tmp_path, DEMO, "exemple_reel_creche",
                                    Resultat([Ouvrage("11", "m2", releve_11 * 0.6)]))
    chemins = sortie["chemins"]
    contenu = Path(chemins["note"]).read_text(encoding="utf-8")
    assert "Au regard de la DPGF" in contenu
    assert "Aucune quantité de la DPGF n'est modifiée" in contenu
    assert "écart" in contenu.lower()
    # les trois pièces de la validation sont écrites à côté de la note
    for cle in ("metres_valides", "journal_metres", "comparaison"):
        assert Path(chemins[cle]).is_file(), cle
    assert sortie["regard"]["signalees"] >= 1
