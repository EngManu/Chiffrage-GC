"""Orchestration du pipeline complet (etapes 0 a 5)."""
from __future__ import annotations

import csv
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import controls, decompose, ingest, llm, metre, nomenclature, pricing
from .core import Alerte, Ouvrage, Projet, num, parse_nombre


@dataclass
class Resultat:
    projet: Projet
    ouvrages: list[Ouvrage]
    dpgf: list
    releves: list[dict]
    alertes: list[Alerte]
    totaux: dict
    ventilation: dict[str, dict]
    journal_decomposition: list[dict]
    journal_execution: list[dict]
    textes_cctp: dict[str, str]
    provider: str
    duree_s: float = 0.0
    references: dict = field(default_factory=dict)
    racine: Path = field(default_factory=lambda: Path("."))
    dossier: str = "exemple_dce"
    chemin_biblio: Path = field(default_factory=lambda: Path("."))
    nomenclature: dict = field(default_factory=dict)

    @property
    def prix_m2(self) -> float | None:
        s = self.projet.surface_plancher_totale
        return self.totaux["total_ht"] / s if s else None

    def alertes_par_gravite(self, gravite: str) -> list[Alerte]:
        return [a for a in self.alertes if a.gravite == gravite]


def charger_references_globales(chemin: Path) -> dict:
    sortie: dict = {}
    if not Path(chemin).exists():
        return sortie
    with Path(chemin).open(encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh, delimiter=";"):
            indicateur = row.get("indicateur", "")
            mini, maxi = parse_nombre(row.get("min")), parse_nombre(row.get("max"))
            if indicateur and (mini is not None or maxi is not None):
                sortie[indicateur] = {"min": mini, "max": maxi,
                                      "unite": row.get("unite", ""),
                                      "source": row.get("source", "")}
    return sortie


def executer(racine: Path, dossier: str = "exemple_dce", mode_llm: str = "auto",
             verbeux: bool = True, progress=None) -> Resultat:
    debut = time.time()
    racine = Path(racine)
    dossier_dce = racine / "data" / dossier
    journal: list[dict] = []

    def etape(numero: int, nom: str, resume: str, **extra) -> None:
        journal.append({"etape": numero, "nom": nom, "resume": resume, **extra})
        if verbeux:
            print(f"  [{numero}] {nom} : {resume}")
        if progress is not None:
            progress(nom, resume)

    # ---- Etape 0 : ingestion ------------------------------------------------
    if verbeux:
        print("\nAgent economiste TCE - execution")
    projet = ingest.charger_projet(dossier_dce / "projet.json")
    cctp = ingest.decouvrir_cctp(dossier_dce, projet)
    dpgf = ingest.charger_dpgf(dossier_dce / "DPGF_vierge.csv")
    releves = ingest.charger_releves_plans(dossier_dce / "plans_releves.csv")
    chemin_biblio = ingest.chemin_bibliotheque(racine, dossier_dce)
    bibliotheque = ingest.charger_bibliotheque(chemin_biblio)
    ratios = ingest.charger_ratios(racine / "data" / "referentiels" / "ratios_lots.csv")
    references = charger_references_globales(racine / "data" / "referentiels" / "ratios_globaux.csv")
    textes = {bat: texte for bat, (_, texte) in cctp.items()}
    etape(0, "Ingestion",
          f"{len(cctp)} CCTP, {len(dpgf)} lignes de DPGF vierge, {len(releves)} elements releves, "
          f"{len(bibliotheque)} prix en bibliotheque")

    # ---- Etape 1 : decomposition -------------------------------------------
    provider = llm.creer_provider(mode_llm)
    ouvrages: list[Ouvrage] = []
    mode_utilise = "heuristique"
    for batiment, (chemin, texte) in cctp.items():
        lus = None
        if provider.nom.startswith("llm"):
            lus = decompose.parser_via_llm(provider, texte, batiment, chemin.name)
            if lus:
                mode_utilise = "llm"
        if not lus:
            lus = decompose.parser_cctp(texte, batiment, chemin.name)
        ouvrages.extend(lus)
    etape(1, "Decomposition du CCTP",
          f"{len(ouvrages)} ouvrages elementaires extraits (lecture : {mode_utilise})",
          mode=mode_utilise)

    # ---- Etape 1 bis : cadre de lots ---------------------------------------
    # Un dossier sans decoupage ne peut etre ni ventile ni rapproche : on applique la
    # nomenclature de reference 0 a 17, et seulement dans ce cas.
    cadre_lots = nomenclature.appliquer(ouvrages, dpgf, projet)
    if cadre_lots["applique"]:
        etape(1, "Cadre de lots",
              f"{cadre_lots['motif']} — {len(cadre_lots['apres'])} lot(s) attribues, "
              f"{len(cadre_lots['non_classes'])} article(s) a rattacher", cadre="nomenclature")

    # ---- Etape 2 : rapprochement bibliotheque ------------------------------
    journal_decomposition = decompose.rapprocher(ouvrages, bibliotheque)
    rapproches = sum(1 for o in ouvrages if o.code_lib)
    etape(2, "Rapprochement bibliotheque de prix",
          f"{rapproches}/{len(ouvrages)} ouvrages rapproches a une ligne de prix sourcee")

    # ---- Etape 3 : metre ---------------------------------------------------
    biblio_par_code = {l["code_ouvrage"]: l for l in bibliotheque}
    for batiment in sorted({o.batiment for o in ouvrages}):
        contexte = metre.Contexte(
            projet=projet,
            batiment=projet.batiment(batiment),
            releves=[r for r in releves if r["batiment"] == batiment],
            hypotheses=projet.hypotheses,
        )
        lignes = [o for o in ouvrages if o.batiment == batiment]
        for o in lignes:
            metre.metrer(o, contexte)
    metrees = sum(1 for o in ouvrages if o.quantite is not None)
    etape(3, "Metre", f"{metrees}/{len(ouvrages)} quantites calculees depuis les releves de plans")

    # ---- Etape 4 : chiffrage ----------------------------------------------
    seuil = float(projet.hypotheses.get("seuil_confiance_validation", 0.75))
    for o in ouvrages:
        pricing.chiffrer(o, projet, biblio_par_code, seuil)
    totaux = pricing.totaliser(ouvrages)
    etape(4, "Chiffrage",
          f"{totaux['nb_lignes_chiffrees']}/{totaux['nb_lignes']} lignes chiffrees, "
          f"total HT {num(totaux['total_ht'])} EUR")

    # ---- Etape 5 : controles ----------------------------------------------
    alertes = controls.executer_controles(
        ouvrages, dpgf, releves, projet, ratios, references, textes, seuil,
        cadre_lots=cadre_lots)
    etape(5, "Controles de coherence",
          f"{len(alertes)} points remontes (dont "
          f"{sum(1 for a in alertes if a.gravite == 'bloquant')} bloquants)")

    # ---- Ventilation par lot ----------------------------------------------
    ventilation: dict[str, dict] = {}
    for o in ouvrages:
        v = ventilation.setdefault(o.lot, {
            "lot": o.lot,
            "libelle": o.lot_libelle,
            "montant": 0.0, "nb_lignes": 0, "nb_non_chiffrees": 0,
            "famille": ratios.get(o.lot, {}).get("famille", ""),
        })
        v["nb_lignes"] += 1
        if o.montant:
            v["montant"] += o.montant
        else:
            v["nb_non_chiffrees"] += 1
    total = totaux["total_ht"] or 1.0
    for v in ventilation.values():
        v["part_pct"] = 100.0 * v["montant"] / total
        v["montant"] = round(v["montant"], 2)

    duree = time.time() - debut
    journal.append({
        "etape": 6, "nom": "Livrables",
        "resume": "DPGF chiffree, note d'hypotheses, points a valider, rapport de controles",
    })
    return Resultat(
        projet=projet, ouvrages=ouvrages, dpgf=dpgf, releves=releves, alertes=alertes,
        totaux=totaux, ventilation=ventilation, journal_decomposition=journal_decomposition,
        journal_execution=journal, textes_cctp=textes, provider=provider.nom,
        duree_s=round(duree, 3), references=references, racine=racine, dossier=dossier,
        chemin_biblio=chemin_biblio, nomenclature=cadre_lots,
    )
