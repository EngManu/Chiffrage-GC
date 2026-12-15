"""Tests de la plateforme de réponse à un DCE — un seul fichier HTML.

Ce que ces tests protègent :
  1. la page est **un seul fichier autonome** : aucun `http://`, aucun script externe,
     aucune police distante — elle s'ouvre par double-clic, hors réseau ;
  2. les **huit étapes** suivent l'ordre d'une réponse à un DCE ;
  3. les **chiffres affichés sont ceux du pipeline** : la page ne recalcule rien à sa façon ;
  4. le **métré est embarqué** : plan en image, grandeurs, visas, regard sur la DPGF ;
  5. une ligne sans prix reste **sans prix** : la page n'invente jamais de montant.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from agent_chiffrage import plateforme

RACINE = Path(__file__).resolve().parents[1]
EXTERNES = ("https://", "<script src", "@import", "fonts.googleapis", "cdn.", "//cdn")
LOCAL_AUTORISE = "http://127.0.0.1:8000"      # l'agent du poste, jamais le réseau


def ressources_externes(html: str) -> list[str]:
    """Tout ce qui ferait sortir la page de la machine : en dehors de l'agent local."""
    trouvees = [motif for motif in EXTERNES if motif in html]
    trouvees += [url for url in re.findall(r"http://[^\s\"'<>)]+", html)
                 if not url.startswith(LOCAL_AUTORISE)]
    return trouvees


@pytest.fixture(scope="module")
def construction(tmp_path_factory):
    """Une construction réelle, réutilisée par tous les tests du module."""
    sortie = tmp_path_factory.mktemp("plateforme")
    definition = {"cle": "demo_sans_lots", "libelle": "Groupe scolaire",
                  "note": "dossier de test"}
    charge = plateforme.construire(RACINE, [definition], mode_llm="offline")
    chemin = plateforme.ecrire_html(sortie / "plateforme_dce.html", charge)
    return charge, chemin, chemin.read_text(encoding="utf-8")


def test_la_page_est_un_fichier_unique_sans_ressource_externe(construction):
    _, chemin, html = construction
    assert chemin.is_file() and chemin.stat().st_size > 100_000
    assert ressources_externes(html) == []
    # styles, script et données sont dans la page
    assert "<style>" in html and "<script>" in html
    assert 'type="application/json" id="donnees"' in html


def test_les_donnees_embarquees_sont_un_json_lisible(construction):
    _, _, html = construction
    debut = html.index('<script type="application/json" id="donnees">')
    debut = html.index(">", debut) + 1
    fin = html.index("</script>", debut)
    charge = json.loads(html[debut:fin])
    assert charge["dossiers"] and charge["catalogue"] and charge["glossaire"]


def test_les_huit_etapes_suivent_l_ordre_d_une_reponse_a_un_dce(construction):
    charge, _, html = construction
    libelles = [e["libelle"] for e in charge["etapes"]]
    assert libelles == ["Réception", "Pièces", "Analyse", "Métré", "Chiffrage",
                        "Variantes", "Offres et planning", "Documents"]
    numeros = [e["numero"] for e in charge["etapes"]]
    assert numeros == [str(i) for i in range(1, 9)]
    for libelle in libelles:
        assert libelle in html, libelle


def test_le_catalogue_complet_et_le_glossaire_sont_embarques(construction):
    charge, _, _ = construction
    assert len(charge["catalogue"]) >= 37
    codes = [c["code"] for c in charge["catalogue"]]
    assert codes[0] == "C01" and codes[-1] == "C39"
    assert {"C36", "C37", "C38", "C39"} <= set(codes)
    assert len(charge["glossaire"]) >= 20


def test_les_chiffres_affiches_sont_ceux_du_pipeline(construction):
    charge, _, _ = construction
    dossier = charge["dossiers"][0]
    assert dossier["total_ht"] == pytest.approx(745_267.67, abs=0.01)
    assert dossier["nb_ouvrages"] == len(dossier["dpgf"])
    assert sum(1 for l in dossier["dpgf"] if l["montant"] is not None) == dossier["nb_chiffrees"]
    assert dossier["nb_chiffrees"] + dossier["nb_non_chiffrees"] == dossier["nb_ouvrages"]
    # un prix connu sans quantité ne fabrique pas de montant : la quantité manque, elle,
    # et la ligne reste « à valider » tant que le métré ne l'a pas fournie
    sans_quantite = [l for l in dossier["dpgf"] if l["pu"] is not None and l["quantite"] is None]
    assert sans_quantite, "le dossier de démonstration doit garder une ligne prix sans quantité"
    assert all(l["montant"] is None for l in sans_quantite)


def test_aucun_montant_n_est_invente_sur_une_ligne_sans_prix(construction):
    charge, _, _ = construction
    for ligne in charge["dossiers"][0]["dpgf"]:
        if ligne["statut"] in ("a_valider", "chiffre_a_verifier"):
            continue
        if ligne["pu"] is None:
            assert ligne["montant"] is None, ligne["ref"]


def test_le_metre_est_embarque_avec_le_plan_et_les_grandeurs(construction):
    charge, _, _ = construction
    metre = charge["dossiers"][0]["metre"]
    assert len(metre["pages"]) == 1
    page = metre["pages"][0]
    assert page["largeur"] > 0 and page["hauteur"] > 0
    assert page["image"].startswith("data:image/")       # image dans la page, pas de lien
    assert len(page["locaux"]) == 9
    assert len(metre["grandeurs"]) == 36
    assert metre["validation"]["total"] == 36
    assert all(g["statut"] in plateforme.visa.STATUTS for g in metre["grandeurs"])
    for local in page["locaux"]:
        assert local["points"] and len(local["points"]) >= 3
        assert local["etat"] in plateforme.visa.STATUTS


def test_le_regard_sur_la_dpgf_est_calcule_sans_rien_reporter(construction):
    charge, _, _ = construction
    dossier = charge["dossiers"][0]
    regard = dossier["regard"]
    assert regard["seuil"] == 15.0
    assert regard["comparables"] >= 1 and regard["signalees"] >= 1
    ecarts = [l for l in dossier["metre"]["comparaison"] if l["statut"] == "écart à examiner"]
    assert ecarts and all(abs(l["ecart_pct"]) > 15 for l in ecarts)
    # la comparaison ne modifie pas la DPGF : les quantités y sont toujours celles du dossier
    assert dossier["nb_ouvrages"] == len(dossier["dpgf"])


def test_chaque_livrable_dit_a_quoi_il_sert(construction):
    charge, _, _ = construction
    livrables = charge["dossiers"][0]["livrables"]
    assert len(livrables) >= 15
    noms = {l["nom"] for l in livrables}
    assert {"DPGF_chiffree.xlsx", "note_plans.md", "metres_valides.csv",
            "comparaison_metres_dpgf.csv"} <= noms
    for livrable in livrables:
        assert livrable["role"] and len(livrable["role"]) > 15, livrable["nom"]
        assert livrable["octets"] >= 0


def test_un_dossier_sans_plan_ne_casse_pas_la_page(tmp_path):
    charge = plateforme.construire(
        RACINE, [{"cle": "exemple_dce", "libelle": "30 logements", "note": ""}],
        mode_llm="offline")
    chemin = plateforme.ecrire_html(tmp_path / "pl.html", charge)
    html = chemin.read_text(encoding="utf-8")
    assert chemin.is_file() and len(html) > 50_000
    assert charge["dossiers"][0]["metre"]["pages"] == []
    assert ressources_externes(html) == []


def test_la_page_indique_la_version_et_la_date_de_generation(construction):
    charge, _, html = construction
    assert charge["version"] == plateforme._version()
    assert f"plateforme de chiffrage TCE (v{charge['version']})" in html
    assert charge["genere"] in html
    assert re.search(r"\d{2}/\d{2}/\d{4} à \d{2}:\d{2}", charge["genere"])
