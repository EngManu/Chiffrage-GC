"""Execution complete d'un dossier : chiffrage, analyse documentaire, variantes, livrables.

Cette fonction est le point d'entree commun de la ligne de commande et du service HTTP.
Elle garantit qu'une execution produit **toujours** :

  - le classeur et les notes de chiffrage (`deliverables.tout_ecrire`) ;
  - le **rapport d'analyse documentaire** (`rapport_analyse.md`) ;
  - la **presentation des variantes** (`rapport_variantes.md`) si le dossier en declare ;
  - le rapport HTML de synthese.

Le classeur porte en plus les feuilles `Analyse` et `Variantes`, et surligne en vert les
lignes inserees dans la DPGF (colonne « Origine de la ligne »).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from . import analyse as analyse_mod
from . import (deliverables, echeancier as echeancier_mod, ingest, ingest_dce,
               offres as offres_mod, pipeline, plans as plans_mod, report,
               variantes as variantes_mod)


@dataclass
class Execution:
    resultat: object
    analyse: object | None = None
    variantes: list = field(default_factory=list)
    comparaisons: list = field(default_factory=list)
    echeancier: object | None = None
    releve: dict | None = None
    chemins: list[Path] = field(default_factory=list)

    @property
    def total_ht(self) -> float:
        return self.resultat.totaux["total_ht"]

    def resume(self) -> dict:
        r = self.resultat
        stats = self.analyse.stats() if self.analyse else {}
        return {
            "projet": r.projet.nom, "code": r.projet.code, "phase": r.projet.phase,
            "provider": r.provider, "total_ht": r.totaux["total_ht"],
            "nb_ouvrages": len(r.ouvrages),
            "nb_chiffrees": r.totaux["nb_lignes_chiffrees"],
            "nb_non_chiffrees": r.totaux["nb_lignes_non_chiffrees"],
            "analyse": stats,
            "variantes": [{"code": v.code, "libelle": v.libelle, "total_ht": v.total_ht,
                           "ecart_ht": v.ecart_ht, "ecart_pct": v.ecart_pct}
                          for v in self.variantes],
            "offres": [{"entreprise": c.offre.entreprise, "total_ht": c.total_ht,
                        "ecart_ht": c.ecart_ht, "ecart_pct": c.ecart_pct,
                        "verdict": c.verdict, "rang": c.rang,
                        "nb_absentes": c.nb_absentes, "nb_aberrantes": c.nb_aberrantes}
                       for c in self.comparaisons],
            "echeancier": self.echeancier.resume() if self.echeancier else {},
        }


def _dpgf_fournie(dossier: Path) -> list:
    """DPGF fournie avec le dossier : celle du fichier `DPGF_vierge.csv`, sinon la premiere."""
    contrat = dossier / "DPGF_vierge.csv"
    candidats = [contrat] if contrat.exists() else []
    candidats += [p for p in sorted(dossier.glob("*.csv")) if p != contrat]
    for chemin in candidats:
        try:
            lignes = ingest.charger_dpgf(chemin)
        except Exception:
            continue
        if lignes:
            return lignes
    return []


def executer_dossier(racine: Path, dossier: str, mode_llm: str = "auto",
                     progress=None, pieces=None, dpgf_fourni=None,
                     avertissements: list[str] | None = None,
                     dossier_sortie: Path | None = None) -> Execution:
    """Chiffre le dossier `data/<dossier>` et ecrit tous les livrables."""
    racine = Path(racine)
    dossier_dce = racine / "data" / dossier
    resultat = pipeline.executer(racine, dossier=dossier, mode_llm=mode_llm,
                                 verbeux=False, progress=progress)

    if pieces is None:
        pieces = ingest_dce.decrire_pieces(dossier_dce)
    if dpgf_fourni is None:
        dpgf_fourni = _dpgf_fournie(dossier_dce)

    variantes_resultats = []
    fichier_variantes = dossier_dce / "variantes.csv"
    if fichier_variantes.exists():
        biblio = ingest.charger_bibliotheque(resultat.chemin_biblio)
        variantes_resultats = [variantes_mod.appliquer_variante(resultat, v, biblio)
                               for v in variantes_mod.charger_variantes(fichier_variantes)]

    # ---- offres reçues et échéancier prévisionnel (v0.6) -------------------
    nb_alertes_avant = len(resultat.alertes)
    offres = offres_mod.charger_offres(dossier_dce)
    comparaisons = offres_mod.comparer(resultat, offres) if offres else []
    if comparaisons:
        resultat.alertes.extend(offres_mod.alertes(comparaisons))
    if progress is not None:
        progress("Offres reçues", (
            f"{len(comparaisons)} offre(s) comparée(s), "
            f"{len(resultat.alertes) - nb_alertes_avant} point(s) ajouté(s)"
            if comparaisons else "aucune offre déposée"))
    echeancier = echeancier_mod.construire(
        resultat, echeancier_mod.charger_planning(dossier_dce))
    if progress is not None:
        progress("Échéancier prévisionnel", (
            f"{echeancier.duree_mois} mois — {echeancier.source}"
            if echeancier.mois else "montant nul, aucun échéancier"))

    # ---- releve sur plans (v0.7) : la note et ses controles avant l'analyse -------
    sortie = Path(dossier_sortie) if dossier_sortie else racine / "out" / dossier
    # le chiffrage est passé **au regard** : la note compare, elle ne reporte rien
    releve = plans_mod.ecrire_livrables(sortie, dossier_dce, resultat.projet.nom, resultat)
    if releve["annotations"]:
        resultat.alertes.extend(plans_mod.alertes_releves(releve["annotations"],
                                                          releve["comparaison"] or None))
        if progress is not None:
            progress("Relevé sur plans",
                     f"{len(releve['annotations'])} page(s) annotée(s), "
                     f"{len(releve['synthese']['locaux'])} local(aux), "
                     f"{len(releve['synthese']['besoins_manquants'])} besoin(s) à lever · "
                     f"{releve['synthese']['validation']['validees']} grandeur(s) validée(s) "
                     f"sur {releve['synthese']['validation']['total']}")

    analyse = analyse_mod.analyser(resultat, pieces, dpgf_fourni,
                                   avertissements or [], variantes_resultats)
    chemins = deliverables.tout_ecrire(sortie, resultat, analyse=analyse,
                                       variantes=variantes_resultats,
                                       comparaisons=comparaisons, echeancier=echeancier)
    analyse_mod.ecrire_rapport_analyse(sortie / "rapport_analyse.md", analyse, resultat)
    variantes_mod.ecrire_rapport_variantes(sortie / "rapport_variantes.md",
                                          variantes_resultats, resultat)
    offres_mod.ecrire_comparaison_csv(sortie / "comparaison_offres.csv", comparaisons)
    echeancier_mod.ecrire_csv(sortie / "echeancier_previsionnel.csv", echeancier)
    offres_mod.ecrire_rapport(sortie / "analyse_offres.md", comparaisons, resultat)
    echeancier_mod.ecrire_rapport(sortie / "echeancier.md", echeancier, resultat)
    rapport = sortie / "rapport_agent.html"
    report.ecrire_rapport_html(rapport, resultat)
    chemins += [sortie / "rapport_analyse.md", sortie / "rapport_variantes.md", rapport,
                sortie / "analyse_offres.md", sortie / "echeancier.md",
                sortie / "comparaison_offres.csv", sortie / "echeancier_previsionnel.csv",
                sortie / "note_plans.md", sortie / "caracteristiques_locaux.csv"]
    if "releves" in releve["chemins"]:
        chemins.append(sortie / "plans_releves_annotes.csv")
    for cle in ("metres_valides", "journal_metres", "comparaison"):
        if cle in releve["chemins"]:
            chemins.append(releve["chemins"][cle])
    return Execution(resultat=resultat, analyse=analyse, variantes=variantes_resultats,
                     comparaisons=comparaisons, echeancier=echeancier, chemins=chemins,
                     releve=releve)


def resume_detaille(resultat, analyse, variantes_resultats,
                    comparaisons=None, echeancier=None, releve=None) -> dict:
    """Vue serialisable d'une execution : service HTTP et export HTML statique."""
    comparaisons = comparaisons or []
    releve = releve or {}
    annotations = releve.get("annotations") or []
    synthese = releve.get("synthese") or {}
    return {
        "projet": resultat.projet.nom, "code": resultat.projet.code,
        "phase": resultat.projet.phase, "provider": resultat.provider,
        "total_ht": resultat.totaux["total_ht"],
        "incertitude_pct": resultat.projet.incertitude_pct,
        "nb_ouvrages": len(resultat.ouvrages),
        "nb_chiffrees": resultat.totaux["nb_lignes_chiffrees"],
        "nb_non_chiffrees": resultat.totaux["nb_lignes_non_chiffrees"],
        "prix_m2": round(resultat.prix_m2, 0) if resultat.prix_m2 else None,
        "analyse": analyse.stats(),
        "releve_plans": {
            "pages": len(annotations),
            "surface": synthese.get("surface_totale", 0.0),
            "nb_locaux": len(synthese.get("locaux") or []),
            "nb_lineaires": len(synthese.get("lineaires") or []),
            "nb_besoins": len(synthese.get("besoins") or []),
            "nb_manquants": len(synthese.get("besoins_manquants") or []),
            "locaux": [{
                "nom": l.nom,
                "type": plans_mod.TYPES_LOCAUX.get(l.type, {}).get("libelle", l.type),
                "type_cle": l.type, "plan": a.plan, "page": a.page + 1,
                "surface": round(c.surface_sol, 2), "perimetre": round(c.perimetre, 2),
                "hauteur": l.hauteur, "murs": round(c.surface_murs, 2),
                "plafond": round(c.surface_plafond, 2),
                "plinthes": round(c.lineaire_plinthes, 2),
                "portes": c.nb_portes, "fenetres": c.nb_fenetres,
                "commentaire": l.commentaire,
            } for a, l, c in (synthese.get("locaux") or [])],
            "manquants": [{
                "local": b.local_nom, "lot": b.lot, "besoin": b.besoin,
                "quantite": round(b.quantite, 2), "unite": b.unite, "regle": b.regle,
            } for b in (synthese.get("besoins_manquants") or [])][:40],
            "par_lot": synthese.get("par_lot") or {},
            # v0.8 : ce qui est visé, et ce que la DPGF dit en regard
            "validation": synthese.get("validation") or {},
            "regard": releve.get("regard") or {},
            "comparaison": releve.get("comparaison") or [],
        },
        "nomenclature": getattr(resultat, "nomenclature", {}) or {},
        "diff": [{"ref": d.ref_cctp, "designation": d.designation, "nature": d.nature,
                  "qte_fournie": d.quantite_fournie, "qte_agent": d.quantite_agent,
                  "unite": d.unite, "ecart": d.ecart, "ecart_pct": d.ecart_pct,
                  "montant": d.montant, "commentaire": d.commentaire}
                 for d in analyse.diff],
        "constats": [{"piece": c.piece, "code": c.code, "gravite": c.gravite,
                      "constat": c.constat, "detail": c.detail, "action": c.action}
                     for c in analyse.constats],
        "pieces": [{"nom": p.nom, "type": p.type, "octets": p.octets, "pages": p.pages,
                    "lisible": p.lisible, "extrait": (p.extrait or "")[:300],
                    "avertissement": p.avertissement or ""} for p in analyse.pieces],
        "dpgf": [{"lot": o.lot, "ref": o.ref_cctp, "designation": o.designation,
                  "unite": o.unite, "quantite": o.quantite,
                  "pu": o.prix_vente_propose, "montant": o.montant,
                  "statut": o.statut, "confiance": o.confiance,
                  "source": (o.source_prix or "")[:110]} for o in resultat.ouvrages],
        "variantes": [{"code": v.code, "libelle": v.libelle, "total_ht": v.total_ht,
                       "ecart_ht": v.ecart_ht, "ecart_pct": v.ecart_pct,
                       "nb_modifiees": len(v.lignes_modifiees),
                       "nb_ajouts": sum(1 for l in v.lignes_modifiees
                                        if l.nature == "ajoutee")}
                      for v in variantes_resultats],
        "variantes_detail": [{"code": v.code, "libelle": v.libelle,
                              "description": v.description, "total_ht": v.total_ht,
                              "ecart_ht": v.ecart_ht, "ecart_pct": v.ecart_pct,
                              "lignes": [{"ref": l.ref_cctp, "designation": l.designation,
                                          "nature": l.nature, "quantite": l.quantite,
                                          "pu_base": l.pu_base, "pu_variante": l.pu_variante,
                                          "montant_base": l.montant_base,
                                          "montant_variante": l.montant_variante,
                                          "ecart": l.ecart, "commentaire": l.commentaire}
                                         for l in v.lignes_modifiees]}
                             for v in variantes_resultats],
        "offres": [{"entreprise": c.offre.entreprise,
                    "fichier": c.offre.chemin.name,
                    "total_ht": c.total_ht, "ecart_ht": c.ecart_ht,
                    "ecart_pct": c.ecart_pct, "verdict": c.verdict,
                    "commentaire": c.commentaire, "rang": c.rang,
                    "nb_concordantes": c.nb_concordantes,
                    "nb_aberrantes": c.nb_aberrantes, "nb_absentes": c.nb_absentes,
                    "nb_en_trop": c.nb_en_trop,
                    "nb_unites_divergentes": c.nb_unites_divergentes,
                    "avertissements": c.offre.avertissements,
                    "lignes": [{"ref": l.ref, "designation": l.designation,
                                "unite": l.unite, "pu_agent": l.pu_agent,
                                "pu_offre": l.pu_offre, "ecart": l.ecart,
                                "ecart_pct": l.ecart_pct, "nature": l.nature,
                                "commentaire": l.commentaire}
                               for l in c.lignes
                               if l.nature != "concordante"]}
                   for c in comparaisons],
        "echeancier": echeancier.resume() if echeancier else {},
    }
