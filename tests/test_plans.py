"""Tests du relevé sur plans.

Ce que ces tests protègent :
  - les surfaces sont justes : un rectangle de 4 × 5 m donne 20 m², pas 19,8 ;
  - sans échelle, aucune surface n'est produite (on ne devine pas) ;
  - les murs, plafonds et plinthes suivent les règles écrites dans la note ;
  - un plan de démonstration est lu, ses contours sont proposés, ses pièces sont reconnues ;
  - la note, le CSV de caractéristiques et l'export au format des relevés sont écrits ;
  - les quatre contrôles C32–C35 sortent bien quand l'annotation est incomplète.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from agent_chiffrage import plans

RACINE = Path(__file__).resolve().parents[1]
DEMO = RACINE / "data" / "exemple_reel_creche"
PLAN = DEMO / "plans" / "plan_rdc_demo.pdf"
PX = 100.0          # 100 pixels par mètre : les calculs se lisent à vue


def carre(cote_m: float, x: float = 0.0, y: float = 0.0) -> list[list[float]]:
    c = cote_m * PX
    return [[x, y], [x + c, y], [x + c, y + c], [x, y + c]]


def local(**kwargs) -> plans.Local:
    base = dict(id="L1", nom="Bureau", type="bureau", points=carre(4.0), hauteur=2.5,
                sol="souple", murs="peinture", plafond="dalle", plinthes=True)
    base.update(kwargs)
    return plans.Local(**base)


# --------------------------------------------------------------------------- #
# Géométrie
# --------------------------------------------------------------------------- #
def test_la_surface_d_un_rectangle_est_exacte():
    assert plans.aire_polygone(carre(4.0), PX) == pytest.approx(16.0)
    assert plans.perimetre_polygone(carre(4.0), PX) == pytest.approx(16.0)


def test_la_surface_d_un_polygone_en_L_est_exacte():
    # 4 × 4 m avec un coin de 2 × 2 m en moins : 12 m², périmètre 16 m
    points = [[0, 0], [400, 0], [400, 200], [200, 200], [200, 400], [0, 400]]
    assert plans.aire_polygone(points, PX) == pytest.approx(12.0)
    assert plans.perimetre_polygone(points, PX) == pytest.approx(16.0)


def test_sans_echelle_aucune_surface_n_est_produite():
    assert plans.aire_polygone(carre(4.0), 0.0) == 0.0
    c = plans.caracteristiques(local(), 0.0)
    assert c.surface_sol == 0.0 and c.surface_murs == 0.0


def test_la_longueur_d_une_polyligne_est_exacte():
    points = [[0, 0], [300, 0], [300, 400]]
    assert plans.longueur_polyligne(points, PX) == pytest.approx(7.0)


# --------------------------------------------------------------------------- #
# Échelle
# --------------------------------------------------------------------------- #
def test_l_echelle_se_lit_dans_le_texte_du_plan():
    assert plans._regex_echelle("Echelle 1/50") == "1/50"
    assert plans._regex_echelle("ech. 1:100") == "1/100"
    assert plans._regex_echelle("plan sans echelle") == ""


def test_les_pixels_par_metre_suivent_le_dpi_et_l_echelle():
    # 1 m réel = 2 cm papier à 1/50 ; 1 m papier = 150/0,0254 = 5905,5 px
    assert plans.px_par_metre_depuis_echelle("1/50", 150) == pytest.approx(118.11, abs=0.01)
    assert plans.px_par_metre_depuis_echelle("1/100", 150) == pytest.approx(59.06, abs=0.01)
    assert plans.px_par_metre_depuis_echelle("", 150) == 0.0


# --------------------------------------------------------------------------- #
# Caractéristiques
# --------------------------------------------------------------------------- #
def test_les_murs_deduisent_les_ouvertures():
    l = local(ouvertures=[plans.Ouverture("porte", 1.0, 2.04),
                          plans.Ouverture("fenetre", 1.5, 1.25)])
    c = plans.caracteristiques(l, PX)
    # périmètre 16 − 2,5 d'ouvertures = 13,5 ml ; murs bruts = 16 ml × 2,5 m = 40 m² ;
    # murs nets = 40 − (1,0 × 2,04 + 1,5 × 1,25) = 36,085 m²
    assert c.lineaire_murs == pytest.approx(13.5)
    assert c.surface_murs_brute == pytest.approx(40.0)
    assert c.surface_murs == pytest.approx(40.0 - 3.915)
    assert c.nb_portes == 1 and c.nb_fenetres == 1


def test_les_plinthes_excluent_les_portes_et_pas_les_fenetres():
    l = local(ouvertures=[plans.Ouverture("porte", 1.0, 2.04),
                          plans.Ouverture("fenetre", 1.5, 1.25)])
    assert plans.caracteristiques(l, PX).lineaire_plinthes == pytest.approx(15.0)


def test_un_local_sans_plafond_n_en_produit_pas():
    c = plans.caracteristiques(local(plafond="aucun"), PX)
    assert c.surface_plafond == 0.0 and c.surface_sol == 16.0


def test_un_local_sans_plinthes_n_en_produit_pas():
    c = plans.caracteristiques(local(type="sanitaire", plinthes=False), PX)
    assert c.lineaire_plinthes == 0.0 and c.base_plinthes == "non applicable"


def test_la_faience_monte_a_1_80_m_et_le_reste_est_peint():
    l = local(type="sanitaire", murs="faience", plinthes=False, hauteur=2.5)
    c = plans.caracteristiques(l, PX)
    besoins = plans.besoins_process(l, c)
    faience = [b for b in besoins if b.besoin.startswith("Faïence")]
    peinture = [b for b in besoins if b.besoin.startswith("Peinture au-dessus")]
    assert faience and faience[0].quantite == pytest.approx(16.0 * 1.80, rel=1e-6)
    assert peinture and peinture[0].quantite == pytest.approx(16.0 * 0.70, rel=1e-6)


# --------------------------------------------------------------------------- #
# Besoins process
# --------------------------------------------------------------------------- #
def test_les_dotations_sont_des_regles_ecrites():
    l = local(type="bureau", equipements={"prise": 4, "luminaire": 2})
    besoins = plans.besoins_process(l, plans.caracteristiques(l, PX))
    lum = next(b for b in besoins if b.besoin.startswith("Points lumineux"))
    assert lum.regle == "1 point par 10 m²" and lum.quantite == 2 and lum.couvert
    prises = next(b for b in besoins if b.besoin.startswith("Prises"))
    # bureau de 16 m² : 4 de dotation + 1 tranche de 15 m² = 5 exigées, 4 déclarées
    assert prises.quantite == 5 and prises.couvert is False


def test_une_prise_en_moins_est_signalee():
    l = local(type="bureau", equipements={"prise": 1, "luminaire": 2})
    besoins = plans.besoins_process(l, plans.caracteristiques(l, PX))
    prises = next(b for b in besoins if b.besoin.startswith("Prises"))
    assert prises.couvert is False


def test_un_sanitaire_exige_ventilation_et_appareils():
    l = local(type="sanitaire", murs="faience", plinthes=False, equipements={"vmc": 1})
    besoins = plans.besoins_process(l, plans.caracteristiques(l, PX))
    vmc = next(b for b in besoins if b.besoin == "Bouche de ventilation")
    sanitaire = next(b for b in besoins if b.besoin == "Appareils sanitaires")
    assert vmc.couvert is True and sanitaire.couvert is False


def test_les_quantites_se_consolident_par_lot():
    l = local()
    besoins = plans.besoins_process(l, plans.caracteristiques(l, PX))
    totaux = plans.totaux_par_lot([b for b in besoins if b.couvert])
    assert totaux["11"]["m2"] == pytest.approx(16.0)      # revêtement de sol
    assert totaux["12"]["m2"] == pytest.approx(40.0)      # murs, 16 ml × 2,5
    assert totaux["09"]["m2"] == pytest.approx(16.0)      # plafond


# --------------------------------------------------------------------------- #
# Plan de démonstration et lecture du PDF
# --------------------------------------------------------------------------- #
@pytest.mark.skipif(not plans.DISPONIBLE, reason="PyMuPDF absent")
def test_le_plan_de_demonstration_est_lu_et_ses_pieces_proposees():
    page = plans.analyser_page(PLAN, 0, detecter=True)
    assert page.px_par_metre == pytest.approx(118.11, abs=0.05)
    assert page.echelle_lue == "1/50"
    surfaces = sorted(round(p["surface"], 1) for p in page.propositions)
    assert surfaces == [5.0, 9.0, 12.0, 12.0, 12.0, 16.0, 16.0, 24.0, 56.0]


@pytest.mark.skipif(not plans.DISPONIBLE, reason="PyMuPDF absent")
def test_la_page_est_rendue_en_png():
    donnees = plans.rendre_png(PLAN, 0)
    assert donnees[:8] == b"\x89PNG\r\n\x1a\n" and len(donnees) > 20_000


@pytest.mark.skipif(not plans.DISPONIBLE, reason="PyMuPDF absent")
def test_sans_pymupdf_la_page_le_dit(monkeypatch):
    monkeypatch.setattr(plans, "DISPONIBLE", False)
    page = plans.analyser_page(PLAN, 0)
    assert page.largeur_px == 0 and page.propositions == []


# --------------------------------------------------------------------------- #
# Annotation de démonstration : relecture, note, exports
# --------------------------------------------------------------------------- #
def test_l_annotation_de_demonstration_est_complete():
    annotations = plans.charger_annotations(DEMO)
    assert len(annotations) == 1
    a = annotations[0]
    assert a.plan == "plan_rdc_demo.pdf" and a.page == 0
    assert a.echelle == pytest.approx(118.11, abs=0.05)
    assert len(a.locaux) == 9
    types = {l.type for l in a.locaux}
    assert {"sanitaire", "cuisine", "dortoir", "local_technique"} <= types
    assert sum(len(l.ouvertures) for l in a.locaux) == 16


def test_la_synthese_agrege_toutes_les_pages():
    s = plans.synthese(plans.charger_annotations(DEMO))
    assert s["surface_totale"] == pytest.approx(161.99, abs=0.5)
    assert len(s["locaux"]) == 9
    assert len(s["besoins_manquants"]) >= 1
    assert s["par_lot"]["11"]["m2"] > 150


def test_la_note_contient_les_caracteristiques_et_les_limites(tmp_path):
    annotations = plans.charger_annotations(DEMO)
    note = plans.ecrire_note(tmp_path / "note_plans.md", annotations, "Crèche démonstration")
    texte = note.read_text(encoding="utf-8")
    assert "Note de caractéristiques relevées sur plans" in texte
    assert "Salle De Jeux" in texte and "56,0" in texte
    assert "## 6. Hypothèses de calcul" in texte
    assert "Ce que la note" in texte or "ne fait pas" in texte
    assert "Plan : `plan_rdc_demo.pdf`, page 1" in texte


def test_les_exports_sont_ecrits_et_relisibles(tmp_path):
    annotations = plans.charger_annotations(DEMO)
    liv = plans.ecrire_livrables(tmp_path, DEMO, "Crèche démonstration")
    assert {"note", "csv_locaux", "releves", "metres_valides", "journal_metres"} <= set(
        liv["chemins"])
    lignes = liv["chemins"]["csv_locaux"].read_text(encoding="utf-8-sig").splitlines()
    assert lignes[0].startswith("plan;page;local_id;nom;type;surface_m2")
    assert len(lignes) == 10                       # en-tête + 9 locaux
    releves = liv["chemins"]["releves"].read_text(encoding="utf-8-sig").splitlines()
    assert releves[0].startswith("batiment;element_id;niveau;categorie")
    assert any(l.startswith("A;LOC-") for l in releves)
    assert any(l.startswith("A;MUR-") for l in releves)


def test_sans_annotation_la_note_explique_comment_faire(tmp_path):
    note = plans.ecrire_note(tmp_path / "note_plans.md", [], "Dossier vide")
    texte = note.read_text(encoding="utf-8")
    assert "Aucun plan annoté" in texte
    assert "Ouvrir `/plans`" in texte


# --------------------------------------------------------------------------- #
# Enregistrement et contrôles
# --------------------------------------------------------------------------- #
def test_une_annotation_fait_un_aller_retour_json(tmp_path):
    dossier = tmp_path / "dossier"
    (dossier / "plans").mkdir(parents=True)
    a = plans.AnnotationPlan(plan="plan.pdf", page=1, echelle=100.0,
                             echelle_source="calibrée", notes="essai")
    a.locaux.append(local(ouvertures=[plans.Ouverture("porte", 0.9, 2.04)],
                          equipements={"prise": 4}, commentaire="à vérifier"))
    a.lineaires.append(plans.Lineaire(id="LN1", nom="Gaine", points=[[0, 0], [100, 0]]))
    chemin = plans.enregistrer_annotation(dossier, a)
    assert chemin.name == "plan_p2.json"
    relu = plans.charger_annotations(dossier)[0]
    assert relu.page == 1 and relu.echelle == 100.0 and relu.notes == "essai"
    assert relu.locaux[0].ouvertures[0].surface == pytest.approx(1.836)
    assert relu.lineaires[0].nom == "Gaine"


def test_les_quatre_controles_de_releve_sortent():
    # page sans échelle, local sans hauteur, local sans revêtement, local sans équipement
    a = plans.AnnotationPlan(plan="plan.pdf", page=0, echelle=0.0)
    a.locaux.append(local(hauteur=0.0, sol="aucun", murs="aucun", equipements={}))
    codes = {alerte.code for alerte in plans.alertes_releves([a])}
    # C32 à C35 pour la complétude du relevé, C38 pour les grandeurs restées à valider
    assert {"C32", "C33", "C34", "C35", "C38"} <= codes


def test_un_dossier_bien_annote_ne_declenche_que_l_information():
    codes = {a.code for a in plans.alertes_releves(plans.charger_annotations(DEMO))}
    assert "C32" not in codes and "C33" not in codes and "C34" not in codes


def test_aucune_annotation_aucun_controle():
    assert plans.alertes_releves([]) == []


def test_le_plan_demo_est_signale_comme_fictif():
    """Le plan de démonstration est fabriqué localement et doit le dire."""
    assert PLAN.exists()
    texte_lu = plans.analyser_page(PLAN, 0).texte
    mention = " ".join(t["texte"] for t in texte_lu).upper()
    assert "FICTIF" in mention and "1/50" in mention
    lire = (DEMO / "plans" / "LISEZ-MOI.txt")
    assert lire.exists() and "fictif" in lire.read_text(encoding="utf-8").lower()
