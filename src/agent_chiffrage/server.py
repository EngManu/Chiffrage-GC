"""Service HTTP local : televerser un DCE, recuperer le classeur et le rapport d'analyse.

Aucune dependance web : `http.server` de la bibliotheque standard. Le service sert une
page de depot, execute l'agent en tache de fond, puis affiche :

  1. une synthese (total HT, fourchette de phase, lignes inserees, incoherences) ;
  2. le **rapport d'analyse documentaire** : chaque incoherence localisee sur une piece
     (CCTP, plans, DPGF, croise) avec gravite et action ;
  3. la **DPGF** avec les lignes inserees par l'agent surlignees ;
  4. les **variantes** presentees (lignes ajoutees surlignees, ecart a l'offre de base) ;
  5. les **livrables** telechargeables (classeur formules, classeur valeurs, notes...).

Lancement :
    PYTHONPATH=src python3 -m agent_chiffrage.server --port 8000
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import threading
import time
import traceback
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from . import (execution, ingest_dce, metres_validation as visa, nomenclature,
               plateforme, plans, plans_ui, pipeline, ui)
from .core import num, pct
from .ui import e as _uji

RACINE = Path(__file__).resolve().parents[2]
PLANCHER_DOSSIERS = RACINE / "data"
DOSSIERS_DEMO = {
    "exemple_reel_creche": {
        "nom": "Crèche d'Arcis-sur-Aube — lot 02 façades",
        "detail": "Dossier réel Éduscol, DPGF complète : aucun ajout attendu, 8 quantités conformes au corrigé.",
        "variantes": "variantes.csv",
    },
    "demo_dce_incomplet": {
        "nom": "Dossier incomplet — démonstration des lignes insérées",
        "detail": "DPGF volontairement incomplète : 2 articles du CCTP absents de la DPGF, 1 ligne de DPGF sans article.",
        "variantes": None,
    },
    "demo_sans_lots": {
        "nom": "Groupe scolaire — CCTP livré sans découpage en lots",
        "detail": "CCTP unique et DPGF sans colonne lot : la nomenclature de référence 0 à 17 "
                  "est appliquée, un article reste « à rattacher » (lot 99).",
        "variantes": None,
    },
    "exemple_dce": {
        "nom": "30 logements + process CU/ECS — dossier générique",
        "detail": "14 lots, 57 ouvrages, anomalies volontaires (ECS sans volume, écart d'ITE, prix process non documentés).",
        "variantes": None,
    },
}
MAX_OCTETS = 80 * 1024 * 1024

# --------------------------------------------------------------------------- #
# Etat des travaux
# --------------------------------------------------------------------------- #
@dataclass
class Job:
    id: str
    etiquette: str
    etat: str = "recu"                 # recu | en_cours | termine | erreur
    etape: str = "en attente"
    avancement: int = 5
    message: str = ""
    cree_le: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))
    dossier_travail: Path | None = None
    livrables: list[Path] = field(default_factory=list)
    resume: dict = field(default_factory=dict)
    duree_s: float = 0.0
    erreur: str = ""

    def public(self) -> dict:
        return {"id": self.id, "etiquette": self.etiquette, "etat": self.etat,
                "etape": self.etape, "avancement": self.avancement, "message": self.message,
                "cree_le": self.cree_le, "duree_s": round(self.duree_s, 2),
                "resume": self.resume, "erreur": self.erreur,
                "livrables": [p.name for p in self.livrables]}


JOBS: dict[str, Job] = {}
VERROU = threading.Lock()


def _journal(job: Job, etape: str, avancement: int, message: str = "") -> None:
    with VERROU:
        job.etape, job.avancement = etape, min(avancement, 99)
        if message:
            job.message = message


# --------------------------------------------------------------------------- #
# Execution d'un travail
# --------------------------------------------------------------------------- #
def _racine_de_travail(job: Job) -> Path:
    """Fabrique une racine de projet isolee : data/<dossier> + referentiels."""
    racine = job.dossier_travail / "racine"
    (racine / "data").mkdir(parents=True, exist_ok=True)
    for source in ("bibliotheque", "referentiels"):
        cible = racine / "data" / source
        if not cible.exists() and (PLANCHER_DOSSIERS / source).exists():
            shutil.copytree(PLANCHER_DOSSIERS / source, cible)
    return racine


def executer_job(job: Job, dossier_source: Path | None, dossier_demo: str | None,
                 phase: str = "DCE") -> None:
    """Execute l'agent sur un depot (dossier_source) ou sur un dossier de demonstration."""
    debut = time.time()
    job.etat = "en_cours"
    try:
        racine = _racine_de_travail(job)
        cible = racine / "data" / "dossier"
        sortie = job.dossier_travail / "livrables"
        _journal(job, "lecture des pièces", 12)

        pieces, dpgf_fourni, avertissements = None, None, []
        if dossier_demo:
            shutil.copytree(PLANCHER_DOSSIERS / dossier_demo, cible, dirs_exist_ok=True)
            pieces = ingest_dce.decrire_pieces(cible)
        else:
            prep = ingest_dce.preparer_dossier(dossier_source, cible, phase=phase)
            pieces = prep.pieces
            dpgf_fourni = prep.dpgf_fourni
            avertissements = prep.avertissements
            if not prep.a_quantitatif:
                avertissements.append(
                    "aucun quantitatif de plans fourni : la DPGF est préparée, les quantités "
                    "sont à saisir dans la feuille Métré (tout se recalcule ensuite)")

        _journal(job, "décomposition du CCTP et métré", 30)
        compteur = {"n": 0}

        def progress(nom: str, resume: str) -> None:
            compteur["n"] += 1
            _journal(job, nom.lower(), 30 + min(6 * compteur["n"], 30), resume[:140])

        _journal(job, "chiffrage et contrôles", 62)
        execution_dossier = execution.executer_dossier(
            racine, "dossier", progress=progress, pieces=pieces, dpgf_fourni=dpgf_fourni,
            avertissements=avertissements, dossier_sortie=sortie)
        resultat, analyse = execution_dossier.resultat, execution_dossier.analyse
        _journal(job, "analyse documentaire et variantes", 88)

        # page autonome : un seul fichier, données embarquées, aucune ressource externe
        from . import rapport_interactif
        jeu = rapport_interactif.construire_jeu(job.etiquette, job.etiquette,
                                                "Exécution du service local",
                                                execution_dossier)
        rapport_interactif.ecrire_html(sortie / "rapport_interactif.html", [jeu])
        execution_dossier.chemins.append(sortie / "rapport_interactif.html")

        with VERROU:
            job.livrables = sorted(execution_dossier.chemins,
                                   key=lambda p: (not p.name.startswith("DPGF"), p.name))
            job.resume = execution.resume_detaille(
                resultat, analyse, execution_dossier.variantes,
                execution_dossier.comparaisons, execution_dossier.echeancier,
                execution_dossier.releve)
            job.etat, job.etape, job.avancement = "termine", "terminé", 100
            job.duree_s = time.time() - debut
    except Exception as exc:  # pragma: no cover - garde-fou de production
        with VERROU:
            job.etat = "erreur"
            job.etape = "échec"
            job.erreur = f"{exc.__class__.__name__} : {exc}"
            job.message = traceback.format_exc(limit=3)[-600:]
            job.duree_s = time.time() - debut


# --------------------------------------------------------------------------- #
# Rendu HTML
# --------------------------------------------------------------------------- #
def _slug(texte: str) -> str:
    """Ancre lisible : accents retires, espaces en tirets (« Relevé sur plans » -> releve-sur-plans)."""
    import unicodedata
    plat = unicodedata.normalize("NFKD", texte)
    plat = "".join(c for c in plat if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "-", plat.lower()).strip("-")


def _e(texte) -> str:
    return (str(texte if texte is not None else "")
            .replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


CSS = ui.CSS   # design system partagé (voir ui.py)
STATUTS = {"chiffre": "chiffré", "a_valider": "à valider",
           "chiffre_a_verifier": "chiffré à vérifier", "hors_cctp": "hors CCTP",
           "non_chiffre": "non chiffré", "fourchette": "fourchette seule"}


def _statut(code: str) -> str:
    return STATUTS.get(code, code.replace("_", " "))


def _badge(gravite: str) -> str:
    return f'<span class="badge b-{gravite}">{_e(gravite)}</span>'


PLAN_CACHE = RACINE / "out" / "jobs" / "_plans"


def dossier_de_cle(cle: str) -> Path | None:
    """Dossier source d'un relevé : dossier de démonstration ou travail déposé."""
    if not cle:
        return None
    if cle.startswith("job:"):
        base = RACINE / "out" / "jobs" / cle[4:] / "racine" / "data" / "dossier"
    else:
        base = PLANCHER_DOSSIERS / cle
    return base if base.is_dir() else None


# --------------------------------------------------------------------------- #
# Plateforme : liste des dossiers utilisables et charge JSON des huit étapes
# --------------------------------------------------------------------------- #
_PLATEFORME_CACHE: dict[str, tuple[str, dict]] = {}


def dossiers_locaux() -> list[dict]:
    """Les dossiers réellement présents dans `data/` (projet.json) — démos comprises."""
    trouves = []
    if not PLANCHER_DOSSIERS.is_dir():
        return trouves
    for dossier in sorted(PLANCHER_DOSSIERS.iterdir()):
        if not dossier.is_dir() or not (dossier / "projet.json").is_file():
            continue
        projet = {}
        try:
            projet = json.loads((dossier / "projet.json").read_text(encoding="utf-8"))
        except Exception:
            projet = {}
        annotations = plans.charger_annotations(dossier)
        trouves.append({
            "cle": dossier.name,
            "libelle": projet.get("nom") or dossier.name,
            "code": projet.get("code", ""),
            "phase": projet.get("phase", "DCE"),
            "source": "demo" if dossier.name in DOSSIERS_DEMO else "local",
            "plans": len(annotations),
            "grandeurs": sum(len(visa.GRANDEURS) for a in annotations for _ in a.locaux),
        })
    return trouves


def dossiers_jobs() -> list[dict]:
    """Les dossiers déposés par l'utilisateur et chiffrés (travaux terminés)."""
    trouves = []
    with VERROU:
        jobs = sorted(JOBS.values(), key=lambda j: j.cree_le, reverse=True)
        for job in jobs:
            if job.etat != "termine":
                continue
            trouves.append({
                "cle": f"job:{job.id}", "libelle": f"Travail déposé — {job.etiquette}",
                "code": job.id.upper(), "phase": "DCE", "source": "depot",
                "plans": len(plans.charger_annotations(
                    job.dossier_travail / "racine" / "data" / "dossier"))
                if job.dossier_travail else 0,
                "date": job.cree_le,
            })
    return trouves


def racine_de_cle(cle: str) -> tuple[Path, str] | None:
    """(racine d'exécution, nom du dossier sous data/) pour une clé de dossier."""
    if not cle:
        return None
    if cle.startswith("job:"):
        travail = RACINE / "out" / "jobs" / cle[4:] / "racine"
        return (travail, "dossier") if (travail / "data" / "dossier").is_dir() else None
    dossier = PLANCHER_DOSSIERS / cle
    return (RACINE, cle) if dossier.is_dir() else None


def libelle_de_cle(cle: str) -> str:
    if cle.startswith("job:"):
        job = JOBS.get(cle[4:])
        return f"Travail déposé — {job.etiquette}" if job else cle
    for infos in dossiers_locaux():
        if infos["cle"] == cle:
            return infos["libelle"]
    return cle


def charge_plateforme(cle: str) -> dict | None:
    """Charge complète de la page pour un dossier, mémorisée tant que le dossier ne change pas."""
    cible = racine_de_cle(cle)
    if cible is None:
        return None
    racine, nom = cible
    dossier = racine / "data" / nom
    try:
        marqueur = str(max((f.stat().st_mtime for f in dossier.rglob("*") if f.is_file()),
                           default=0.0))
    except OSError:
        marqueur = "0"
    if cle in _PLATEFORME_CACHE and _PLATEFORME_CACHE[cle][0] == marqueur:
        return _PLATEFORME_CACHE[cle][1]
    charge = plateforme.construire(
        racine, [{"cle": nom, "libelle": libelle_de_cle(cle), "note": ""}], mode_llm="offline")
    jeu = charge["dossiers"][0]
    jeu["cle"] = cle                       # la page garde la clé qui la ramène au serveur
    jeu["source"] = "depot" if cle.startswith("job:") else "local"
    jeu["racine"] = str(racine)
    _PLATEFORME_CACHE[cle] = (marqueur, charge)
    return charge


def livrables_de_cle(cle: str) -> dict[str, Path]:
    """Fichiers livrables d'un dossier, par nom : ce que la page peut télécharger."""
    if cle.startswith("job:"):
        job = JOBS.get(cle[4:])
        return {p.name: p for p in job.livrables} if job else {}
    cible = racine_de_cle(cle)
    if cible is None:
        return {}
    racine, nom = cible
    dossier = racine / "out" / "plateforme" / nom
    if not dossier.is_dir():
        return {}
    return {p.name: p for p in sorted(dossier.iterdir()) if p.is_file()}


_REGARD_CACHE: dict[str, tuple[float, object]] = {}


def resultat_pour_regard(dossier: Path):
    """Chiffrage du dossier, mémorisé : il sert au regard sur la DPGF, pas au métré.

    Le calcul complet du pipeline est coûteux ; le cache s'invalide dès que le dossier
    change (date du fichier le plus récent). Le résultat ne sert **qu'à comparer**.
    """
    try:
        marqueur = max((f.stat().st_mtime for f in dossier.rglob("*") if f.is_file()),
                       default=0.0)
    except OSError:
        marqueur = 0.0
    cle = str(dossier)
    if cle in _REGARD_CACHE and _REGARD_CACHE[cle][0] == marqueur:
        return _REGARD_CACHE[cle][1]
    try:
        resultat = pipeline.executer(RACINE, dossier=dossier.name, mode_llm="offline",
                                     verbeux=False)
    except Exception:
        resultat = None
    _REGARD_CACHE[cle] = (marqueur, resultat)
    return resultat


def dossiers_avec_plans() -> list[tuple[str, str]]:
    """Dossiers proposés dans le sélecteur : ceux qui contiennent un sous-dossier plans."""
    choix: list[tuple[str, str]] = []
    for cle, infos in DOSSIERS_DEMO.items():
        if plans.plans_du_dossier(PLANCHER_DOSSIERS / cle):
            choix.append((cle, infos["nom"]))
    base_jobs = RACINE / "out" / "jobs"
    if base_jobs.is_dir():
        for travail in sorted(base_jobs.iterdir(), reverse=True)[:12]:
            dossier = travail / "racine" / "data" / "dossier"
            if dossier.is_dir() and plans.plans_du_dossier(dossier):
                etiquette = JOBS[travail.name].etiquette if travail.name in JOBS else travail.name
                choix.append((f"job:{travail.name}", f"Travail déposé — {etiquette}"))
    return choix


def construire_page_plans(cle: str, nom_plan: str = "", page: int = 0,
                          bandeau: str = "") -> str:
    """Page de relevé prête à afficher, ou message d'explication."""
    dossier = dossier_de_cle(cle)
    if dossier is None:
        return page_message("Dossier introuvable",
                            "Ce dossier n'existe pas ou a été déplacé.", "/plans")
    fichiers = plans.plans_du_dossier(dossier)
    if not fichiers:
        return page_message(
            "Aucun plan dans ce dossier",
            "Déposez les plans (PDF, PNG, JPG) dans le sous-dossier « plans » du dossier, "
            "puis rechargez cette page.", "/plans")
    if not nom_plan or not any(f.name == nom_plan for f in fichiers):
        nom_plan = fichiers[0].name
    chemin = next(f for f in fichiers if f.name == nom_plan)

    analyse = plans.analyser_page(chemin, page)
    existante = None
    for a in plans.charger_annotations(dossier):
        if a.plan == nom_plan and a.page == page:
            existante = a
    echelle = existante.echelle if existante and existante.echelle else analyse.px_par_metre
    echelle_source = (existante.echelle_source if existante and existante.echelle_source
                      else (f"{analyse.echelle_lue} lue sur le plan" if analyse.echelle_lue else ""))
    donnees = {
        "dossier": cle,
        "plan": nom_plan,
        "page": page,
        "nb_pages": max(1, analyse.nb_pages),
        "types": {k: {"libelle": v["libelle"]} for k, v in plans.TYPES_LOCAUX.items()},
        "sols": plans.REVETEMENTS_SOL,
        "murs": plans.REVETEMENTS_MURS,
        "plafonds": plans.REVETEMENTS_PLAFOND,
        "equipements": plans.EQUIPEMENTS,
        "grandeurs": {cle: [libelle, unite]
                      for cle, (libelle, unite) in visa.GRANDEURS.items()},
        "propositions": analyse.propositions,
        "annotation": {
            "echelle": round(echelle, 3),
            "echelle_source": echelle_source,
            "notes": existante.notes if existante else "",
            "locaux": [{
                "id": l.id, "nom": l.nom, "type": l.type, "points": l.points,
                "hauteur": l.hauteur, "sol": l.sol, "murs": l.murs, "plafond": l.plafond,
                "plinthes": l.plinthes,
                "ouvertures": [o.__dict__ for o in l.ouvertures],
                "equipements": l.equipements, "commentaire": l.commentaire,
                "corrections": l.corrections, "validation": l.validation,
            } for l in (existante.locaux if existante else [])],
            "lineaires": [{
                "id": x.id, "nom": x.nom, "type": x.type, "points": x.points,
                "hauteur": x.hauteur, "commentaire": x.commentaire,
            } for x in (existante.lineaires if existante else [])],
        },
    }
    return plans_ui.page_plans(
        cle, nom_plan, page, donnees,
        dossiers_disponibles=dossiers_avec_plans(),
        plans_disponibles=[(f.name, 0) for f in fichiers],
        bandeau=bandeau)


def enregistrer_releve(dossier: Path, charge: dict) -> None:
    """Enregistre une page annotée et réécrit la note de caractéristiques."""
    annotation = plans.annotation_depuis_dict(charge)
    if not annotation.plan:
        raise ValueError("plan manquant")
    plans.enregistrer_annotation(dossier, annotation)
    # le chiffrage du dossier sert au **regard** sur la DPGF, jamais au métré lui-même
    plans.ecrire_livrables(RACINE / "out" / "plans" / dossier.name, dossier, dossier.name,
                           resultat_pour_regard(dossier))


def page_message(titre: str, texte: str, lien: str = "/", details: str = "") -> str:
    """Page de message : toujours un retour explicite, même sans JavaScript."""
    corps = f"""<main class="shell-narrow" style="padding-top:22px">
  {ui.fil_ariane([("Accueil", "/"), (titre, None)])}
  <div class="card" style="margin-top:16px">
    <h2>{ui.e(titre)}</h2>
    <p class="sub">{ui.e(texte)}</p>
    {details}
    <div class="actions" style="margin-top:18px">
      <a class="btn" href="{ui.e(lien)}">Revenir en arrière</a>
      <a class="btn ghost" href="/">Accueil</a>
      <a class="btn ghost" href="/guide">Guide</a>
    </div>
  </div>
</main>"""
    return ui.page(titre, corps)


def page_index() -> str:
    """Page d'accueil : comprendre en 30 secondes, puis déposer ou essayer."""
    demos = "".join(
        f"""<div class="tuile">
      <div class="t">{_e(d['nom'])}</div>
      <div class="d">{_e(d['detail'])}</div>
      <div class="actions" style="margin-top:14px">
        <a class="btn sm" href="/api/jobs/demo?dossier={cle}">Lancer cette démonstration</a>
      </div>
    </div>"""
        for cle, d in DOSSIERS_DEMO.items())

    corps = f"""
<section class="hero"><div class="shell">
  <span class="eyebrow">Prototype vérifiable · aucune ressource externe</span>
  <h1>Un DCE déposé, un chiffrage expliqué et vérifiable.</h1>
  <p class="accroche">L'agent lit le CCTP, mesure à partir du quantitatif de plans, chiffre
  avec des prix sourcés, puis contrôle la cohérence des pièces entre elles. Vous récupérez
  un classeur dont chaque total est une formule, et un rapport qui dit — en français —
  ce qui bloque, ce qui manque et ce qui reste à valider.</p>
  <div class="actions">
    <a class="btn light" href="#depot">Déposer un dossier</a>
    <a class="btn ligne" href="#demos">Voir une démonstration</a>
    <a class="btn ligne" href="/guide">Comprendre en 2 minutes</a>
  </div>
  <div class="gages">
    <span>Aucun prix inventé</span><span>Chaque quantité tracée</span>
    <span>Lignes ajoutées signalées</span><span>Fonctionne hors ligne</span>
  </div>
  <div class="vitrine">
    <div class="panneau">
      <div class="t">Ce que vous obtenez</div>
      <div class="v">4 lectures</div>
      <div class="n">total &amp; fourchette · analyse des pièces · DPGF comparée · livrables</div>
    </div>
    <div class="panneau">
      <div class="t">Exemple réel — crèche Éduscol, lot 02 façades</div>
      <div class="v">27 826,65 € HT</div>
      <div class="n">8 quantités sur 8 conformes au corrigé officiel · 120 €/m² · ± 5 %</div>
    </div>
  </div>
</div></section>

<main class="shell">

<section class="section" id="etapes">
  <div class="eyebrow-s">Comment ça marche</div>
  <h2>Trois étapes, aucune compétence technique</h2>
  <p class="sous">Vous n'avez pas besoin de connaître le vocabulaire du chiffrage : chaque
  écran explique ce qu'il montre, et le glossaire est en pied de page.</p>
  {ui.etapes_html([
      ("Déposez vos pièces",
       "CCTP, DPGF vierge, quantitatif de plans, bibliothèque de prix. Glissez-les dans la "
       "zone de dépôt — un seul fichier suffit pour commencer.", "vous"),
      ("L'agent analyse et chiffre",
       "Décomposition du CCTP, cadre de lots, rapprochement des prix, métré, contrôles "
       "croisés. Le déroulé s'affiche étape par étape, en quelques secondes.", "l'agent"),
      ("Vérifiez, corrigez, exportez",
       "Total et fourchette, points bloquants classés par gravité, DPGF comparée à la vôtre, "
       "classeur Excel et rapport à joindre à l'offre.", "vous"),
  ])}
</section>

<section class="section" id="depot">
  <div class="card">
    <h2>Déposer un dossier</h2>
    <p class="sub">Formats acceptés : <b>.pdf</b> (CCTP, plans), <b>.xlsx</b> / <b>.xls</b> /
    <b>.csv</b> (DPGF, variantes), <b>.csv</b> (quantitatif de plans, bibliothèque de prix),
    <b>.json</b> (paramètres du projet), <b>.md</b> / <b>.txt</b> (CCTP converti).
    Taille maximale : 80 Mo au total. Rien ne part sur internet : tout est calculé sur cette
    machine.</p>

    <form id="depot-form" method="post" action="/api/jobs" enctype="multipart/form-data">
      <label class="depot" id="depot" for="fichiers">
        <div class="big">Glissez les pièces du DCE ici</div>
        <div class="hint">ou cliquez pour parcourir vos fichiers — plusieurs fichiers acceptés</div>
        <input id="fichiers" name="fichiers" type="file" multiple
               style="position:absolute;width:1px;height:1px;opacity:0">
      </label>
      <ul class="files" id="liste"></ul>
      <div class="grid c2" style="margin-top:16px;align-items:end">
        <label class="champ">Phase du chiffrage — plus le dossier est avancé, plus la fourchette
          est serrée
          <select id="phase" name="phase" style="width:100%;margin-top:6px">
            <option value="DCE" selected>DCE — dossier définitif (± 5 %)</option>
            <option value="APD">APD — avant-projet détaillé (± 10 %)</option>
            <option value="APS">APS — esquisse (± 15 %)</option>
          </select>
        </label>
        <div class="actions">
          <button class="btn" type="submit" id="go" disabled>Analyser et chiffrer</button>
          <span class="muted" id="etat">aucun fichier déposé</span>
        </div>
      </div>
      <noscript><p class="note-bas" style="margin-top:14px">Le JavaScript est désactivé :
      le formulaire fonctionne quand même — cliquez sur « Analyser et chiffrer » après avoir
      choisi vos fichiers. Le bouton reste actif car le navigateur gère la sélection.</p>
      <style>#go{{opacity:1!important;cursor:pointer}}</style></noscript>
    </form>

    <div class="progress" id="barre" style="display:none"><i id="jauge"></i></div>
    <div class="muted" id="suivi" style="margin-top:8px"></div>
    <div class="muted" id="repli" style="margin-top:8px;display:none"></div>
  </div>
</section>

<section class="section" id="demos">
  <div class="eyebrow-s">Sans fichier sous la main</div>
  <h2>Quatre dossiers de démonstration</h2>
  <p class="sous">Exécutés en un clic, avec de vrais résultats : un dossier réel comparé au
  corrigé officiel, un DCE volontairement incomplet, un dossier sans découpage en lots, et un
  programme de 30 logements. Ces boutons sont de simples liens : ils fonctionnent même si le
  JavaScript est bloqué.</p>
  <div class="grid c2">{demos}</div>
</section>

<section class="section" id="plans-acces">
  <div class="card" style="display:flex;gap:18px;flex-wrap:wrap;align-items:center;
       justify-content:space-between;border-left:5px solid var(--primary)">
    <div style="flex:1;min-width:260px">
      <h2 style="margin:0 0 6px">Relever directement sur les plans</h2>
      <p class="muted" style="margin:0">Ouvrez un plan PDF, calibrez l’échelle, dessinez les
      pièces et les linéaires, ajoutez les ouvertures et les équipements. L’agent en tire une
      <b>note de caractéristiques</b> : surfaces, murs nets, plafonds, plinthes, dotations en
      éclairage, prises, sanitaires et ventilation — et la liste de ce qui reste à lever.</p>
    </div>
    <a class="btn primaire" href="/plans">Ouvrir le relevé sur plans</a>
  </div>
</section>

<section class="section" id="obtenir">
  <div class="eyebrow-s">Le résultat</div>
  <h2>Ce que vous récupérez, et pourquoi c'est vérifiable</h2>
  <div class="grid c3">
    {ui.tuile("Classeur Excel", "Métré, ressources et DPGF reliés par des formules : le total "
               "se recalcule sous vos yeux, ligne par ligne.")}
    {ui.tuile("Rapport d'analyse", "Les incohérences entre CCTP, plans et DPGF, localisées sur "
               "la pièce concernée, classées par gravité, avec l'action attendue.")}
    {ui.tuile("DPGF comparée", "Votre DPGF en regard de celle de l'agent : lignes ajoutées "
               "surlignées, quantités divergentes, lignes non couvertes.")}
    {ui.tuile("Variantes chiffrées", "Chaque solution alternative présentée avec son écart "
               "à l'offre de base, écart rattaché à la ligne concernée.")}
    {ui.tuile("Traçabilité du métré", "Chaque quantité renvoie aux éléments de plan qui la "
               "produisent : dimensions, déductions, taux de perte.")}
    {ui.tuile("Page autonome", "Un fichier HTML unique à envoyer à un collègue : il s'ouvre "
               "sans serveur et sans réseau.")}
    {ui.tuile("Comparaison d’offres", "Déposez les offres reçues : chacune est comparée à "
               "votre DPGF ligne à ligne, avec les lignes manquantes et les prix hors seuil.")}
    {ui.tuile("Échéancier prévisionnel", "La dépense mois par mois, avec le mois de pointe et "
               "le moment où 80 % du montant est engagé.")}
    {ui.tuile("Relevé sur plans PDF", "Dessinez les pièces et les linéaires <b>sur le plan "
               "lui-même</b> : surfaces, murs, plinthes, ouvertures et utilités en découlent, "
               "puis une note reprend tout, local par local.")}
  </div>
  <p class="note-bas" style="margin-top:16px"><b>La règle qui tient tout :</b> une ligne sans
  prix source ou sans quantité mesurable n'est jamais inventée. Elle est affichée, marquée
  « à valider » et volontairement exclue du total.</p>
</section>

{ui.personas_html()}

{ui.glossaire_html(limite=6, intro="Six mots pour lire le rapport sans être économiste. "
                   "Le glossaire complet est dans le guide.")}
<div class="actions" style="margin:-14px 0 30px"><a class="btn ghost sm" href="/guide#glossaire">
  Voir le glossaire complet</a></div>

{ui.faq_html(questions=ui.FAQ[:3])}

<section class="section" id="historique">
  <div class="card">
    <h2>Derniers travaux de cette session</h2>
    <p class="sub">Historique local, remis à zéro au redémarrage du service. Chaque travail
    garde ses livrables tant que le service tourne.</p>
    <div id="historique" class="muted">chargement…</div>
  </div>
</section>

</main>
<script>
var formulaire=document.getElementById('depot-form'), depot=document.getElementById('depot'),
    input=document.getElementById('fichiers'), liste=document.getElementById('liste'),
    etat=document.getElementById('etat'), go=document.getElementById('go'),
    barre=document.getElementById('barre'), jauge=document.getElementById('jauge'),
    suivi=document.getElementById('suivi'), repli=document.getElementById('repli');
var choix=[];

function rendre(){{
  liste.innerHTML = choix.map(function(f,i){{
    return '<li><span>'+f.name+'</span><span class="muted">'+Math.round(f.size/1024)+
      ' Ko &middot; <a href="#" onclick="retirer('+i+');return false">retirer</a></span></li>';
  }}).join('');
  etat.textContent = choix.length ? choix.length+' fichier(s) prêt(s)' : 'aucun fichier déposé';
  go.disabled = !choix.length;
}}
function ajouter(fs){{
  for (var i=0;i<fs.length;i++){{
    var f=fs[i];
    if (!choix.some(function(x){{return x.name===f.name && x.size===f.size;}})) choix.push(f);
  }}
  rendre();
}}
function retirer(i){{ choix.splice(i,1); rendre(); }}

input.addEventListener('change', function(e){{ ajouter(e.target.files); }});
['dragenter','dragover'].forEach(function(ev){{
  depot.addEventListener(ev, function(e){{ e.preventDefault(); depot.classList.add('hot'); }});
}});
['dragleave','drop'].forEach(function(ev){{
  depot.addEventListener(ev, function(e){{ e.preventDefault(); depot.classList.remove('hot'); }});
}});
depot.addEventListener('drop', function(e){{
  if (e.dataTransfer && e.dataTransfer.files.length) {{ ajouter(e.dataTransfer.files); e.preventDefault(); }}
}});

function echecReseau(message){{
  repli.style.display='block';
  repli.innerHTML = '<b>La requête n’a pas abouti.</b> '+message+'<br>Trois façons de '+
    'continuer : <a href="/">recharger la page</a>, utiliser les boutons de '+
    'démonstration (de simples liens), ou ouvrir <b>localhost:8000</b> directement '+
    'dans votre navigateur si vous passez par un aperçu proxifié.';
  go.disabled=false;
}}

formulaire.addEventListener('submit', function(ev){{
  if (!choix.length) return;
  ev.preventDefault();
  var donnees=new FormData();
  choix.forEach(function(f){{ donnees.append('fichiers', f, f.name); }});
  donnees.append('phase', document.getElementById('phase').value);
  go.disabled=true; barre.style.display='block'; jauge.style.width='8%';
  suivi.textContent='envoi…'; repli.style.display='none';
  fetch('/api/jobs', {{method:'POST', body:donnees, headers:{{'Accept':'application/json'}}}})
    .then(function(r){{ if(!r.ok) throw new Error('HTTP '+r.status); return r.json(); }})
    .then(function(j){{ if(j.id) suivre(j.id); else echecReseau('Réponse inattendue du service.'); }})
    .catch(function(err){{ echecReseau('('+err.message+')'); }});
}});

function suivre(id){{
  fetch('/api/jobs/'+id, {{headers:{{'Accept':'application/json'}}}})
    .then(function(r){{ return r.json(); }})
    .then(function(j){{
      barre.style.display='block'; jauge.style.width=j.avancement+'%';
      suivi.textContent=j.etape+(j.message?' — '+j.message:'');
      if (j.etat==='termine'){{ location.href='/jobs/'+id; return; }}
      if (j.etat==='erreur'){{ suivi.innerHTML='<b style="color:#b3261e">Échec :</b> '+j.erreur;
        go.disabled=false; return; }}
      setTimeout(function(){{ suivre(id); }}, 700);
    }})
    .catch(function(){{ location.href='/jobs/'+id; }});
}}

function historique(){{
  var box=document.getElementById('historique');
  fetch('/api/jobs', {{headers:{{'Accept':'application/json'}}}})
    .then(function(r){{ return r.json(); }})
    .then(function(js){{
      if (!js.jobs.length){{ box.textContent='aucun travail pour l’instant — lancez une démonstration ci-dessus'; return; }}
      var h='<div class="tableau"><table><thead><tr><th>Dossier</th><th>État</th>'+
            '<th class="n">Total HT</th><th class="n">Durée</th><th></th></tr></thead><tbody>';
      js.jobs.forEach(function(j){{
        var total=(j.resume&&j.resume.total_ht)
          ? Math.round(j.resume.total_ht).toLocaleString('fr-FR')+' &euro;' : '—';
        h+='<tr><td>'+j.etiquette+'</td><td>'+j.etat+'</td><td class="n">'+total+
           '</td><td class="n">'+j.duree_s+' s</td>'+
           '<td><a href="/jobs/'+j.id+'">ouvrir →</a></td></tr>';
      }});
      box.innerHTML=h+'</tbody></table></div>';
    }})
    .catch(function(){{
      box.innerHTML='historique indisponible depuis cet affichage — '+
        '<a href="/api/jobs">voir la liste JSON</a>, ou <a href="/">recharger</a>.';
    }});
}}
rendre();
historique();
</script>"""
    return ui.page("Agent économiste TCE — chiffrage et analyse de DCE", corps, actif="Accueil")


def page_guide() -> str:
    """Guide : ce que fait l'agent, comment lire les résultats, vocabulaire complet."""
    ancres = [("parcours", "Le parcours en 3 étapes"), ("lire", "Lire un résultat"),
              ("offres-recues", "Comparer les offres"), ("echeancier-guide", "Échéancier"),
              ("plans-guide", "Relever sur les plans"),
              ("regles", "Les règles de l'agent"), ("nomenclature", "Le découpage en lots"),
              ("glossaire", "Glossaire"), ("limites", "Ce qu'il ne fait pas"),
              ("faq", "Questions fréquentes"), ("deposer", "Déposer un dossier")]
    lire = [
        ("1. Le total et la fourchette", "Le total HT ne contient que les lignes chiffrées. "
         "La fourchette applique l'incertitude de la phase : c'est la plage dans laquelle "
         "l'offre doit tenir, pas une marge commerciale."),
        ("2. Les lignes à valider", "Tout ce qui n'a pas de prix source ou de quantité "
         "mesurable. Elles sont hors du total : si le nombre est élevé, le total est "
         "mécaniquement bas — c'est un signal, pas une bonne nouvelle."),
        ("3. Les points bloquants (badge rouge)", "Ils empêchent de répondre en l'état : "
         "prix manquant, quantité non mesurable, incohérence entre deux pièces."),
        ("4. La comparaison avec votre DPGF", "Si vous avez déposé une DPGF, l'agent indique "
         "les lignes qu'il ajoute (surlignées en vert), les quantités qui divergent et les "
         "lignes de votre DPGF qu'aucun article ne couvre."),
        ("5. Les variantes", "Des solutions alternatives chiffrées en regard de l'offre de "
         "base, avec l'écart de prix rattaché à la ligne concernée."),
        ("6. Le classeur", "Feuille Métré (le calcul des quantités), feuille Ressources (les "
         "prix), feuille DPGF (le chiffrage). Les trois sont reliées par des formules : "
         "changez une quantité, le total change."),
    ]
    cartes_lire = "".join(
        f'<div class="tuile"><div class="t">{_e(t)}</div><div class="d">{_e(d)}</div></div>'
        for t, d in lire)
    regles = [
        ("Aucun prix sans source", "Chaque prix provient d'une ligne de bibliothèque datée, "
         "ou d'un devis. À défaut, la ligne sort « à valider » et reste hors du total."),
        ("Aucune quantité inventée", "Une quantité n'existe que si une règle de métré "
         "s'applique à des éléments de plan nommés. Sinon, l'agent le dit (C10)."),
        ("Aucune incohérence lissée", "Un écart entre CCTP, plans et DPGF est signalé, jamais "
         "corrigé en silence. Les lignes ajoutées sont surlignées et repérables."),
        ("Rien après les formules", "Le classeur n'est jamais réécrit après le calcul : les "
         "formules et les valeurs restent vérifiables, et un contrôle compare les deux."),
        ("Le prix de vente n'est pas décidé", "Frais généraux et marge sont des hypothèses "
         "d'entreprise : l'agent calcule, l'économiste arbitre."),
        ("Le découpage du dossier fait foi", "Si le dossier fournit ses lots, ils sont "
         "conservés. La nomenclature 0–17 ne s'applique qu'en l'absence de découpage."),
    ]
    cartes_regles = "".join(
        f'<div class="tuile"><div class="t">{_e(t)}</div><div class="d">{_e(d)}</div></div>'
        for t, d in regles)
    nomen = "".join(
        f'<tr><td class="mono">{code}</td><td>{_e(libelle)}</td></tr>'
        for code, libelle in nomenclature.NOMENCLATURE_DEFAUT.items())
    corps = f"""
<main class="shell" style="padding-top:20px">
  {ui.fil_ariane([("Accueil", "/"), ("Guide", None)])}
  <div class="sommaire-layout" style="margin-top:16px">
    {ui.sommaire(ancres, "Dans ce guide")}
    <div>
      <div class="section">
        <div class="eyebrow-s">Mode d'emploi</div>
        <h1 style="font-size:26px;margin:0 0 8px">Comprendre l'agent, sans être du métier</h1>
        <p class="sous">Ce guide tient en une page : ce que fait l'agent, comment lire un
        résultat, les règles qu'il s'interdit, le vocabulaire, et ce qu'il ne sait pas faire.</p>
        <div class="actions">
          <a class="btn" href="/#depot">Déposer un dossier</a>
          <a class="btn ghost" href="/controles">Catalogue des contrôles</a>
        </div>
      </div>

      <section class="section" id="parcours">
        <div class="eyebrow-s">Le parcours</div>
        <h2>Ce qui se passe quand vous déposez un dossier</h2>
        <p class="sous">Neuf étapes, exécutées en quelques secondes, toutes tracées dans le
        journal d'exécution du travail.</p>
        <div class="card">
          <ol style="margin:0;padding-left:20px;font-size:13.5px;line-height:1.9">
            <li><b>Ingestion</b> — lecture des pièces (CCTP, DPGF, quantitatif de plans,
              bibliothèque de prix, paramètres). Une pièce illisible est signalée (C21).</li>
            <li><b>Décomposition</b> — chaque article du CCTP devient une ligne : désignation,
              unité, règle de mesurage.</li>
            <li><b>Cadre de lots</b> — le découpage du dossier est conservé ; sinon la
              nomenclature 0–17 s'applique.</li>
            <li><b>Rapprochement</b> — chaque article est rattaché à un prix de bibliothèque
              (score de confiance conservé).</li>
            <li><b>Métré</b> — les quantités sont calculées à partir des éléments de plan,
              avec déduction des ouvertures et taux de perte.</li>
            <li><b>Chiffrage</b> — déboursé sec, frais généraux, marge : le montant de chaque
              ligne, puis le total.</li>
            <li><b>Contrôles</b> — 26 vérifications croisées (catalogue complet en un clic).</li>
            <li><b>Livrables</b> — classeur formules, classeur valeurs, DPGF CSV, notes,
              rapports, traçabilité, journal.</li>
            <li><b>Vérification</b> — recalcul du classeur et comparaison au moteur, au
              centime : la preuve est jointe au dossier.</li>
          </ol>
        </div>
      </section>

      <section class="section" id="lire">
        <div class="eyebrow-s">Lire un résultat</div>
        <h2>Six réflexes pour lire le rapport</h2>
        <p class="sous">Dans l'ordre : c'est celui dans lequel un économiste ouvre un
        chiffrage.</p>
        <div class="grid c2">{cartes_lire}</div>
      </section>

      <section class="section" id="regles">
        <div class="eyebrow-s">Les garde-fous</div>
        <h2>Ce que l'agent s'interdit</h2>
        <p class="sous">Un chiffrage n'a de valeur que si ses limites sont explicites.</p>
        <div class="grid c2">{cartes_regles}</div>
      </section>

      <section class="section" id="nomenclature">
        <div class="eyebrow-s">Cadre de lots</div>
        <h2>La nomenclature de référence 0 à 17</h2>
        <p class="sous">Appliquée uniquement quand le dossier ne fournit aucun découpage
        (aucun titre de lot dans le CCTP, aucune colonne « lot » dans la DPGF, aucun découpage
        déclaré). Un article que rien ne rattache va au lot 99 « à rattacher » et l'analyse le
        signale.</p>
        <div class="tableau" style="max-width:560px"><table>
          <thead><tr><th>Code</th><th>Lot</th></tr></thead>
          <tbody>{nomen}</tbody></table></div>
      </section>

      <section class="section" id="offres-recues">
        <div class="eyebrow-s">Après la consultation</div>
        <h2>Quand les offres arrivent : comparer sans se tromper</h2>
        <p class="sous">Une offre moins chère est souvent une offre incomplète. L'agent
        compare chaque offre à sa propre DPGF, ligne à ligne, avant tout classement.</p>
        <div class="grid c2">
          <div class="tuile"><div class="t">1. Le périmètre d'abord</div>
            <div class="d">Une ligne de la DPGF non chiffrée n'est pas un prix nul : c'est un
            oubli présumé. L'offre est signalée (C29) et sort du classement.</div></div>
          <div class="tuile"><div class="t">2. Les unités ensuite</div>
            <div class="d">Si l'entreprise compte en ml ce que vous mesurez en m², aucune
            comparaison n'est possible : l'agent le dit (C31) au lieu de calculer un écart
            faux.</div></div>
          <div class="tuile"><div class="t">3. Les prix hors seuil</div>
            <div class="d">Au-delà de 40 % d'écart sur un prix unitaire, la ligne est listée
            avec les deux prix en regard (C30) : c'est une question à poser, pas une
            conclusion.</div></div>
          <div class="tuile"><div class="t">4. Le classement en dernier</div>
            <div class="d">Seules les offres comparables sont classées. Le choix final
            intègre la technique, les références et le planning, que l'agent ne lit pas.</div></div>
        </div>
        <div class="card" style="margin-top:16px">
          <h3>Format attendu</h3>
          <p class="sub">Un fichier par entreprise, dans un sous-dossier <code>offres/</code>
          du dossier déposé. CSV « ; » ou Excel, une ligne par article :</p>
          <pre class="mono" style="background:var(--surface-2);padding:12px;border-radius:10px;
               overflow:auto;font-size:12.5px">lot;ref_cctp;designation;unite;quantite;prix_unitaire
02;2.3.1;Echafaudage;m2;332,93;25,34</pre>
          <p class="note-bas">Les entêtes sont tolérants : <code>ref</code>,
          <code>reference</code>, <code>pu</code>, <code>prix</code>, <code>qte</code>,
          <code>libelle</code> sont acceptés. Le nom du fichier donne le nom de l'entreprise
          (<code>offre_batipose.csv</code> → « Batipose »).</p>
        </div>
      </section>

      <section class="section" id="echeancier-guide">
        <div class="eyebrow-s">Trésorerie</div>
        <h2>Échéancier : à quoi il sert, et ce qu'il n'est pas</h2>
        <p class="sous">Le chiffrage donne un montant ; l'échéancier donne le rythme de la
        dépense. Deux questions différentes, souvent confondues.</p>
        <div class="grid c2">
          <div class="tuile"><div class="t">Si vous avez un planning</div>
            <div class="d">Déposez <code>planning.csv</code>
            (<code>lot;mois_debut;duree_mois</code>) : il est utilisé tel quel, sans
            interprétation.</div></div>
          <div class="tuile"><div class="t">Si vous n'en avez pas</div>
            <div class="d">L'agent applique une hypothèse explicite : lots enchaînés dans
            l'ordre de leur code, durée proportionnelle au poids du lot, répartition
            uniforme. Elle est écrite en tête du document.</div></div>
        </div>
        <p class="note-bas" style="margin-top:14px">Ce que l'échéancier ne fait pas : pas de
        liens de dépendance, pas de chemin critique, pas d'actualisation des prix, pas de
        retenues de garantie ni de délais de paiement. Il répond à « combien part ce
        trimestre ? », pas à « quand coule-t-on le dallage ? ».</p>
      </section>


      <section class="section" id="plans-guide">
        <div class="eyebrow-s">Avant le chiffrage</div>
        <h2>Relever sur les plans : dessiner, puis lire la note</h2>
        <p class="sous">Quand le dossier contient des plans, le premier travail n'est pas de
        chiffrer : c'est de <b>relever</b>. L'agent ouvre le PDF, affiche la page, et vous
        dessinez dessus. Le PDF n'est jamais modifié : le relevé est un fichier à part,
        enregistré dans le dossier.</p>
        <div class="etapes">
          <div class="etape"><div class="num">1</div><h3>Calibrer l'échelle</h3>
            <p>Tracez un segment sur une cote connue (« 3,00 m » écrit sur le plan) et saisissez
            la longueur réelle. Sans échelle, l'agent refuse de calculer des surfaces (C32).</p>
            <span class="qui">vous</span></div>
          <div class="etape"><div class="num">2</div><h3>Dessiner les pièces</h3>
            <p>Un rectangle ou un polygone par local. L'agent propose les contours fermés qu'il
            lit dans le PDF : vous les acceptez, les renommez ou les ignorez. Rien n'est repris
            sans votre validation.</p><span class="qui">vous</span></div>
          <div class="etape"><div class="num">3</div><h3>Qualifier chaque local</h3>
            <p>Type (bureau, sanitaire, dortoir, circulation, local technique…), hauteur sous
            plafond, revêtements de sol, de murs et de plafond, et les ouvertures posées sur le
            local (portes, fenêtres).</p><span class="qui">vous</span></div>
          <div class="etape"><div class="num">4</div><h3>Relever les utilités</h3>
            <p>Points lumineux, prises, appareils sanitaires, points d'eau, bouches de
            ventilation, émetteurs de chauffage : ce que vous voyez sur le plan.</p>
            <span class="qui">vous</span></div>
          <div class="etape"><div class="num">5</div><h3>Lire la note</h3>
            <p>Surfaces, murs nets, plafonds, plinthes, dotations attendues, quantités par lot,
            et <b>la liste de ce qui manque</b>. Chaque ligne renvoie au local et à la règle de
            calcul.</p><span class="qui">l'agent</span></div>
        </div>
        <div class="grid c2" style="margin-top:14px">
          <div class="tuile"><div class="t">Ce que la note contient</div>
            <div class="d">Un tableau par local, le détail de chaque calcul, les besoins
            consolidés par lot de la nomenclature (11 sols, 12 peinture, 09 plafonds,
            15 électricité, 13 plomberie), et un export au format des relevés de plans.</div></div>
          <div class="tuile"><div class="t">Ce qu'elle ne fait pas</div>
            <div class="d">Elle ne donne pas la surface utile d'une norme de mesurage, ne déduit
            pas les épaisseurs de cloisons, ne remplace ni le métré d'exécution ni les pièces
            écrites du DCE. Les dotations sont des règles de repérage, écrites noir sur
            blanc.</div></div>
        </div>
        <div class="actions" style="margin-top:14px">
          <a class="btn primaire" href="/plans">Ouvrir le relevé sur plans</a>
          <a class="btn ghost" href="/controles#releve-sur-plans">Voir les contrôles C32 à C35</a>
        </div>
      </section>

      {ui.glossaire_html()}

      {ui.limites_html()}

      {ui.faq_html()}

      <section class="section" id="deposer">
        <div class="card">
          <h2>Déposer un dossier</h2>
          <p class="sub">Retour à la page d'accueil : la zone de dépôt, les quatre dossiers de
          démonstration et l'historique de la session.</p>
          <div class="actions">
            <a class="btn" href="/#depot">Aller au dépôt</a>
            <a class="btn ghost" href="/">Accueil</a>
          </div>
        </div>
      </section>
    </div>
  </div>
</main>"""
    return ui.page("Guide — comprendre l'agent économiste TCE", corps, actif="Guide")


def _badge_gravite(gravite: str) -> str:
    """Badge de gravité ; une gravité conditionnelle est dite telle quelle."""
    principale, _, seconde = gravite.partition(" /")
    return (ui.badge(principale.strip())
            + (f'<div class="muted" style="font-size:11px;margin-top:4px">ou {_e(seconde.strip())} '
               'selon le cas</div>' if seconde else ""))


def page_controles() -> str:
    """Catalogue des contrôles : la liste complète, sans avoir à lire le code."""
    par_famille = [
        ("Cohérence des pièces (CCTP / DPGF)", ["C01", "C02", "C13", "C27", "C28"]),
        ("Chiffrage et ratios", ["C03", "C04", "C05", "C06", "C16", "C20"]),
        ("Prix et rapprochement", ["C08", "C09", "C14", "C15"]),
        ("Quantités et unités", ["C10", "C11", "C25", "C26"]),
        ("Interfaces et clauses", ["C07", "C12", "C17"]),
        ("Pièces et données d'entrée", ["C21", "C22", "C23"]),
        ("Lignes produites par l'agent", ["C24"]),
        ("Offres reçues (v0.6)", ["C29", "C30", "C31"]),
        ("Relevé sur plans (v0.7)", ["C32", "C33", "C34", "C35"]),
        ("Métré modifiable et validé (v0.8)", ["C36", "C37", "C38", "C39"]),
    ]
    detail = {code: (intitule, detecte, gravite)
              for code, intitule, detecte, gravite in ui.CATALOGUE_CONTROLES}
    blocs = ""
    for famille, codes in par_famille:
        lignes = "".join(
            f'<tr><td class="mono"><b>{code}</b></td>'
            f'<td><b>{_e(detail.get(code, ("", "", ""))[0])}</b></td>'
            f'<td class="muted">{_e(detail.get(code, ("", "", ""))[1])}</td>'
            f'<td>{_badge_gravite(detail.get(code, ("", "", "", "mineur"))[2])}</td></tr>'
            for code in codes if code in detail)
        ancre_famille = _slug(famille.split("(")[0].strip())
        blocs += (f'<div class="card" id="{ancre_famille}" style="margin-bottom:16px">'
                  f'<h3>{_e(famille)}</h3>'
                  f'<div class="tableau"><table><thead><tr><th>Code</th><th>Contrôle</th>'
                  f'<th>Ce qu\'il détecte</th><th>Gravité</th></tr></thead>'
                  f'<tbody>{lignes}</tbody></table></div></div>')
    corps = f"""
<main class="shell" style="padding-top:20px">
  {ui.fil_ariane([("Accueil", "/"), ("Catalogue des contrôles", None)])}
  <div class="section" id="offres" style="margin-top:16px">
    <div class="eyebrow-s">Contrôles</div>
    <h1 style="font-size:26px;margin:0 0 8px">Les {len(ui.CATALOGUE_CONTROLES)} contrôles que l'agent exécute</h1>
    <p class="sous">Chaque point du rapport porte l'un de ces codes : vous pouvez donc savoir
    ce qui a été vérifié, ce qui ne l'a pas été, et pourquoi une ligne est bloquée. Les codes
    sont stables d'une version à l'autre.</p>
    <div class="actions">
      <a class="btn ghost" href="/guide">Guide</a>
      <a class="btn ghost" href="/#demos">Lancer une démonstration</a>
    </div>
  </div>
  {blocs}
</main>"""
    return ui.page("Catalogue des contrôles — agent économiste TCE", corps, actif="Contrôles")


def page_resultat(job: Job) -> str:
    r = job.resume
    fil = ui.fil_ariane([("Accueil", "/"), ("Travaux", "/#historique"),
                        (job.etiquette, None)])
    if job.etat != "termine":
        veille = ('<meta http-equiv="refresh" content="2">'
                  if job.etat != "erreur" else "")
        titre = "En cours : " + job.etape if job.etat != "erreur" else "Échec de l'exécution"
        if job.erreur:
            bloc_etat = ('<pre class="mono" style="white-space:pre-wrap;color:#b3261e">'
                         + _e(job.message) + "</pre>")
        else:
            bloc_etat = ('<div class="progress"><i style="width:' + str(job.avancement)
                         + '%"></i></div><p class="muted" style="margin-top:10px">'
                         "La page se rafraîchit toute seule toutes les 2 secondes : "
                         "aucun JavaScript n'est nécessaire.</p>")
        corps = f"""<main class="shell-narrow" style="padding-top:22px">
  {fil}
  <div class="card" style="margin-top:16px">
    <h2>{_e(titre)}</h2>
    <p class="sub">{_e(job.erreur) or _e(job.etape)}</p>
    {bloc_etat}
    <div class="actions" style="margin-top:18px">
      <a class="btn ghost" href="/">Retour à l'accueil</a>
      <a class="btn ghost" href="/#demos">Choisir une autre démonstration</a>
    </div>
  </div>
</main>"""
        return (f"""<!doctype html><html lang="fr"><head><meta charset="utf-8">
{veille}<title>{_e(job.etiquette)} — en cours</title><style>{ui.CSS}</style></head><body>
<div id="haut"></div>{ui.entete()}{corps}{ui.pied()}</body></html>""")

    st = r["analyse"]
    base = r["total_ht"]
    incert = r["incertitude_pct"]
    kpi_etat = "alert" if st["bloquants"] else ("ok" if not st["majeurs"] else "warn")
    valider = r["nb_non_chiffrees"]

    # --- état de santé du dossier : un feu tricolore et une phrase en français
    if r["nb_ouvrages"] == 0:
        sante = ("alert", "Rien n’a pu être lu dans les pièces déposées",
                 "Aucun ouvrage n’a été reconnu : le fichier est probablement un format non "
                 "pris en charge, une image sans texte, ou un PDF protégé. Les formats lus sont "
                 "listés dans le guide ; une extraction en .md ou .txt fonctionne toujours.")
    elif st["bloquants"]:
        sante = ("alert", f"Dossier non prêt à être chiffré en l’état — {st['bloquants']} point(s) bloquant(s)",
                 "Ces points empêchent une réponse fiable : prix introuvable, quantité non "
                 "mesurable, ou incohérence entre deux pièces. Ils sont détaillés plus bas, "
                 "code par code, avec l’action attendue.")
    elif r["nb_non_chiffrees"]:
        sante = ("warn", f"Chiffrage partiel — {r['nb_non_chiffrees']} ligne(s) à valider",
                 "Le total ne couvre que les lignes chiffrées. Les lignes à valider sont "
                 "affichées mais exclues du total : le montant réel sera plus élevé.")
    elif st["majeurs"]:
        sante = ("warn", f"Chiffrage complet, {st['majeurs']} point(s) majeur(s) à arbitrer",
                 "Toutes les lignes sont chiffrées ; les points majeurs signalent des écarts à "
                 "vérifier avant l’envoi de l’offre.")
    else:
        sante = ("ok", "Dossier cohérent : toutes les lignes sont chiffrées",
                 "Les pièces se recoupent et chaque quantité a une source. Il reste à valider "
                 "les hypothèses de prix de vente, qui ne sont jamais décidées par l’agent.")
    classe_constat = {"alert": "bloquant", "warn": "majeur", "ok": "ok"}[sante[0]]
    classe_badge = {"alert": "b-bloquant", "warn": "b-majeur", "ok": "b-ok"}[sante[0]]
    mot_badge = {"alert": "à corriger", "warn": "à vérifier", "ok": "prêt"}[sante[0]]
    bandeau_sante = (
        f'<div class="constat {classe_constat} etat-dossier" style="margin-top:16px">'
        f'<div class="t"><span class="badge {classe_badge}">{mot_badge}</span>'
        f'<b style="font-size:14.5px">{_e(sante[1])}</b></div>'
        f'<div class="msg">{_e(sante[2])}</div>'
        '<div class="act">Suite à donner : '
        '<a href="#analyse">lire les points d’analyse</a> · '
        '<a href="#livrables">télécharger le classeur</a> · '
        '<a href="/guide#lire">comprendre les indicateurs</a></div></div>')

    # --- KPI avec une phrase « en clair » sous chacun
    kpis = "".join([
        ui.kpi("Total HT des lignes chiffrées", f"{num(base)} €",
               f"phase {r['phase']} · déboursé sec + frais généraux + marge", "hl",
               "Le montant à comparer aux offres reçues. Il ne comprend pas les lignes "
               "à valider."),
        ui.kpi("Fourchette de phase",
               f"{num(base * (1 - incert / 100), 0)} – {num(base * (1 + incert / 100), 0)} €",
               f"incertitude ± {num(incert, 1)} % liée à l'avancement du dossier", "",
               "La plage dans laquelle l'offre doit tenir à ce stade. Plus le dossier est "
               "avancé, plus elle est serrée."),
        ui.kpi("Lignes chiffrées", f"{r['nb_chiffrees']} / {r['nb_ouvrages']}",
               f"{valider} à valider (hors total)",
               "warn" if valider else "ok",
               "Si le nombre de lignes à valider est élevé, le total est mécaniquement bas : "
               "c'est un signal, pas une économie."),
        ui.kpi("Lignes insérées dans la DPGF", str(st["lignes_ajoutees"]),
               "absentes de la DPGF fournie" if st["lignes_ajoutees"] else "DPGF du dossier complète",
               "warn" if st["lignes_ajoutees"] else "ok",
               "L'agent ajoute une ligne quand un article du CCTP n'a pas sa ligne dans votre "
               "DPGF. Elle est surlignée en vert."),
        ui.kpi("Points d'analyse", str(st["constats"]),
               f"{st['bloquants']} bloquants · {st['majeurs']} majeurs · {st['informations']} informations",
               kpi_etat,
               "Les bloquants empêchent de répondre en l'état. Les informations sont à lire, "
               "pas forcément à corriger."),
    ])

    # --- barre d'actions (toutes en liens simples)
    action_bar = f"""<div class="actions">
  <a class="btn sm" href="/jobs/{job.id}/f/DPGF_chiffree.xlsx">Télécharger le classeur</a>
  <a class="btn ghost sm" href="/jobs/{job.id}/f/rapport_analyse.md">Rapport d'analyse</a>
  <a class="btn ghost sm" href="/jobs/{job.id}/f/rapport_interactif.html">Page autonome</a>
  <a class="btn ghost sm" href="javascript:window.print()">Imprimer / PDF</a>
  <a class="btn ghost sm" href="/">Nouveau dossier</a>
</div>"""

    lignes_pieces = "".join(
        f"<tr><td>{_e(p['nom'])}</td><td>{_e(p['type'])}</td>"
        f"<td class='n'>{p['octets'] / 1024:.0f} Ko{f' · {p['pages']} p.' if p['pages'] else ''}</td>"
        f"<td>{'oui' if p['lisible'] else '<span class=\"badge b-majeur\">non</span>'}</td>"
        f"<td class='muted'>{_e((p['extrait'] or p['avertissement'] or '')[:160])}</td></tr>"
        for p in r["pieces"])

    if len(r["constats"]) <= 18:
        constats = "".join(
            f"""<div class="constat {c['gravite']}">
            <div class="t">{ui.badge(c['gravite'])}<span class="badge b-neutre">{_e(c['code'])}</span>
            <span class="piece">{_e(c['piece'])}</span></div>
            <div class="msg">{_e(c['constat'])}</div>
            {f'<div class="det">{_e(c["detail"])}</div>' if c['detail'] and c['detail'] != c['action'] else ''}
            {f'<div class="act">Action attendue : {_e(c["action"])}</div>' if c['action'] else ''}
            </div>""" for c in r["constats"])
    else:
        groupes: dict[tuple, list] = {}
        for c in r["constats"]:
            groupes.setdefault((c["code"], c["gravite"], c["piece"]), []).append(c)
        lignes_g = []
        for (code, gravite, piece), membres in sorted(
                groupes.items(), key=lambda kv: ({"bloquant": 0, "majeur": 1, "mineur": 2,
                                                 "information": 3}[kv[0][1]], kv[0][0], kv[0][2])):
            exemple = membres[0]
            action = next((m["action"] for m in membres if m["action"]), "")
            lignes_g.append(
                f"<tr><td>{ui.badge(gravite)}</td><td class='mono'>{_e(code)}</td>"
                f"<td>{_e(piece)}</td><td class='n'><b>{len(membres)}</b></td>"
                f"<td class='muted'>{_e(exemple['constat'][:120])}</td>"
                f"<td class='muted'>{_e(action[:90])}</td></tr>")
        constats = (
            f'<p class="muted" style="margin:0 0 10px">Ce dossier produit {len(r["constats"])} '
            f'points d\'analyse : ils sont regroupés par code et par pièce, la liste complète '
            f'étant dans <a href="/jobs/{job.id}/f/rapport_analyse.md">rapport_analyse.md</a>.</p>'
            '<div class="tableau court"><table><thead><tr><th>Gravité</th><th>Code</th><th>Pièce</th>'
            '<th class="n">Points</th><th>Exemple</th><th>Action attendue</th></tr></thead>'
            f'<tbody>{"".join(lignes_g)}</tbody></table></div>')

    def classe(nature):
        return {"ajoutee": "ajout", "non_couverte": "non-couverte",
                "quantite": "modifiee", "unite": "modifiee"}.get(nature, "")

    lignes_diff = "".join(
        f"<tr class='{classe(d['nature'])}'><td class='mono'>{_e(d['ref'])}</td>"
        f"<td>{_e(d['designation'])}</td>"
        f"<td>{'<span class=\"badge b-ajout\">AJOUT agent</span>' if d['nature'] == 'ajoutee' else _e(d['nature'])}</td>"
        f"<td class='n'>{num(d['qte_fournie']) if d['qte_fournie'] is not None else '—'}</td>"
        f"<td class='n'>{num(d['qte_agent']) if d['qte_agent'] is not None else '—'}</td>"
        f"<td class='n'>{num(d['ecart']) if d['ecart'] is not None else ''}</td>"
        f"<td class='n'>{pct(d['ecart_pct']) if d['ecart_pct'] is not None else ''}</td>"
        f"<td class='n'>{num(d['montant']) if d['montant'] else ''}</td>"
        f"<td class='muted'>{_e((d['commentaire'] or '')[:90])}</td></tr>" for d in r["diff"])

    ajouts = {d["ref"] for d in r["diff"] if d["nature"] == "ajoutee"}
    lignes_dpgf = "".join(
        f"<tr class='{'ajout' if d['ref'] in ajouts else ''}'><td>{_e(d['lot'])}</td>"
        f"<td class='mono'>{_e(d['ref'])}</td><td>{_e(d['designation'])}</td>"
        f"<td>{_e(d['unite'])}</td>"
        f"<td class='n'>{num(d['quantite']) if d['quantite'] is not None else '—'}</td>"
        f"<td class='n'>{num(d['pu']) if d['pu'] else '—'}</td>"
        f"<td class='n'>{num(d['montant']) if d['montant'] else '—'}</td>"
        f"<td><span class='badge b-{'ajout' if d['ref'] in ajouts else ('majeur' if d['statut'] != 'chiffre' else 'information')}'>"
        f"{_e(_statut(d['statut']))}</span></td>"
        f"<td class='muted'>{_e((d['source'] or '')[:70])}</td></tr>" for d in r["dpgf"])

    blocs_variantes = ""
    for v in r.get("variantes_detail", []):
        lignes = "".join(
            f"<tr class='{'ajout' if l['nature'] == 'ajoutee' else ('modifiee' if l['nature'] == 'substituee' else 'non-couverte')}'>"
            f"<td class='mono'>{_e(l['ref'])}</td><td>{_e(l['designation'])}</td>"
            f"<td>{'<span class=\"badge b-ajout\">AJOUT variante</span>' if l['nature'] == 'ajoutee' else _e(l['nature'])}</td>"
            f"<td class='n'>{num(l['quantite']) if l['quantite'] is not None else '—'}</td>"
            f"<td class='n'>{num(l['pu_base']) if l['pu_base'] else '—'}</td>"
            f"<td class='n'>{num(l['pu_variante']) if l['pu_variante'] else '—'}</td>"
            f"<td class='n'>{num(l['montant_base']) if l['montant_base'] else '—'}</td>"
            f"<td class='n'>{num(l['montant_variante']) if l['montant_variante'] else '—'}</td>"
            f"<td class='n'><b>{num(l['ecart'])}</b></td>"
            f"<td class='muted'>{_e((l['commentaire'] or '')[:70])}</td></tr>" for l in v["lignes"])
        blocs_variantes += f"""<div style="margin-bottom:22px">
        <div style="display:flex;gap:12px;align-items:baseline;flex-wrap:wrap">
          <h3 style="margin:0;font-size:15px">{_e(v['libelle'])}</h3>
          <span class="badge b-neutre">{_e(v['code'])}</span>
          <span class="badge {'b-majeur' if v['ecart_ht'] > 0 else 'b-ajout'}">
            {num(v['total_ht'])} € · {num(v['ecart_ht'])} € ({pct(v['ecart_pct'])})</span>
        </div>
        {f'<p class="sub" style="margin:8px 0 12px">{_e(v["description"])}</p>' if v['description'] else ''}
        <div class="tableau court"><table><thead><tr><th>Réf.</th><th>Désignation</th><th>Nature</th>
        <th class="n">Qté</th><th class="n">P.U. base</th><th class="n">P.U. variante</th>
        <th class="n">Montant base</th><th class="n">Montant variante</th><th class="n">Écart</th>
        <th>Commentaire</th></tr></thead><tbody>{lignes}</tbody></table></div></div>"""
    if not blocs_variantes:
        blocs_variantes = ('<p class="muted">Aucune variante définie pour ce dossier. Déposez un '
                           '<b>variantes.csv</b> avec le DCE pour en présenter.</p>')

    liste_livrables = "".join(
        f'<li style="display:flex;justify-content:space-between;gap:12px;padding:8px 0;'
        f'border-bottom:1px solid var(--line-2)">'
        f'<a href="/jobs/{job.id}/f/{_e(p.name)}">{_e(p.name)}</a>'
        f'<span class="muted">{p.stat().st_size / 1024:.0f} Ko</span></li>' for p in job.livrables)

    if r["diff"]:
        section_diff = (
            '<div class="card"><h2>DPGF fournie → DPGF produite</h2>'
            '<p class="sub">Les lignes <span class="badge b-ajout">AJOUT agent</span> sont '
            "absentes de la DPGF du dossier : elles sont insérées par l’agent et signalées "
            'comme telles.</p><div class="tableau court"><table><thead><tr><th>Réf.</th>'
            '<th>Désignation</th><th>Nature</th><th class="n">Qté fournie</th>'
            '<th class="n">Qté agent</th><th class="n">Écart</th><th class="n">Écart %</th>'
            '<th class="n">Montant agent</th><th>Commentaire</th></tr></thead><tbody>'
            + lignes_diff + "</tbody></table></div></div>")
    else:
        section_diff = (
            '<div class="card"><h2>Pas de DPGF fournie</h2><p class="muted">Sans DPGF du '
            "dossier, il n’y a pas de comparaison possible. Déposez la DPGF pour obtenir le "
            "diff et le surlignage des lignes insérées.</p></div>")

    ancres = [("synthese", "Synthèse"), ("lecture", "Comment lire ce rapport"),
              ("analyse", "Analyse documentaire"), ("pieces", "Pièces reçues"),
              ("diff", "DPGF comparée"), ("dpgf", "DPGF chiffrée"),
              ("variantes", "Variantes"), ("livrables", "Livrables")]
    # --- offres reçues : comparaison a la DPGF de l'agent (v0.6)
    offres = r.get("offres") or []
    classes_verdict = {"comparable": "b-ok", "à examiner": "b-majeur", "haute": "b-majeur",
                       "anormalement basse": "b-bloquant", "non comparable": "b-bloquant"}
    if offres:
        lignes_offres = ""
        for o in offres:
            lignes_offres += (
                f"<tr><td><b>{_e(o['entreprise'])}</b>"
                f"<div class='muted' style='font-size:11px'>{_e(o['fichier'])}</div></td>"
                f"<td class='n'>{num(o['total_ht'])} €</td>"
                f"<td class='n'>{num(o['ecart_ht'])} €</td>"
                f"<td class='n'>{pct(o['ecart_pct'])}</td>"
                f"<td><span class='badge {classes_verdict.get(o['verdict'], 'b-neutre')}'>"
                f"{_e(o['verdict'])}</span></td>"
                f"<td class='n'>{o['nb_absentes']}</td>"
                f"<td class='n'>{o['nb_aberrantes']}</td>"
                f"<td class='n'>{o['rang'] or '—'}</td></tr>")
            divergentes = o.get("lignes") or []
            if divergentes:
                lignes_offres += (
                    f"<tr><td colspan='8' style='background:var(--surface-2)'>"
                    f"<details><summary style='cursor:pointer;font-size:12.5px'>"
                    f"{len(divergentes)} ligne(s) à examiner pour {_e(o['entreprise'])} — "
                    f"{_e(o['commentaire'])}</summary>"
                    "<div class='tableau court' style='margin-top:10px'><table><thead><tr>"
                    "<th>Réf.</th><th>Désignation</th><th class='n'>P.U. agent</th>"
                    "<th class='n'>P.U. offre</th><th class='n'>Écart</th>"
                    "<th>Nature</th><th>Ce que ça veut dire</th></tr></thead><tbody>"
                    + "".join(
                        f"<tr><td class='mono'>{_e(l['ref'])}</td>"
                        f"<td>{_e(l['designation'][:70])}</td>"
                        f"<td class='n'>{num(l['pu_agent'])}</td>"
                        f"<td class='n'>{num(l['pu_offre'])}</td>"
                        f"<td class='n'>{num(l['ecart'])}</td>"
                        f"<td>{_e(l['nature'])}</td>"
                        f"<td class='muted'>{_e(l['commentaire'])}</td></tr>"
                        for l in divergentes)
                    + "</tbody></table></div></details></td></tr>")
        classement = [o for o in offres if o["rang"]]
        phrase = ("Aucune offre n'est classée : aucune n'est comparable en l'état."
                  if not classement else
                  f"Classement des offres comparables : {len(classement)}. "
                  "Une offre incomplète n'est jamais « la moins chère » : elle est écartée du "
                  "classement et signalée.")
        section_offres = (
            '<div class="card"><h2>Offres reçues — comparaison à la DPGF</h2>'
            f'<p class="sub">{_e(phrase)}</p>'
            '<div class="tableau ajuste"><table><thead><tr><th>Entreprise</th>'
            '<th class="n">Total HT</th><th class="n">Écart / agent</th>'
            '<th class="n">Écart %</th><th>Verdict</th><th class="n">Lignes manquantes</th>'
            '<th class="n">Prix hors seuil</th><th class="n">Rang</th></tr></thead>'
            f'<tbody>{lignes_offres}</tbody></table></div>'
            '<p class="note-bas" style="margin-top:12px">Le verdict porte sur la <b>forme</b> '
            "de l’offre (périmètre, unités, cohérence des prix), jamais sur la valeur "
            "technique de l’entreprise. <a href='/controles#offres'>Voir les contrôles "
            "C29 à C31</a>.</p></div>")
    else:
        section_offres = (
            '<div class="card"><h2>Offres reçues — comparaison à la DPGF</h2>'
            '<p class="muted">Aucune offre n’a été déposée avec ce dossier. Déposez les offres '
            'dans un sous-dossier <code>offres/</code> (un fichier par entreprise, CSV ’;’ ou '
            'Excel : <code>ref_cctp;designation;unite;quantite;prix_unitaire</code>) : l’agent '
            'compare alors chaque offre à sa DPGF, ligne à ligne, et signale les lignes '
            'manquantes comme les prix hors seuil.</p>'
            '<p class="note-bas">Un dossier de démonstration en contient trois : '
            '<a href="/#demos">crèche d’Arcis-sur-Aube, lot 02</a>.</p></div>')

    # --- echeancier previsionnel (v0.6)
    ech = r.get("echeancier") or {}
    mois = ech.get("mois") or []
    if mois:
        maximum = max((m["montant"] for m in mois), default=0.0) or 1.0
        largeur, hauteur, ecart = 26, 120, 8
        barres = "".join(
            f"<rect x='{i * (largeur + ecart)}' y='{hauteur - (m['montant'] / maximum) * hauteur:.1f}' "
            f"width='{largeur}' height='{(m['montant'] / maximum) * hauteur:.1f}' "
            f"fill='#2f6fed' rx='3'><title>M{m['mois']} : {num(m['montant'])} €</title></rect>"
            f"<text x='{i * (largeur + ecart) + largeur / 2}' y='{hauteur + 14}' "
            f"font-size='10' text-anchor='middle' fill='#5b6b7d'>M{m['mois']}</text>"
            for i, m in enumerate(mois))
        largeur_svg = len(mois) * (largeur + ecart)
        lignes_mois = "".join(
            f"<tr><td>M{m['mois']}</td><td class='n'>{num(m['montant'])} €</td>"
            f"<td class='n'>{num(m['cumul'])} €</td><td class='n'>{pct(m['part_pct'])}</td>"
            f"<td class='n'>{pct(m['cumul_pct'])}</td></tr>" for m in mois)
        pic, m80 = ech.get("mois_pic") or {}, ech.get("mois_80") or {}
        section_echeancier = f"""<div class="card">
  <h2>Échéancier prévisionnel</h2>
  <p class="sub">Répartition du montant dans le temps — <b>{_e(ech.get('source', ''))}</b>.
  {_e(ech.get('note', ''))}</p>
  <div class="grid c3" style="margin:14px 0">
    <div class="tuile"><div class="t">Durée de la dépense</div>
      <div class="v" style="font-size:20px;font-weight:700">{ech.get('duree_mois', 0)} mois</div>
      <div class="d">{num(ech.get('total_ht', 0))} € HT répartis</div></div>
    <div class="tuile"><div class="t">Mois de plus forte dépense</div>
      <div class="v" style="font-size:20px;font-weight:700">M{pic.get('mois', '—')}</div>
      <div class="d">{num(pic.get('montant', 0))} € sur ce mois</div></div>
    <div class="tuile"><div class="t">80 % de la dépense atteints</div>
      <div class="v" style="font-size:20px;font-weight:700">M{m80.get('mois', '—')}</div>
      <div class="d">cumul {pct(m80.get('cumul_pct', 0))}</div></div>
  </div>
  <svg viewBox="0 0 {largeur_svg + 10} {hauteur + 22}" width="100%"
       style="max-width:{largeur_svg + 10}px;height:auto;display:block;margin:0 auto 12px"
       role="img" aria-label="Dépense mensuelle prévisionnelle">{barres}</svg>
  <div class="tableau" style="max-width:620px;margin:0 auto"><table><thead><tr>
    <th>Mois</th><th class="n">Montant HT</th><th class="n">Cumul HT</th>
    <th class="n">Part</th><th class="n">Cumul %</th></tr></thead>
    <tbody>{lignes_mois}</tbody></table></div>
  <p class="note-bas" style="margin-top:12px">Un échéancier n'est pas un planning : il ne
  modélise ni les dépendances entre lots, ni les retenues de garantie, ni les délais de
  paiement. Déposez un <code>planning.csv</code> (<code>lot;mois_debut;duree_mois</code>)
  pour remplacer l'hypothèse par votre calendrier. Le fichier est livré :
  <a href="/jobs/{job.id}/f/echeancier_previsionnel.csv">echeancier_previsionnel.csv</a>.</p>
</div>"""
    else:
        section_echeancier = (
            '<div class="card"><h2>Échéancier prévisionnel</h2>'
            '<p class="muted">Aucun montant chiffré : la répartition dans le temps n’a pas '
            'de sens tant que des lignes restent à valider.</p></div>')

    releve = r.get("releve_plans") or {}
    bloc_validation_plans = ""
    if releve.get("nb_locaux"):
        val = releve.get("validation") or {}
        regard = releve.get("regard") or {}
        bloc_validation_plans = (
            '<p class="muted" style="margin-top:8px">Métré soumis à validation : '
            f'<b>{val.get("validees", 0)} / {val.get("total", 0)}</b> grandeur(s) validée(s) '
            f'({num(val.get("part_validee", 0), 1)} %). '
            'Le métré relevé <b>n’entre pas</b> dans la DPGF : il est mis en regard. '
            f'Au regard : {regard.get("comparables", 0)} couple(s) lot/unité comparable(s), '
            f'dont <b>{regard.get("signalees", 0)}</b> écart(s) de plus de '
            f'{num(regard.get("seuil", 15), 0)} % à instruire.</p>'
            if regard else
            '<p class="muted" style="margin-top:8px">Métré soumis à validation : '
            f'<b>{val.get("validees", 0)} / {val.get("total", 0)}</b> grandeur(s) validée(s) '
            f'({num(val.get("part_validee", 0), 1)} %).</p>')
    if releve.get("nb_locaux"):
        lignes_locaux = "".join(
            f"<tr><td><b>{_e(l['nom'])}</b><div class='muted' style='font-size:11px'>"
            f"{_e(l['plan'])} · p.{l['page']}</div></td>"
            f"<td>{_e(l['type'])}</td>"
            f"<td class='n'>{num(l['surface'])}</td>"
            f"<td class='n'>{num(l['perimetre'])}</td>"
            f"<td class='n'>{num(l['hauteur'])}</td>"
            f"<td class='n'>{num(l['murs'])}</td>"
            f"<td class='n'>{num(l['plafond'])}</td>"
            f"<td class='n'>{num(l['plinthes'])}</td>"
            f"<td class='n'>{l['portes']} / {l['fenetres']}</td></tr>"
            for l in releve.get("locaux", []))
        lots = "".join(
            f"<tr><td class='mono'>{_e(lot)}</td><td>{_e(unite)}</td>"
            f"<td class='n'>{num(quantite)}</td></tr>"
            for lot, unites in sorted((releve.get("par_lot") or {}).items())
            for unite, quantite in sorted(unites.items()))
        manquants = "".join(
            f"<tr><td><b>{_e(m['local'])}</b></td><td class='mono'>{_e(m['lot'])}</td>"
            f"<td>{_e(m['besoin'])}</td><td class='n'>{num(m['quantite'])}</td>"
            f"<td>{_e(m['unite'])}</td><td class='muted'>{_e(m['regle'])}</td></tr>"
            for m in releve.get("manquants", []))
        bloc_manquants = (f"""<h3 style="margin-top:18px">Ce que le plan n'a pas encore dit</h3>
  <div class="tableau court"><table><thead><tr><th>Local</th><th>Lot</th><th>Besoin</th>
    <th class="n">Quantité</th><th>Unité</th><th>Pourquoi</th></tr></thead>
    <tbody>{manquants}</tbody></table></div>""" if manquants else
            '<p class="muted" style="margin-top:12px">Tous les besoins déduits sont couverts '
            'par ce qui a été relevé sur les plans.</p>')
        section_plans = f"""<div class="card">
  <h2>Plans annotés — caractéristiques relevées pièce par pièce</h2>
  <p class="sub">{releve.get('pages', 0)} page(s) de plan annotée(s) · <b>{releve.get('nb_locaux', 0)}</b>
  local(aux) · <b>{num(releve.get('surface', 0))} m²</b> relevés · {releve.get('nb_besoins', 0)}
  besoins déduits, dont <b>{releve.get('nb_manquants', 0)}</b> à lever. Chaque quantité est
  attachée à un contour dessiné sur un plan, avec sa règle de calcul.</p>
  {bloc_validation_plans}
  <div class="tableau court"><table><thead><tr><th>Local</th><th>Type</th>
    <th class="n">Sol m²</th><th class="n">Périm. ml</th><th class="n">H. m</th>
    <th class="n">Murs m²</th><th class="n">Plafond m²</th><th class="n">Plinthes ml</th>
    <th class="n">Portes / fen.</th></tr></thead><tbody>{lignes_locaux}</tbody></table></div>
  {bloc_manquants}
  <h3 style="margin-top:18px">Quantités consolidées par lot</h3>
  <div class="tableau" style="max-width:420px"><table><thead><tr><th>Lot</th><th>Unité</th>
    <th class="n">Quantité</th></tr></thead><tbody>{lots}</tbody></table></div>
  <p class="note-bas" style="margin-top:12px">La surface d'un local est la surface du
  <b>contour dessiné</b> (pas la surface utile d'une norme de mesurage) ; les murs valent le
  périmètre moins les ouvertures, fois la hauteur déclarée. Les dotations en éclairage,
  prises et ventilation sont des règles internes de repérage. Suite du travail :
  <a href="/plans?dossier=job:{job.id}">reprendre le relevé sur le plan</a> ·
  <a href="/jobs/{job.id}/f/note_plans.md">note_plans.md</a> ·
  <a href="/jobs/{job.id}/f/caracteristiques_locaux.csv">caracteristiques_locaux.csv</a> ·
  <a href="/jobs/{job.id}/f/plans_releves_annotes.csv">plans_releves_annotes.csv</a></p>
</div>"""
        section_plans_html = ("""<section class="section" id="plans">
        """ + section_plans + """
      </section>""")
        ancres.insert(len(ancres) - 2, ("plans", "Plans annotés"))
    else:
        section_plans_html = ""

    if r.get("nomenclature", {}).get("applique"):
        ancres.insert(1, ("cadre-lots", "Cadre de lots"))
    ancres.insert(len(ancres) - 2, ("offres", "Offres reçues"))
    ancres.insert(len(ancres) - 2, ("echeancier", "Échéancier"))
    ancres.append(("glossaire", "Glossaire"))

    nomen = r.get("nomenclature") or {}
    if nomen.get("applique"):
        avant = nomen.get("avant", {})
        avant_txt = (f"{avant.get('(vide)', 0)} article(s) sans code de lot d'origine"
                     if set(avant) == {"(vide)"} else ", ".join(f"{k} : {v}" for k, v in sorted(avant.items())))
        cadre_lots = f"""<section class="section" id="cadre-lots">
  <div class="card" style="border-left:5px solid var(--amber)">
    <h2>Aucun découpage en lots dans le dossier : nomenclature 0 à 17 appliquée</h2>
    <p class="sub">{_e(nomen.get('motif', ''))}. Répartition d'origine : {_e(avant_txt)}.
    Articles restés « à rattacher » (lot 99) : <b>{_e(', '.join(nomen.get('non_classes', [])) or 'aucun')}</b>.
    Le découpage est un cadre de lecture : aucune quantité ni aucun prix n'en est déduit.</p>
  </div>
</section>"""
    else:
        cadre_lots = ""

    corps = f"""
<main class="shell" style="padding-top:18px">
  {fil}
  <div class="card" style="margin-top:14px;display:flex;gap:18px;flex-wrap:wrap;align-items:center;
       justify-content:space-between">
    <div>
      <h1 style="font-size:21px;margin:0 0 4px">{_e(r['projet'])}</h1>
      <p class="muted" style="margin:0">Code {_e(r['code'])} · phase {_e(r['phase'])} ·
      lecture du CCTP : {_e(r['provider'])} · exécuté en {job.duree_s:.1f} s · {_e(job.cree_le)}</p>
    </div>
    {action_bar}
  </div>
  {bandeau_sante}

  <div class="sommaire-layout" style="margin-top:18px">
    {ui.sommaire(ancres, "Sur cette page")}
    <div>
      <section class="section" id="synthese">
        <div class="kpis">{kpis}</div>
      </section>

      <section class="section" id="lecture">
        <div class="card">
          <h2>Comment lire ce rapport en une minute</h2>
          <div class="grid c3" style="margin-top:12px">
            <div class="tuile"><div class="t">1. Le total et sa fourchette</div>
              <div class="d">À comparer aux offres. Les lignes à valider n'y sont pas : regardez
              combien elles sont avant de conclure.</div></div>
            <div class="tuile"><div class="t">2. Les bloquants (badge rouge)</div>
              <div class="d">Ils empêchent de répondre en l'état : prix manquant, quantité non
              mesurable, incohérence entre pièces.</div></div>
            <div class="tuile"><div class="t">3. Les lignes ajoutées (en vert)</div>
              <div class="d">Articles du CCTP absents de votre DPGF : à intégrer ou à contester,
              mais à ne pas ignorer.</div></div>
          </div>
          <p class="note-bas" style="margin-top:14px">Un code par point d'analyse
          (<b>C01</b> à <b>C28</b>) : le <a href="/controles">catalogue des contrôles</a> dit
          ce que chacun vérifie. Le vocabulaire est en bas de page.</p>
        </div>
      </section>

      {cadre_lots}

      <section class="section" id="analyse">
        <div class="card">
          <h2>Rapport d'analyse documentaire</h2>
          <p class="sub">Chaque point est localisé sur une pièce (CCTP, plans, DPGF, croisé)
          avec sa gravité et l'action attendue. Les lignes insérées dans la DPGF par l'agent
          sont surlignées en vert.</p>
          <div class="puces" style="margin-bottom:14px">
            <span class="puce">Pièces reçues <b>{st['pieces']}</b></span>
            <span class="puce">Bloquants <b>{st['bloquants']}</b></span>
            <span class="puce">Majeurs <b>{st['majeurs']}</b></span>
            <span class="puce">Mineurs <b>{st['mineurs']}</b></span>
            <span class="puce">Informations <b>{st['informations']}</b></span>
            <span class="puce">Lignes insérées <b>{st['lignes_ajoutees']}</b></span>
            <span class="puce">Lignes non couvertes <b>{st['lignes_non_couvertes']}</b></span>
          </div>
          <div class="constats">{constats}</div>
        </div>
      </section>

      <section class="section" id="pieces">
        <div class="card">
          <h2>Pièces du dossier et ce que l'agent en a tiré</h2>
          <p class="sub">Aucune pièce n'est supposée lisible : ce qui n'a pas pu être exploité
          est dit, avec le motif.</p>
          <div class="tableau court"><table><thead><tr><th>Pièce</th><th>Type</th>
          <th class="n">Volume</th><th>Exploitée</th><th>Extrait lu / avertissement</th>
          </tr></thead><tbody>{lignes_pieces}</tbody></table></div>
        </div>
      </section>

      <section class="section" id="diff">
        {section_diff}
      </section>

      <section class="section" id="dpgf">
        <div class="card">
          <h2>DPGF chiffrée</h2>
          <p class="sub">Quantités issues de la feuille Métré, prix issus de la feuille
          Ressources : tout est formule dans le classeur. Les lignes insérées sont surlignées,
          les lignes à valider restent hors du total.</p>
          <div class="tableau court"><table><thead><tr><th>Lot</th><th>Réf.</th>
          <th>Désignation</th><th>U</th><th class="n">Quantité</th><th class="n">P.U. vente</th>
          <th class="n">Montant HT</th><th>Statut</th><th>Source du prix</th></tr></thead>
          <tbody>{lignes_dpgf}</tbody></table></div>
        </div>
      </section>

      <section class="section" id="variantes">
        <div class="card">
          <h2>Variantes présentées</h2>
          <p class="sub">Une variante est une transformation déclarée de l'offre de base :
          chaque écart est rattaché à une ligne. Les lignes ajoutées sont surlignées.</p>
          {blocs_variantes}
        </div>
      </section>

      <section class="section" id="livrables">
        <div class="card">
          <h2>Livrables</h2>
          <p class="sub">Classeur de travail (formules), classeur en valeurs figées, DPGF CSV,
          notes d'hypothèses et de décision, rapport d'analyse, rapport de variantes,
          traçabilité du métré, vérification du classeur, journal d'exécution.</p>
          <ul style="list-style:none;padding:0;margin:0">{liste_livrables}</ul>
          <div class="actions" style="margin-top:16px">
            <a class="btn" href="/jobs/{job.id}/f/DPGF_chiffree.xlsx">Télécharger le classeur</a>
            <a class="btn ghost" href="/jobs/{job.id}/f/verification_classeur.md">Preuve de recalcul</a>
            <a class="btn ghost" href="/jobs/{job.id}/f/journal_execution.json">Journal d'exécution</a>
          </div>
        </div>
      </section>

      <section class="section" id="offres">
        {section_offres}
      </section>

      <section class="section" id="echeancier">
        {section_echeancier}
      </section>

      {section_plans_html}

      {ui.glossaire_html(titre="Les mots de ce rapport", limite=8,
                         intro="Huit définitions pour relire les chiffres sans hésiter. "
                               "Le glossaire complet est dans le guide.")}

      <div class="actions" style="margin-top:6px">
        {ui.retour("/", "Retour à l'accueil")}
        <a class="btn ghost sm" href="#haut">Haut de page</a>
        <a class="btn ghost sm" href="/guide">Guide &amp; glossaire</a>
        <a class="btn ghost sm" href="/controles">Catalogue des contrôles</a>
      </div>
    </div>
  </div>
</main>"""
    return ui.page(f"{r['projet']} — analyse et chiffrage", corps)




# --------------------------------------------------------------------------- #
# Multipart minimal (cgi a disparu de la stdlib en 3.13)
# --------------------------------------------------------------------------- #
def parser_multipart(corps: bytes, frontiere: bytes) -> tuple[list[tuple[str, bytes]], dict]:
    fichiers: list[tuple[str, bytes]] = []
    champs: dict[str, str] = {}
    for partie in corps.split(b"--" + frontiere):
        if not partie.strip() or partie.strip() in {b"--", b""}:
            continue
        if b"\r\n\r\n" not in partie:
            continue
        entetes, contenu = partie.split(b"\r\n\r\n", 1)
        if contenu.endswith(b"\r\n"):
            contenu = contenu[:-2]
        m_fichier = re.search(rb'filename="([^"]*)"', entetes)
        m_nom = re.search(rb'name="([^"]*)"', entetes)
        nom_champ = m_nom.group(1).decode("utf-8", "replace") if m_nom else ""
        if m_fichier and m_fichier.group(1):
            nom_fichier = Path(m_fichier.group(1).decode("utf-8", "replace")).name
            fichiers.append((nom_fichier, contenu))
        elif nom_champ:
            champs[nom_champ] = contenu.decode("utf-8", "replace")
    return fichiers, champs


def nom_sur(nom: str) -> str:
    """Nom de fichier sur : pas de chemin, pas de caractere de controle."""
    base = Path(nom).name
    base = re.sub(r"[^A-Za-z0-9._() \-]", "_", base).strip() or "piece"
    return base[:120]


# --------------------------------------------------------------------------- #
# Serveur
# --------------------------------------------------------------------------- #
class Handler(BaseHTTPRequestHandler):
    serveur_version = "AgentTCE/1.0"
    racine: Path = RACINE

    def log_message(self, fmt, *args):  # journal compact
        print(f"[{datetime.now().strftime('%H:%M:%S')}] {args[0]}")

    # -- utilitaires -------------------------------------------------------
    def _envoyer(self, code: int, corps: bytes, type_mime: str = "text/html; charset=utf-8",
                 entetes: dict | None = None) -> None:
        self.send_response(code)
        self.send_header("Content-Type", type_mime)
        self.send_header("Content-Length", str(len(corps)))
        self.send_header("Cache-Control", "no-store")
        # L'aperçu d'un service local passe souvent par un proxy (autre origine, origine
        # opaque) : sans ces en-tetes, fetch() echoue et les boutons paraissent morts.
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Max-Age", "86400")
        for cle, valeur in (entetes or {}).items():
            self.send_header(cle, valeur)
        self.end_headers()
        try:
            self.wfile.write(corps)
        except BrokenPipeError:  # pragma: no cover
            pass

    def _redirection(self, cible: str, code: int = 303) -> None:
        self.send_response(code)
        self.send_header("Location", cible)
        self.send_header("Content-Length", "0")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()

    def _json(self, donnees, code: int = 200) -> None:
        self._envoyer(code, json.dumps(donnees, ensure_ascii=False, default=str).encode(),
                      "application/json; charset=utf-8")

    def _erreur(self, code: int, message: str) -> None:
        self._json({"erreur": message}, code)

    def do_OPTIONS(self):  # noqa: N802
        """Preflight CORS : sans reponse ici, un POST JSON ou un fetch echoue."""
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Max-Age", "86400")
        self.send_header("Content-Length", "0")
        self.end_headers()

    # -- GET ---------------------------------------------------------------
    def do_GET(self):  # noqa: N802
        chemin = urlparse(self.path).path
        if chemin in {"/", "/index.html"}:
            return self._envoyer(200, page_index().encode())
        if chemin == "/api/jobs/demo":
            # lancement par simple lien : aucun JavaScript, aucun fetch, aucune CORS
            params = parse_qs(urlparse(self.path).query)
            cle = (params.get("dossier") or [""])[0]
            if cle not in DOSSIERS_DEMO:
                return self._envoyer(400, page_message(
                    "Dossier inconnu", "Ce dossier de démonstration n'existe pas.", "/").encode())
            job = demarrer_demo(cle, (params.get("phase") or ["DCE"])[0], self.racine)
            return self._redirection(f"/jobs/{job.id}")
        if chemin == "/plans":
            params = parse_qs(urlparse(self.path).query)
            cle = (params.get("dossier") or ["exemple_reel_creche"])[0]
            nom_plan = (params.get("plan") or [""])[0]
            try:
                page = int((params.get("page") or ["0"])[0])
            except ValueError:
                page = 0
            bandeau = ""
            if (params.get("saved") or [""])[0]:
                bandeau = (f'<div class="bandeau-ok" style="margin:0 0 14px">'
                           f'Relevé enregistré. La note de caractéristiques a été réécrite. '
                           f'<a href="/plans/note?dossier={cle}">Lire la note</a></div>')
            return self._envoyer(200, construire_page_plans(cle, nom_plan, page,
                                                            bandeau).encode())
        if chemin == "/plans/image":
            params = parse_qs(urlparse(self.path).query)
            dossier = dossier_de_cle((params.get("dossier") or [""])[0])
            nom_plan = (params.get("plan") or [""])[0]
            try:
                page = int((params.get("page") or ["0"])[0])
            except ValueError:
                page = 0
            if dossier is None:
                return self._erreur(404, "dossier inconnu")
            chemin_plan = plans.dossier_plans(dossier) / nom_plan
            if not chemin_plan.is_file():
                return self._erreur(404, "plan inconnu")
            PLAN_CACHE.mkdir(parents=True, exist_ok=True)
            cache = PLAN_CACHE / f"{dossier.name}-{chemin_plan.stem}-p{page + 1}.png"
            if not cache.exists() or cache.stat().st_mtime < chemin_plan.stat().st_mtime:
                cache.write_bytes(plans.rendre_png(chemin_plan, page))
            return self._envoyer(200, cache.read_bytes(), "image/png",
                                 {"Cache-Control": "max-age=60"})
        if chemin == "/plans/validation":
            params = parse_qs(urlparse(self.path).query)
            cle = (params.get("dossier") or ["exemple_reel_creche"])[0]
            dossier = dossier_de_cle(cle)
            if dossier is None:
                return self._erreur(404, "dossier inconnu")
            annotations = plans.charger_annotations(dossier)
            synthese_dossier = plans.synthese(annotations)
            comparaison, regard = [], {}
            resultat = resultat_pour_regard(dossier)
            if resultat is not None:
                comparaison = visa.comparer_dpgf(synthese_dossier, resultat)
                regard = visa.totaux_regard(comparaison)
            bandeau = ""
            if (params.get("saved") or [""])[0]:
                bandeau = ('<div class="bandeau-ok" style="margin:0 0 14px">'
                           'Visa enregistré. La note et le métré validé ont été réécrits.</div>')
            return self._envoyer(200, plans_ui.page_validation(
                cle, annotations, synthese_dossier, comparaison, regard,
                dossier.name, bandeau).encode())
        if chemin == "/plans/metres":
            params = parse_qs(urlparse(self.path).query)
            dossier = dossier_de_cle((params.get("dossier") or [""])[0])
            if dossier is None:
                return self._erreur(404, "dossier inconnu")
            annotations = plans.charger_annotations(dossier)
            cible = RACINE / "out" / "plans" / dossier.name / "metres_valides.csv"
            visa.ecrire_metres_valides(cible, annotations)
            return self._envoyer(200, cible.read_bytes(), "text/csv; charset=utf-8",
                                 {"Content-Disposition":
                                  'attachment; filename="metres_valides.csv"'})
        if chemin == "/plans/note":
            params = parse_qs(urlparse(self.path).query)
            dossier = dossier_de_cle((params.get("dossier") or [""])[0])
            if dossier is None:
                return self._erreur(404, "dossier inconnu")
            annotations = plans.charger_annotations(dossier)
            note = plans.ecrire_note(RACINE / "out" / "plans" / dossier.name / "note_plans.md",
                                     annotations, dossier.name)
            return self._envoyer(200, plans_ui.page_note_plans(
                (params.get("dossier") or [""])[0],
                note.read_text(encoding="utf-8")).encode())
        if chemin == "/plans/csv":
            params = parse_qs(urlparse(self.path).query)
            dossier = dossier_de_cle((params.get("dossier") or [""])[0])
            if dossier is None:
                return self._erreur(404, "dossier inconnu")
            annotations = plans.charger_annotations(dossier)
            cible = RACINE / "out" / "plans" / dossier.name / "caracteristiques_locaux.csv"
            plans.ecrire_csv_locaux(cible, annotations)
            return self._envoyer(200, cible.read_bytes(), "text/csv; charset=utf-8",
                                 {"Content-Disposition":
                                  'attachment; filename="caracteristiques_locaux.csv"'})
        if chemin == "/guide":
            return self._envoyer(200, page_guide().encode())
        if chemin == "/controles":
            return self._envoyer(200, page_controles().encode())
        if chemin == "/sante":
            return self._json({"etat": "ok", "travaux": len(JOBS)})
        if chemin == "/plateforme":
            fichier = RACINE / "out" / "plateforme" / "plateforme_dce.html"
            if not fichier.is_file():
                return self._envoyer(404, page_message(
                    "Plateforme non générée",
                    "Lancez : PYTHONPATH=src python3 tools/exporter_plateforme.py",
                    "/").encode())
            return self._envoyer(200, fichier.read_bytes())

        if chemin.startswith("/telechargement/"):
            # Sert un fichier de transfert (archive du dépôt) : liste blanche de noms,
            # jamais de chemin, jamais de sous-dossier.
            nom = nom_sur(unquote(chemin.rsplit("/", 1)[-1]))
            base = RACINE / "out" / "telechargements"
            fichier = base / nom
            if not fichier.is_file():
                return self._erreur(404, "fichier de transfert indisponible")
            type_mime = ("application/zip" if nom.endswith(".zip")
                         else "application/octet-stream")
            return self._envoyer(200, fichier.read_bytes(), type_mime,
                                 {"Content-Disposition": f'attachment; filename="{nom}"'})

        if chemin == "/api/dossiers":
            return self._json({
                "version": ui.__version__,
                "racine": str(RACINE),
                "dossiers": dossiers_locaux() + dossiers_jobs(),
            })

        if chemin == "/api/plateforme":
            params = parse_qs(urlparse(self.path).query)
            cle = (params.get("dossier") or [""])[0]
            charge = charge_plateforme(cle)
            if charge is None:
                return self._erreur(404, "dossier inconnu")
            return self._json(charge)

        if chemin == "/livrable":
            params = parse_qs(urlparse(self.path).query)
            cle = (params.get("dossier") or [""])[0]
            nom = nom_sur(unquote((params.get("nom") or [""])[0]))
            fichier = livrables_de_cle(cle).get(nom)
            if fichier is None or not fichier.is_file():
                return self._erreur(404, "livrable inconnu")
            type_mime = ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                         if nom.endswith(".xlsx") else
                         "text/csv; charset=utf-8" if nom.endswith(".csv") else
                         "text/markdown; charset=utf-8" if nom.endswith(".md") else
                         "application/json" if nom.endswith(".json") else
                         "text/html; charset=utf-8")
            disposition = "inline" if nom.endswith(".html") else "attachment"
            return self._envoyer(200, fichier.read_bytes(), type_mime,
                                 {"Content-Disposition": f'{disposition}; filename="{nom}"'})

        if chemin == "/api/jobs":
            with VERROU:
                jobs = sorted(JOBS.values(), key=lambda j: j.cree_le, reverse=True)
                return self._json({"jobs": [j.public() for j in jobs]})
        m = re.fullmatch(r"/api/jobs/([0-9a-f]{8})", chemin)
        if m:
            job = JOBS.get(m.group(1))
            return self._json(job.public()) if job else self._erreur(404, "travail inconnu")
        m = re.fullmatch(r"/jobs/([0-9a-f]{8})", chemin)
        if m:
            job = JOBS.get(m.group(1))
            if not job:
                return self._envoyer(404, b"<p>Travail inconnu.</p>")
            return self._envoyer(200, page_resultat(job).encode())
        m = re.fullmatch(r"/jobs/([0-9a-f]{8})/f/(.+)", chemin)
        if m:
            job = JOBS.get(m.group(1))
            if not job:
                return self._erreur(404, "travail inconnu")
            nom = nom_sur(unquote(m.group(2)))
            autorise = {p.name: p for p in job.livrables}
            if nom not in autorise:
                return self._erreur(404, "fichier non disponible")
            donnees = autorise[nom].read_bytes()
            type_mime = ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                         if nom.endswith(".xlsx") else
                         "text/csv; charset=utf-8" if nom.endswith(".csv") else
                         "text/markdown; charset=utf-8" if nom.endswith(".md") else
                         "application/json" if nom.endswith(".json") else
                         "text/html; charset=utf-8")
            # le HTML s'ouvre dans le navigateur, le reste se telecharge
            disposition = "inline" if nom.endswith(".html") else "attachment"
            return self._envoyer(200, donnees, type_mime,
                                 {"Content-Disposition": f'{disposition}; filename="{nom}"'})
        return self._envoyer(404, b"<p>Page inconnue.</p>")

    # -- POST --------------------------------------------------------------
    def do_POST(self):  # noqa: N802
        chemin = urlparse(self.path).path
        try:
            longueur = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return self._erreur(400, "longueur invalide")
        if longueur > MAX_OCTETS:
            return self._erreur(413, "dépôt trop volumineux (max 80 Mo)")

        if chemin == "/api/jobs/demo":
            donnees = json.loads(self.rfile.read(longueur) or b"{}")
            cle = donnees.get("dossier")
            if cle not in DOSSIERS_DEMO:
                return self._erreur(400, "dossier de démonstration inconnu")
            job = demarrer_demo(cle, donnees.get("phase", "DCE"), self.racine)
            return self._json({"id": job.id}, 202)

        if chemin == "/api/plans/grandeur":
            corps = self.rfile.read(longueur).decode("utf-8", "replace")
            champs = {k: v[0] for k, v in parse_qs(corps, keep_blank_values=True).items()}
            dossier = dossier_de_cle(champs.get("dossier", ""))
            if dossier is None:
                return self._erreur(404, "dossier inconnu")
            grandeur = champs.get("grandeur", "")
            cible = champs.get("local", "")
            if grandeur not in visa.GRANDEURS:
                return self._erreur(400, "grandeur inconnue")
            par = champs.get("par") or "économiste"
            le = champs.get("le") or datetime.now().strftime("%d/%m/%Y %H:%M")
            action = champs.get("action", "viser")
            annotations = plans.charger_annotations(dossier)
            touche = False
            for annotation in annotations:
                if annotation.plan != champs.get("plan"):
                    continue
                for local in annotation.locaux:
                    if cible and local.id != cible:
                        continue
                    if action == "corriger":
                        visa.corriger(local, grandeur,
                                      champs.get("valeur", ""), champs.get("motif", ""))
                    elif action == "reprendre":
                        visa.reprendre_calcul(local, grandeur)
                    elif action == "retirer":
                        visa.devalider_local(local, [grandeur])
                    else:
                        visa.valider_local(local, annotation.echelle, par=par, le=le,
                                           grandeurs=[grandeur])
                    touche = True
                if touche:
                    plans.enregistrer_annotation(dossier, annotation)
            if not touche:
                return self._erreur(404, "local ou plan inconnu")
            plans.ecrire_livrables(RACINE / "out" / "plans" / dossier.name, dossier,
                                   dossier.name, resultat_pour_regard(dossier))
            return self._json({"ok": True, "grandeur": grandeur, "action": action,
                               "dossier": champs.get("dossier", "")})

        if chemin == "/api/plans/valider":
            corps = self.rfile.read(longueur).decode("utf-8", "replace")
            champs = {k: v[0] for k, v in parse_qs(corps, keep_blank_values=True).items()}
            dossier = dossier_de_cle(champs.get("dossier", ""))
            if dossier is None:
                return self._erreur(404, "dossier inconnu")
            par = champs.get("par") or "économiste"
            le = champs.get("le") or datetime.now().strftime("%d/%m/%Y %H:%M")
            cible_local = champs.get("local", "")
            annotations = plans.charger_annotations(dossier)
            for annotation in annotations:
                if annotation.plan != champs.get("plan"):
                    continue
                for local in annotation.locaux:
                    if cible_local and local.id != cible_local:
                        continue
                    if champs.get("action") == "devalider":
                        visa.devalider_local(local)
                    else:
                        visa.valider_local(local, annotation.echelle, par=par, le=le)
                plans.enregistrer_annotation(dossier, annotation)
            plans.ecrire_livrables(RACINE / "out" / "plans" / dossier.name, dossier,
                                   dossier.name, resultat_pour_regard(dossier))
            return self._redirection(
                f"/plans/validation?dossier={champs.get('dossier', '')}&saved=1")

        if chemin == "/api/plans":
            corps = self.rfile.read(longueur).decode("utf-8", "replace")
            champs = {k: v[0] for k, v in parse_qs(corps, keep_blank_values=True).items()}
            try:
                charge = json.loads(champs.get("payload") or "{}")
                dossier = dossier_de_cle(charge.get("dossier", ""))
                if dossier is None:
                    return self._erreur(404, "dossier inconnu")
                enregistrer_releve(dossier, charge)
            except Exception as exc:
                return self._erreur(400, f"relevé illisible : {exc}")
            # redirection classique : aucun JavaScript n'est nécessaire pour terminer
            cible = (f"/plans?saved=1&dossier={charge.get('dossier', '')}"
                     f"&plan={unquote(charge.get('plan', ''))}&page={charge.get('page', 0)}")
            return self._redirection(cible)

        if chemin != "/api/jobs":
            return self._erreur(404, "route inconnue")

        type_contenu = self.headers.get("Content-Type", "")
        m = re.search(r"boundary=([^;]+)", type_contenu)
        if not m:
            return self._erreur(400, "envoi multipart attendu")
        corps = self.rfile.read(longueur)
        fichiers, champs = parser_multipart(corps, m.group(1).strip('"').encode())
        if not fichiers:
            return self._erreur(400, "aucun fichier reçu")

        job = Job(id=uuid.uuid4().hex[:8],
                  etiquette=champs.get("etiquette") or _etiquette(fichiers))
        job.dossier_travail = self.racine / "out" / "jobs" / job.id
        depots = job.dossier_travail / "depot"
        depots.mkdir(parents=True, exist_ok=True)
        for nom, contenu in fichiers:
            (depots / nom_sur(nom)).write_bytes(contenu)
        JOBS[job.id] = job
        threading.Thread(target=executer_job, daemon=True,
                         args=(job, depots, None, champs.get("phase", "DCE"))).start()
        if "text/html" in (self.headers.get("Accept") or ""):
            # soumission de formulaire classique : on navigue vers le suivi
            return self._redirection(f"/jobs/{job.id}")
        return self._json({"id": job.id}, 202)


def demarrer_demo(cle: str, phase: str = "DCE", racine: Path | None = None) -> Job:
    """Cree et lance un travail sur un dossier de demonstration."""
    job = Job(id=uuid.uuid4().hex[:8], etiquette=DOSSIERS_DEMO[cle]["nom"])
    job.dossier_travail = (racine or RACINE) / "out" / "jobs" / job.id
    job.dossier_travail.mkdir(parents=True, exist_ok=True)
    JOBS[job.id] = job
    threading.Thread(target=executer_job, daemon=True,
                     args=(job, None, cle, phase)).start()
    return job


def _etiquette(fichiers: list[tuple[str, bytes]]) -> str:
    noms = [n for n, _ in fichiers]
    for motif in ("cctp", "dpgf", "dossier"):
        for nom in noms:
            if motif in nom.lower():
                return f"{nom} (+{len(noms) - 1} pièce(s))" if len(noms) > 1 else nom
    return noms[0] if noms else "dossier"


def servir(port: int = 8000, hote: str = "0.0.0.0") -> None:  # pragma: no cover
    (RACINE / "out" / "jobs").mkdir(parents=True, exist_ok=True)
    serveur = ThreadingHTTPServer((hote, port), Handler)
    print(f"Agent economiste TCE — service local sur http://localhost:{port}")
    print(f"  depots et travaux : {RACINE / 'out' / 'jobs'}")
    print("  Ctrl+C pour arreter.")
    try:
        serveur.serve_forever()
    except KeyboardInterrupt:
        print("\nArret du service.")
        serveur.shutdown()


def main() -> None:  # pragma: no cover
    parseur = argparse.ArgumentParser(description="Service HTTP local de l'agent economiste TCE")
    parseur.add_argument("--port", type=int, default=8000)
    parseur.add_argument("--hote", default="0.0.0.0")
    args = parseur.parse_args()
    servir(args.port, args.hote)


if __name__ == "__main__":  # pragma: no cover
    main()
