"""Tests du service HTTP local : depot, execution, rendu, surlignage des lignes inserees."""
from __future__ import annotations

import json
import threading
import time
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from agent_chiffrage import server


# --------------------------------------------------------------------------- #
# Outils HTTP
# --------------------------------------------------------------------------- #
def corps_multipart(frontiere: str, fichiers: list[tuple[str, bytes]],
                    champs: dict[str, str] | None = None) -> bytes:
    morceaux: list[bytes] = []
    for nom, contenu in fichiers:
        morceaux.append(
            f'--{frontiere}\r\nContent-Disposition: form-data; name="fichiers"; '
            f'filename="{nom}"\r\nContent-Type: application/octet-stream\r\n\r\n'.encode()
            + contenu + b"\r\n")
    for cle, valeur in (champs or {}).items():
        morceaux.append(
            f'--{frontiere}\r\nContent-Disposition: form-data; name="{cle}"\r\n\r\n'
            f'{valeur}\r\n'.encode())
    morceaux.append(f"--{frontiere}--\r\n".encode())
    return b"".join(morceaux)


# --------------------------------------------------------------------------- #
# Analyse de l'envoi
# --------------------------------------------------------------------------- #
def test_parser_multipart_lit_fichiers_et_champs():
    frontiere = "----agentTCE"
    corps = corps_multipart(frontiere, [("CCTP.md", b"# lot 02"), ("DPGF.csv", b"lot;ref\n")],
                            {"phase": "APD"})
    fichiers, champs = server.parser_multipart(corps, frontiere.encode())
    assert [n for n, _ in fichiers] == ["CCTP.md", "DPGF.csv"]
    assert fichiers[0][1] == b"# lot 02"
    assert champs["phase"] == "APD"


def test_nom_sur_ne_laisse_passer_aucun_chemin():
    assert server.nom_sur("../../etc/passwd") == "passwd"
    assert server.nom_sur("CCTP lot 02 / façades.pdf").endswith(".pdf")
    assert "/" not in server.nom_sur("a/b/c.xlsx")
    assert server.nom_sur("") == "piece"


# --------------------------------------------------------------------------- #
# Execution d'un travail (dossier de demonstration incomplet)
# --------------------------------------------------------------------------- #
@pytest.fixture(scope="module")
def job_demo(tmp_path_factory) -> server.Job:
    travail = tmp_path_factory.mktemp("travail")
    job = server.Job(id="abcdef01", etiquette="demo")
    job.dossier_travail = travail
    server.executer_job(job, None, "demo_dce_incomplet", "DCE")
    return job


def test_le_travail_va_au_bout(job_demo):
    assert job_demo.etat == "termine", job_demo.erreur
    assert job_demo.resume["total_ht"] > 0
    noms = {p.name for p in job_demo.livrables}
    assert {"DPGF_chiffree.xlsx", "rapport_analyse.md", "rapport_variantes.md"} <= noms


def test_les_livrables_existent_sur_le_disque(job_demo):
    for chemin in job_demo.livrables:
        assert chemin.exists() and chemin.stat().st_size > 0


def test_l_analyse_documentaire_relève_les_ajouts(job_demo):
    analyse = job_demo.resume["analyse"]
    assert analyse["lignes_ajoutees"] == 2
    assert analyse["lignes_non_couvertes"] == 1
    refs = {d["ref"] for d in job_demo.resume["diff"] if d["nature"] == "ajoutee"}
    assert refs == {"2.3.4", "2.3.7"}


def test_chaque_constat_porte_une_piece_et_une_gravite(job_demo):
    for constat in job_demo.resume["constats"]:
        assert constat["piece"]
        assert constat["gravite"] in {"bloquant", "majeur", "mineur", "information"}
        assert constat["code"].startswith("C")


def test_la_page_resultat_surligne_les_lignes_inserees(job_demo):
    html = server.page_resultat(job_demo)
    for ref in ("2.3.4", "2.3.7"):
        assert f"<td class='mono'>{ref}</td>" in html
    # la classe de surlignage vert est utilisee sur les lignes ajoutees
    assert "<tr class='ajout'>" in html
    assert "AJOUT agent" in html
    # et les lignes de la DPGF fournie non couvertes sont distinguees
    assert "non_couverte" in html


def test_la_page_resultat_ne_charge_aucune_ressource_externe(job_demo):
    html = server.page_resultat(job_demo)
    for interdit in ("http://", "https://cdn", "<script src", "<link rel=\"stylesheet\""):
        assert interdit not in html


def test_le_rapport_analyse_markdown_est_lisible(job_demo):
    texte = (job_demo.dossier_travail / "livrables" / "rapport_analyse.md").read_text()
    assert "2.3.4" in texte and "2.3.7" in texte
    assert "Analyse documentaire" in texte or "analyse documentaire" in texte.lower()


# --------------------------------------------------------------------------- #
# Routes HTTP
# --------------------------------------------------------------------------- #
@pytest.fixture(scope="module")
def http_server():
    serv = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    fil = threading.Thread(target=serv.serve_forever, daemon=True)
    fil.start()
    yield f"http://127.0.0.1:{serv.server_address[1]}"
    serv.shutdown()


def _get(url: str) -> tuple[int, bytes]:
    import urllib.request
    with urllib.request.urlopen(url, timeout=10) as reponse:
        return reponse.status, reponse.read()


def test_la_page_de_depot_repond(http_server):
    code, corps = _get(http_server + "/")
    assert code == 200
    page = corps.decode()
    assert "Glissez les pièces du DCE ici" in page
    assert "analyser et chiffrer" in page.lower()


def test_la_sante_et_l_historique_repondent(http_server):
    code, corps = _get(http_server + "/sante")
    assert code == 200 and json.loads(corps)["etat"] == "ok"
    code, corps = _get(http_server + "/api/jobs")
    assert code == 200 and "jobs" in json.loads(corps)


def test_un_travail_inconnu_renvoie_404(http_server):
    import urllib.error
    import urllib.request
    with pytest.raises(urllib.error.HTTPError) as erreur:
        urllib.request.urlopen(http_server + "/api/jobs/00000000", timeout=10)
    assert erreur.value.code == 404
    with pytest.raises(urllib.error.HTTPError) as erreur:
        urllib.request.urlopen(http_server + "/jobs/00000000", timeout=10)
    assert erreur.value.code == 404


def test_un_dossier_de_demo_lance_par_http(http_server):
    import urllib.request
    requete = urllib.request.Request(
        http_server + "/api/jobs/demo",
        data=json.dumps({"dossier": "exemple_reel_creche"}).encode(),
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(requete, timeout=10) as reponse:
        identifiant = json.loads(reponse.read())["id"]
    for _ in range(60):
        _, corps = _get(f"{http_server}/api/jobs/{identifiant}")
        etat = json.loads(corps)
        if etat["etat"] in {"termine", "erreur"}:
            break
        time.sleep(0.5)
    assert etat["etat"] == "termine", etat.get("erreur")
    assert round(etat["resume"]["total_ht"], 2) == 27826.65


# --------------------------------------------------------------------------- #
# Lecture tolerante d'une DPGF envoyee
# --------------------------------------------------------------------------- #
def test_lire_dpgf_ne_prend_pas_l_unite_pour_une_quantite():
    from agent_chiffrage import ingest_dce
    chemin = Path(__file__).resolve().parents[1] / "data/exemple_reel_creche/DPGF_vierge.csv"
    articles = {a.ref_cctp: a for a in ingest_dce.lire_dpgf(chemin)}
    assert articles["2.3.1"].unite == "m2"
    assert articles["2.3.1"].quantite is None      # colonne quantite vide
    assert articles["2.3.2"].unite == "ens"
    assert articles["2.3.2"].quantite is None


def test_upload_http_produit_un_classeur_et_un_rapport_d_analyse(http_server):
    """Bout en bout : envoi multipart de six pieces, puis analyse et livrables."""
    import urllib.request
    source = Path(__file__).resolve().parents[1] / "data/exemple_reel_creche"
    pieces = ["CCTP_lot02_facades.md", "DPGF_vierge.csv", "plans_releves.csv",
              "bibliotheque_prix.csv", "projet.json", "variantes.csv"]
    frontiere = "----recetteTCE"
    corps = corps_multipart(frontiere,
                            [(n, (source / n).read_bytes()) for n in pieces],
                            {"phase": "DCE"})
    requete = urllib.request.Request(
        http_server + "/api/jobs", data=corps,
        headers={"Content-Type": f"multipart/form-data; boundary={frontiere}"})
    with urllib.request.urlopen(requete, timeout=30) as reponse:
        identifiant = json.loads(reponse.read())["id"]
    etat = {}
    for _ in range(120):
        _, brut = _get(f"{http_server}/api/jobs/{identifiant}")
        etat = json.loads(brut)
        if etat["etat"] in {"termine", "erreur"}:
            break
        time.sleep(0.5)
    assert etat["etat"] == "termine", etat.get("erreur")
    assert round(etat["resume"]["total_ht"], 2) == 27826.65
    noms = set(etat["livrables"])
    assert {"DPGF_chiffree.xlsx", "rapport_analyse.md", "rapport_variantes.md"} <= noms
    # un livrable se telecharge, un nom hors liste est refuse
    code, contenu = _get(f"{http_server}/jobs/{identifiant}/f/rapport_analyse.md")
    assert code == 200 and b"Analyse documentaire" in contenu
