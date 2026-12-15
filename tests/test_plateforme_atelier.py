"""Tests de l'atelier : la page unique pilote l'agent installé sur le poste.

Ce que ces tests protègent :
  1. le service **liste les dossiers réellement présents** (démos, dossiers du poste, dépôts) ;
  2. il **sert la charge des huit étapes** d'un dossier, clé comprise, pour que la page
     puisse viser sans ambiguïté ;
  3. il **sert les livrables par nom**, sans laisser sortir du dossier ;
  4. un **dépôt conserve les plans et leurs annotations** : sans cela, un DCE déposé
     arriverait sans métré, et la page n'aurait rien à valider ;
  5. la page embarque bien les commandes de l'atelier (dépôt, ouverture, visa).
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from agent_chiffrage import ingest_dce, plateforme, plans
from agent_chiffrage import server

RACINE = Path(__file__).resolve().parents[1]


def test_le_service_liste_les_dossiers_du_poste():
    dossiers = {d["cle"]: d for d in server.dossiers_locaux()}
    assert "demo_sans_lots" in dossiers
    assert "exemple_reel_creche" in dossiers
    creche = dossiers["exemple_reel_creche"]
    assert creche["source"] == "demo"
    assert creche["plans"] == 1 and creche["grandeurs"] == 36
    assert creche["libelle"] and creche["code"]


def test_un_dossier_inconnu_n_a_pas_de_charge():
    assert server.racine_de_cle("dossier_qui_n_existe_pas") is None
    assert server.charge_plateforme("dossier_qui_n_existe_pas") is None
    assert server.livrables_de_cle("dossier_qui_n_existe_pas") == {}


def test_la_charge_des_huit_etapes_est_servie():
    charge = server.charge_plateforme("demo_sans_lots")
    assert charge is not None
    assert [e["cle"] for e in charge["etapes"]] == [
        "reception", "pieces", "analyse", "metre", "chiffrage", "variantes", "offres",
        "documents"]
    jeu = charge["dossiers"][0]
    assert jeu["cle"] == "demo_sans_lots"          # la clé du poste, pas le nom local
    assert jeu["source"] == "local"
    assert jeu["total_ht"] == pytest.approx(745_267.67, abs=0.01)
    assert len(jeu["dpgf"]) == 22
    assert len(jeu["metre"]["grandeurs"]) == 36
    assert jeu["livrables"] and all(l["role"] for l in jeu["livrables"])


def test_les_livrables_sont_servis_par_nom():
    livrables = server.livrables_de_cle("demo_sans_lots")
    assert "DPGF_chiffree.xlsx" in livrables
    assert all(chemin.is_file() for chemin in livrables.values())
    # un nom qui tente de sortir du dossier ne trouve rien
    assert "../projet.json" not in livrables
    assert server.nom_sur("../../etc/passwd") == "passwd"


def test_un_depot_conserve_les_plans_et_les_annotations(tmp_path):
    cible = tmp_path / "dossier"
    prep = ingest_dce.preparer_dossier(RACINE / "data" / "demo_sans_lots", cible)
    # le plan est rangé : c'est sur lui que le relevé se dessine dans l'atelier
    plans_ranges = plans.plans_du_dossier(cible)
    assert [p.name for p in plans_ranges] == ["plan_rdc_demo.pdf"]
    # l'annotation suit : le métré existe donc dès le dépôt
    assert (cible / "annotations" / "plan_rdc_demo_p1.json").is_file()
    annotations = plans.charger_annotations(cible)
    assert len(annotations) == 1 and len(annotations[0].locaux) == 9
    assert list(cible.glob("CCTP*"))                 # le CCTP est là, sous son nom d'origine
    assert prep.a_quantitatif is True
    # le dossier déposé est repris à l'identique : mêmes pièces, mêmes annotations
    assert (cible / "DPGF_vierge.csv").is_file() and (cible / "projet.json").is_file()


def test_un_dossier_depose_donne_le_meme_chiffrage_que_le_meme_dossier_range(tmp_path):
    """Déposer un dossier déjà au format de l'agent ne doit rien changer au résultat."""
    from agent_chiffrage import execution

    import shutil

    racine = tmp_path / "racine"
    for source in ("bibliotheque", "referentiels"):
        shutil.copytree(RACINE / "data" / source, racine / "data" / source)
    cible = racine / "data" / "dossier"
    ingest_dce.preparer_dossier(RACINE / "data" / "demo_sans_lots", cible)
    depot = execution.executer_dossier(racine, "dossier", mode_llm="offline",
                                       dossier_sortie=tmp_path / "sortie")
    assert depot.resultat.totaux["total_ht"] == pytest.approx(745_267.67, abs=0.01)
    assert len(depot.resultat.ouvrages) == 22
    assert depot.resultat.totaux["nb_lignes_chiffrees"] == 20


def test_la_page_embarque_les_commandes_de_l_atelier():
    charge = plateforme.construire(
        RACINE, [{"cle": "demo_sans_lots", "libelle": "Groupe scolaire", "note": ""}],
        mode_llm="offline")
    html = plateforme.ecrire_html(Path("/tmp") / "pl_atelier_check.html", charge).read_text(
        encoding="utf-8")
    for commande in ('data-atelier="envoyer"', 'data-atelier="rafraichir"',
                     'data-ouvrir=', 'id="atelier"', "/api/plateforme?dossier=",
                     "/api/plans/grandeur", "/api/jobs"):
        assert commande in html, commande
    assert "Poste de travail" in html
    # la page reste autonome : la seule adresse est celle de l'agent du poste
    assert "https://" not in html and "<script src" not in html and "@import" not in html
    assert '<a href="http' not in html and 'src="http' not in html
    assert [m for m in re.findall(r"http://[^\s\"'<>)]+", html)
            if not m.startswith("http://127.0.0.1:8000")] == []
