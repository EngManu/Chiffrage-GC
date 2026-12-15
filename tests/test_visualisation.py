"""Tests de la page HTML autonome de visualisation."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from agent_chiffrage import execution, rapport_interactif, server


@pytest.fixture(scope="module")
def page(tmp_path_factory) -> tuple[Path, str]:
    """Génère la page à partir d'un seul dossier (le plus rapide) et la lit."""
    racine = Path(__file__).resolve().parents[1]
    execution_dossier = execution.executer_dossier(
        racine, "demo_dce_incomplet", mode_llm="offline",
        dossier_sortie=tmp_path_factory.mktemp("visu"))
    jeu = rapport_interactif.construire_jeu(
        "demo", "Dossier incomplet", "deux lignes insérées", execution_dossier)
    chemin = rapport_interactif.ecrire_html(tmp_path_factory.mktemp("html") / "page.html", [jeu])
    return chemin, chemin.read_text(encoding="utf-8")


def test_la_page_est_un_fichier_unique_autonome(page):
    _, html = page
    assert "<!doctype html>" in html.lower()
    assert "<style>" in html and "<script>" in html
    # aucune ressource externe : ni feuille, ni script, ni police distante
    # on interdit les *chargements* distants, pas une adresse citée dans le mode d'emploi
    for interdit in ("<script src", "<link rel=\"stylesheet\"", 'src="http', 'href="http',
                     "url(http", "@import", "fonts.googleapis", "fetch("):
        assert interdit not in html, interdit


def test_les_donnees_sont_embarquees_et_rejouables(page):
    _, html = page
    charge = re.search(r'<script type="application/json" id="donnees">(.*?)</script>',
                       html, re.S).group(1)
    jeux = json.loads(charge)
    assert len(jeux) == 1
    jeu = jeux[0]
    assert round(jeu["total_ht"], 2) == 27826.65
    assert jeu["analyse"]["lignes_ajoutees"] == 2
    assert {d["ref"] for d in jeu["diff"] if d["nature"] == "ajoutee"} == {"2.3.4", "2.3.7"}
    assert jeu["analyse"]["lignes_non_couvertes"] == 1
    assert len(jeu["pieces"]) == 5
    assert any(f["nom"] == "rapport_analyse.md" for f in jeu["livrables"])


def test_la_page_porte_les_sections_attendues(page):
    _, html = page
    for libelle in ("Synthèse", "Analyse documentaire", "DPGF fournie → produite",
                    "DPGF chiffrée", "Variantes", "Pièces & livrables", "Comment tester"):
        assert libelle in html, libelle
    # les lignes insérées ont leur surlignage et leur libellé
    assert "ligne insérée" in html and "ajout" in html


def test_les_interactions_sont_branchees(page):
    _, html = page
    for fonction in ("choisirJeu", "aller", "gravite", "pieceDe", "recherche",
                     "statutDe", "basculerEcarts", "rendreTout"):
        assert f"function {fonction}" in html, fonction


def test_un_seul_jeu_par_dossier_et_la_taille_reste_raisonnable(page):
    chemin, _ = page
    assert chemin.stat().st_size < 400_000       # page ouvrable sans réseau ni lenteur


def test_le_service_produit_aussi_la_page_autonome(tmp_path):
    """Le service écrit rapport_interactif.html dans les livrables du travail."""
    job = server.Job(id="abcdef02", etiquette="recette page autonome")
    job.dossier_travail = tmp_path
    server.executer_job(job, None, "demo_dce_incomplet", "DCE")
    assert job.etat == "termine", job.erreur
    noms = {p.name for p in job.livrables}
    assert "rapport_interactif.html" in noms
    page = next(p for p in job.livrables if p.name == "rapport_interactif.html")
    html = page.read_text(encoding="utf-8")
    assert "<style>" in html and "rapport interactif" in html.lower()
