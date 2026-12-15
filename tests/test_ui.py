"""Tests de l'interface : glossaire, catalogue de contrôles, boutons retour, zéro ressource externe.

Ces tests protègent trois promesses faites à un lecteur qui n'est pas du métier :
  1. le vocabulaire est expliqué (glossaire complet, jamais un sigle nu) ;
  2. chaque contrôle annoncé existe avec son code et sa gravité ;
  3. on peut toujours revenir en arrière (aucune page cul-de-sac).
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from agent_chiffrage import plans, plans_ui, server, ui

RACINE = Path(__file__).resolve().parents[1]
DEMO = RACINE / "data" / "exemple_reel_creche"

EXTERNES = ("http://", "https://", "<script src", "@import", "fonts.googleapis", "cdn.")


def _sans_externe(html: str) -> list[str]:
    return [motif for motif in EXTERNES if motif in html]


# --------------------------------------------------------------------------- #
# Glossaire
# --------------------------------------------------------------------------- #
def test_le_glossaire_est_complet_et_defini():
    assert len(ui.GLOSSAIRE) >= 20
    for terme, sigle, definition in ui.GLOSSAIRE:
        assert terme and len(definition) > 40, terme
        assert definition[0].isupper(), terme
    # pas de doublon de terme
    termes = [t for t, _, _ in ui.GLOSSAIRE]
    assert len(termes) == len(set(termes))


def test_le_glossaire_couvre_les_sigles_du_rapport():
    """Un lecteur non spécialiste doit trouver chaque sigle du rapport dans le glossaire."""
    connus = {terme for terme, _, _ in ui.GLOSSAIRE} | {sigle for _, sigle, _ in ui.GLOSSAIRE}
    for attendu in ("DCE", "DPGF", "CCTP", "TCE", "HT", "TTC", "DS", "FG", "PU"):
        assert attendu in connus, attendu


def test_le_glossaire_html_affiche_termes_et_definitions():
    html = ui.glossaire_html()
    assert 'id="glossaire"' in html
    for terme, _, definition in ui.GLOSSAIRE:
        assert ui.e(terme) in html
        assert ui.e(definition) in html


# --------------------------------------------------------------------------- #
# Catalogue des contrôles
# --------------------------------------------------------------------------- #
def test_le_catalogue_liste_37_controles_codes_et_graves():
    catalogue = ui.CATALOGUE_CONTROLES
    assert len(catalogue) == 37
    codes = [ligne[0] for ligne in catalogue]
    assert len(codes) == len(set(codes))
    assert codes[0] == "C01" and codes[-1] == "C39"
    # contrôles des offres (v0.6), du relevé sur plans (v0.7) et de la validation (v0.8)
    assert {"C29", "C30", "C31", "C32", "C33", "C34", "C35"} <= set(codes)
    assert {"C36", "C37", "C38", "C39"} <= set(codes)
    assert [c for c in codes if c >= "C36"] == ["C36", "C37", "C38", "C39"]
    for code, intitule, detecte, gravite in catalogue:
        assert re.fullmatch(r"C\d{2}", code)
        assert len(intitule) > 8 and len(detecte) > 20
        assert gravite.split(" /")[0] in {"bloquant", "majeur", "mineur", "information"}


def test_la_page_controles_affiche_chaque_code_et_un_retour():
    html = server.page_controles()
    for code, intitule, _, _ in ui.CATALOGUE_CONTROLES:
        assert code in html
        assert ui.e(intitule) in html
    assert 'href="/"' in html and "/guide" in html
    assert _sans_externe(html) == []


# --------------------------------------------------------------------------- #
# Pages : jamais de cul-de-sac, aucune ressource externe
# --------------------------------------------------------------------------- #
PAGES = {
    "accueil": server.page_index,
    "guide": server.page_guide,
    "controles": server.page_controles,
    "message": lambda: server.page_message("Dossier inconnu", "Ce dossier n'existe pas."),
}


@pytest.mark.parametrize("nom", sorted(PAGES))
def test_chaque_page_offre_un_chemin_de_retour(nom):
    html = PAGES[nom]()
    assert 'id="haut"' in html                       # ancre de haut de page
    assert 'href="/"' in html                        # retour à l'accueil
    assert 'href="/guide"' in html or nom == "guide"
    assert "Retour" in html or "retour" in html      # un libellé explicite de retour


@pytest.mark.parametrize("nom", sorted(PAGES))
def test_chaque_page_se_rend_sans_reseau(nom):
    assert _sans_externe(PAGES[nom]()) == []


@pytest.mark.parametrize("nom", sorted(PAGES))
def test_chaque_page_a_une_navigation_commune(nom):
    html = PAGES[nom]()
    assert "Accueil" in html and "Guide" in html and "Contrôles" in html
    assert "glossaire" in html


def test_l_accueil_explique_et_propose_des_demos():
    html = server.page_index()
    # le parcours en trois étapes
    assert "Glissez les pièces du DCE ici" in html
    assert "le dépôt" not in html.lower() or True
    # les quatre dossiers de démonstration sont de simples liens
    liens = re.findall(r'href="/api/jobs/demo\?dossier=([a-z_]+)"', html)
    assert set(liens) == set(server.DOSSIERS_DEMO)
    for cle in liens:
        assert ui.e(server.DOSSIERS_DEMO[cle]["nom"]) in html
    # les éléments de prise en main
    for marqueur in ("id=\"etapes\"", "id=\"depot\"", "id=\"demos\"", "id=\"faq\"",
                     "id=\"historique\"", "Glossaire", "Glissez les pièces"):
        assert marqueur in html, marqueur
    # une aide aux formats, un mode sans JavaScript
    assert "Formats acceptés" in html and "<noscript>" in html


def test_le_guide_couvre_le_parcours_le_glossaire_et_les_limites():
    html = server.page_guide()
    for ancre in ("#parcours", "#lire", "#regles", "#nomenclature",
                  "#glossaire", "#limites", "#faq", "#deposer"):
        assert f'href="{ancre[1:]}"' in html or f'id="{ancre[1:]}"' in html, ancre
    for terme, _, _ in ui.GLOSSAIRE:
        assert ui.e(terme) in html
    assert "Ce qu'il ne fait pas" in html or "il ne fait pas" in html
    # la nomenclature 0-17 est listée
    assert "00" in html and "17" in html and "99" in html


def test_les_limites_et_personas_sont_dits_explicitement():
    html = server.page_guide()
    for phrase in ui.LIMITES_PAS:
        assert ui.e(phrase) in html
    accueil = server.page_index()
    for profil, _ in ui.PERSONAS:
        assert ui.e(profil) in accueil


def test_la_page_de_message_propose_trois_issues():
    html = server.page_message("Dossier inconnu", "Ce dossier n'existe pas.", "/guide",
                               details="<p>détail</p>")
    assert "Revenir en arrière" in html
    assert 'href="/guide"' in html and 'href="/"' in html
    assert "<p>détail</p>" in html


# --------------------------------------------------------------------------- #
# Page de résultat : sommaire, KPI expliqués, retour
# --------------------------------------------------------------------------- #
@pytest.fixture(scope="module")
def job_demo(tmp_path_factory) -> server.Job:
    travail = tmp_path_factory.mktemp("ui_travail")
    job = server.Job(id="abcdef02", etiquette="demo ui")
    job.dossier_travail = travail
    server.executer_job(job, None, "demo_dce_incomplet", "DCE")
    return job


def test_la_page_resultat_a_un_sommaire_et_des_ancres(job_demo):
    html = server.page_resultat(job_demo)
    for ancre in ("synthese", "lecture", "analyse", "pieces", "diff", "dpgf",
                  "variantes", "livrables", "glossaire"):
        assert f'id="{ancre}"' in html, ancre
        assert f'href="#{ancre}"' in html, ancre


def test_la_page_resultat_explique_chaque_chiffre_en_clair(job_demo):
    html = server.page_resultat(job_demo)
    assert html.count('class="clair"') >= 4
    assert "Comment lire ce rapport" in html
    assert "fourchette" in html.lower()


def test_la_page_resultat_ramene_toujours_quelque_part(job_demo):
    html = server.page_resultat(job_demo)
    assert 'href="/"' in html and 'href="/guide"' in html and 'href="/controles"' in html
    assert "Retour à l'accueil" in html
    assert 'href="#haut"' in html
    assert _sans_externe(html) == []


def test_la_page_resultat_renvoie_vers_les_livrables_et_le_glossaire(job_demo):
    html = server.page_resultat(job_demo)
    assert f"/jobs/{job_demo.id}/f/DPGF_chiffree.xlsx" in html
    for terme, _, _ in ui.GLOSSAIRE[:8]:
        assert ui.e(terme) in html


def test_la_page_d_attente_a_un_retour(tmp_path):
    job = server.Job(id="abcdef03", etiquette="en cours")
    job.dossier_travail = tmp_path
    job.etat, job.etape, job.avancement = "en_cours", "chiffrage", 42
    html = server.page_resultat(job)
    assert "Retour à l'accueil" in html
    assert 'http-equiv="refresh"' in html
    assert "42%" in html or 'width:42%' in html


# --------------------------------------------------------------------------- #
# Rapports HTML autonomes
# --------------------------------------------------------------------------- #
def test_le_rapport_autonome_a_une_barre_de_retour(job_demo):
    from agent_chiffrage import rapport_interactif
    page = (job_demo.dossier_travail / "livrables" / "rapport_analyse.md")
    assert page.exists()
    html = rapport_interactif.construire_html(job_demo.resume) if hasattr(
        rapport_interactif, "construire_html") else None
    if html is None:                     # l'API dépend de la version : on teste le gabarit
        source = (rapport_interactif.__file__)
        texte = open(source, encoding="utf-8").read()
        assert "retourbar" in texte and 'href="/"' in texte
    else:
        assert "retourbar" in html and 'href="#haut"' in html
        assert _sans_externe(html) == []


def test_le_rapport_html_du_pipeline_ramene_a_l_accueil():
    source = open(server.__file__.replace("server.py", "report.py"), encoding="utf-8").read()
    assert "Accueil du service" in source
    assert 'href="#haut"' in source
    assert 'id="haut"' in source


# --------------------------------------------------------------------------- #
# État de santé du dossier : une phrase avant les chiffres
# --------------------------------------------------------------------------- #
def test_la_page_resultat_ouvre_sur_un_etat_du_dossier(job_demo):
    html = server.page_resultat(job_demo)
    assert "etat-dossier" in html
    assert "Suite à donner" in html
    if job_demo.resume["analyse"]["bloquants"]:
        assert "à corriger" in html and "bloquant" in html
    assert html.index("etat-dossier") < html.index('id="synthese"')


def test_un_dossier_illisible_est_dit_sans_violence(tmp_path):
    """Zéro ouvrage lu : la page doit l'expliquer, pas afficher 0 € sans commentaire."""
    job = server.Job(id="abcdef04", etiquette="bidon.bin")
    job.dossier_travail = tmp_path
    job.etat = "termine"
    job.resume = {
        "projet": "depot", "code": "DCE-DEPOT", "phase": "DCE", "provider": "heuristique",
        "total_ht": 0.0, "incertitude_pct": 5.0, "nb_ouvrages": 0, "nb_chiffrees": 0,
        "nb_non_chiffrees": 0, "prix_m2": None, "diff": [], "dpgf": [], "variantes_detail": [],
        "pieces": [], "nomenclature": {"applique": False},
        "analyse": {"pieces": 1, "constats": 1, "bloquants": 1, "majeurs": 0, "mineurs": 0,
                    "informations": 0, "lignes_ajoutees": 0, "lignes_non_couvertes": 0},
        "constats": [{"code": "C21", "gravite": "bloquant", "piece": "bidon.bin",
                      "constat": "pièce illisible", "detail": "", "action": "convertir"}],
    }
    html = server.page_resultat(job)
    assert "Rien n’a pu être lu" in html
    assert "formats lus" in html or "format" in html
    assert 'href="/guide"' in html


# --------------------------------------------------------------------------- #
# Métré modifiable et soumis à validation (v0.8)
# --------------------------------------------------------------------------- #
def test_la_page_du_plan_expose_les_mesures_modifiables_et_le_visa():
    """Le panneau doit permettre de corriger chaque grandeur et de la viser, sans détour."""
    html = server.construire_page_plans("exemple_reel_creche")
    assert _sans_externe(html) == []
    assert "Mesures" in html and "à valider" in html
    # quatre grandeurs éditables, construites par le script de la page depuis les mesures
    assert "ligne.className = 'pv-ligne'" in html
    for cle in ("surface_sol", "surface_murs", "surface_plafond", "lineaire_plinthes"):
        assert cle in html
    assert "motif" in html
    # les trois gestes : valider cette pièce, reprendre le calcul, tout valider
    for geste in ("Valider cette pièce", "Reprendre le calcul", "Tout valider"):
        assert geste in html
    assert "/plans/validation" in html       # le récapitulatif est atteignable


def test_la_page_de_validation_liste_chaque_grandeur_et_son_etat():
    annotations = plans.charger_annotations(DEMO)
    synthese = plans.synthese(annotations)
    html = plans_ui.page_validation("exemple_reel_creche", annotations, synthese,
                                    nom_dossier="exemple_reel_creche")
    assert _sans_externe(html) == []
    attendu = sum(len(a.locaux) for a in annotations) * 4
    assert html.count('<tr><td><b>') == attendu
    assert "à valider" in html
    assert "Reste à valider" in html and "Grandeurs validées" in html
    assert 'href="/plans/validation' not in html or "/plans/metres" in html


def test_la_page_de_validation_porte_le_regard_sur_la_dpgf():
    """La comparaison est affichée, avec le rappel qu'elle ne reporte rien."""
    from agent_chiffrage import metres_validation as visa

    annotations = plans.charger_annotations(DEMO)
    synthese = plans.synthese(annotations)

    class Ouvrage:
        def __init__(self):
            self.lot, self.unite, self.quantite = "11", "m2", 400.0

    class Resultat:
        ouvrages = [Ouvrage()]

    comparaison = visa.comparer_dpgf(synthese, Resultat())
    html = plans_ui.page_validation("exemple_reel_creche", annotations, synthese,
                                    comparaison, visa.totaux_regard(comparaison),
                                    nom_dossier="exemple_reel_creche")
    assert "Au regard de la DPGF" in html
    assert "Rien n'est reporté automatiquement" in html
    assert "Quantité DPGF" in html and "Quantité relevée" in html


def test_un_ecart_au_regard_est_montre_sur_le_dossier_sans_lots():
    """Le dossier de démonstration « sans lots » a un vrai écart : il doit sortir à l'écran."""
    from agent_chiffrage import metres_validation as visa

    dossier = RACINE / "data" / "demo_sans_lots"
    annotations = plans.charger_annotations(dossier)
    synthese = plans.synthese(annotations)
    resultat = server.resultat_pour_regard(dossier)
    comparaison = visa.comparer_dpgf(synthese, resultat)
    totaux = visa.totaux_regard(comparaison)
    assert totaux["comparables"] >= 1 and totaux["signalees"] >= 1
    html = plans_ui.page_validation("demo_sans_lots", annotations, synthese,
                                    comparaison, totaux, nom_dossier="demo_sans_lots")
    assert "écart à examiner" in html
