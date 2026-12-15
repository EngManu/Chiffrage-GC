"""Validation du métré : chaque grandeur est modifiable, et rien n'entre dans la DPGF.

Principe
--------
Le relevé sur plans produit des grandeurs **calculées**. Elles ne sont pas des vérités :
l'économiste peut les corriger (une cloison non dessinée, une trémie, une hauteur réelle),
puis les **valider** une par une. La DPGF du dossier reste intacte : le métré est comparé
**au regard**, jamais injecté. Trois états, et un seul mot d'ordre : rien n'est retenu sans
une validation explicite.

  - *à valider* : la valeur calculée est proposée, personne ne l'a encore regardée ;
  - *corrigée, à valider* : l'économiste a saisi une autre valeur (avec un motif) ;
  - *validée* : la valeur retenue a été validée, avec un nom et une date ;
  - *à revalider* : la valeur a changé **après** validation — la validation est caduque.

Ce module porte les règles ; `plans.py` porte la géométrie et les annotations.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

from .core import num

# --------------------------------------------------------------------------- #
# Grandeurs soumises à validation
# --------------------------------------------------------------------------- #
GRANDEURS: dict[str, tuple[str, str]] = {
    "surface_sol": ("Surface au sol", "m2"),
    "surface_murs": ("Surface de murs", "m2"),
    "surface_plafond": ("Surface de plafond", "m2"),
    "lineaire_plinthes": ("Plinthes", "ml"),
}

STATUTS = ("à valider", "corrigée, à valider", "validée", "à revalider")
TOLERANCE = 0.01          # en deçà, la correction est un arrondi, pas une modification
SEUIL_ECART_DPGF = 15.0   # % au-delà duquel l'écart avec la DPGF est signalé

# correspondance grandeur -> lot de la nomenclature (pour le regard sur la DPGF)
LOT_DE_GRANDEUR = {
    "surface_sol": "11", "lineaire_plinthes": "11",
    "surface_murs": "12", "surface_plafond": "09",
}


def _nombre(valeur) -> float | None:
    if valeur is None or valeur == "":
        return None
    try:
        return float(str(valeur).replace(",", ".").replace(" ", ""))
    except (TypeError, ValueError):
        return None


# --------------------------------------------------------------------------- #
# Valeurs calculées / retenues / statut
# --------------------------------------------------------------------------- #
def valeurs(local, px_par_metre: float, caracteristiques=None) -> dict[str, dict]:
    """Pour chaque grandeur : valeur calculée, valeur retenue, écart, motif, statut.

    La valeur retenue est celle que l'économiste a saisie si elle existe, sinon la valeur
    calculée. Le statut dit exactement où en est la validation — il ne lisse rien.
    """
    if caracteristiques is None:
        from .plans import caracteristiques as calculer
        caracteristiques = calculer(local, px_par_metre)
    calculees = {
        "surface_sol": caracteristiques.surface_sol,
        "surface_murs": caracteristiques.surface_murs,
        "surface_plafond": caracteristiques.surface_plafond,
        "lineaire_plinthes": caracteristiques.lineaire_plinthes,
    }
    sortie: dict[str, dict] = {}
    for cle, (libelle, unite) in GRANDEURS.items():
        calculee = round(calculees[cle], 3)
        correction = (getattr(local, "corrections", None) or {}).get(cle) or {}
        saisie = _nombre(correction.get("valeur"))
        retenue = calculee if saisie is None else round(saisie, 3)
        motif = str(correction.get("motif") or "").strip()
        visa = (getattr(local, "validation", None) or {}).get(cle) or {}
        validee = _nombre(visa.get("valeur"))
        if validee is not None and abs(validee - retenue) <= TOLERANCE:
            statut = "validée"
        elif visa:
            statut = "à revalider"
        elif saisie is not None and abs(retenue - calculee) > TOLERANCE:
            statut = "corrigée, à valider"
        else:
            statut = "à valider"
        sortie[cle] = {
            "libelle": libelle, "unite": unite,
            "calculee": calculee, "retenue": retenue,
            "ecart": round(retenue - calculee, 3),
            "motif": motif, "statut": statut,
            "valide_par": str(visa.get("par") or ""), "valide_le": str(visa.get("le") or ""),
            "lot": LOT_DE_GRANDEUR[cle],
        }
    return sortie


def appliquer_retenues(caracteristiques, valeurs_local: dict[str, dict]):
    """Reporte les valeurs retenues sur les caractéristiques, avant de calculer les besoins."""
    for cle, v in valeurs_local.items():
        if hasattr(caracteristiques, cle):
            setattr(caracteristiques, cle, float(v["retenue"]))
    return caracteristiques


def etat_local(valeurs_local: dict[str, dict]) -> str:
    """Statut d'ensemble d'un local : le plus défavorable l'emporte, sans arrondi flatteur."""
    statuts = {v["statut"] for v in valeurs_local.values()}
    for statut, libelle in (("à revalider", "à revalider"),
                            ("corrigée, à valider", "corrigée, à valider"),
                            ("à valider", "à valider"),
                            ("validée", "validée")):
        if statut in statuts:
            return libelle
    return "validée"


def synthese_validation(annotations) -> dict:
    """Compte les grandeurs par statut : c'est l'indicateur de maturité du métré."""
    compteurs = {s: 0 for s in STATUTS}
    total = 0
    for a in annotations:
        for local in a.locaux:
            for v in valeurs(local, a.echelle).values():
                compteurs[v["statut"]] += 1
                total += 1
    validees = compteurs["validée"]
    return {
        "total": total, "par_statut": compteurs, "validees": validees,
        "reste_a_valider": total - validees,
        "part_validee": round(100.0 * validees / total, 1) if total else 0.0,
        "termine": total > 0 and validees == total,
    }


# --------------------------------------------------------------------------- #
# Modification et validation
# --------------------------------------------------------------------------- #
def corriger(local, grandeur: str, valeur, motif: str = "") -> None:
    """Fixe une valeur retenue. Une validation antérieure devient caduque (C36/C37)."""
    if grandeur not in GRANDEURS:
        raise ValueError(f"grandeur inconnue : {grandeur}")
    nombre = _nombre(valeur)
    local.corrections = dict(getattr(local, "corrections", None) or {})
    if nombre is None:
        local.corrections.pop(grandeur, None)
        return
    local.corrections[grandeur] = {"valeur": round(nombre, 3), "motif": str(motif or "").strip()}


def reprendre_calcul(local, grandeur: str | None = None) -> None:
    """Efface la correction (et la validation) : la valeur calculée redevient la référence."""
    local.corrections = dict(getattr(local, "corrections", None) or {})
    local.validation = dict(getattr(local, "validation", None) or {})
    cles = [grandeur] if grandeur else list(local.corrections)
    for cle in cles:
        local.corrections.pop(cle, None)
        local.validation.pop(cle, None)


def valider_local(local, px_par_metre: float, par: str = "économiste",
                  le: str = "", grandeurs: list[str] | None = None) -> dict:
    """Valide les valeurs retenues d'un local (toutes, ou celles demandées)."""
    local.validation = dict(getattr(local, "validation", None) or {})
    valeurs_local = valeurs(local, px_par_metre)
    cles = grandeurs or list(GRANDEURS)
    for cle in cles:
        if cle not in valeurs_local:
            continue
        local.validation[cle] = {"valeur": valeurs_local[cle]["retenue"],
                                 "par": par or "économiste", "le": le}
    return valeurs_local


def devalider_local(local, grandeurs: list[str] | None = None) -> None:
    local.validation = dict(getattr(local, "validation", None) or {})
    for cle in (grandeurs or list(local.validation)):
        local.validation.pop(cle, None)


# --------------------------------------------------------------------------- #
# Le regard sur la DPGF — comparaison, jamais injection
# --------------------------------------------------------------------------- #
def _unite_normale(unite: str) -> str:
    u = (unite or "").strip().lower().replace("²", "2").replace("³", "3")
    return {"m": "ml", "ml": "ml", "m2": "m2", "u": "u", "ens": "ens", "kg": "kg"}.get(u, u)


def comparer_dpgf(synthese: dict, resultat, seuil: float = SEUIL_ECART_DPGF) -> list[dict]:
    """Met le métré relevé **en regard** des quantités de la DPGF, lot par lot.

    La comparaison se fait sur les totaux par lot et par unité : apparier ligne à ligne un
    local et un article de DPGF serait une supposition. L'écart est donné en valeur et en
    pourcentage, avec un statut de lecture. Aucune quantité de la DPGF n'est modifiée.
    """
    releve: dict[tuple[str, str], float] = {}
    for lot, unites in (synthese.get("par_lot") or {}).items():
        for unite, quantite in unites.items():
            cle = (str(lot), _unite_normale(unite))
            releve[cle] = round(releve.get(cle, 0.0) + float(quantite), 2)

    dpgf: dict[tuple[str, str], dict] = {}
    for o in getattr(resultat, "ouvrages", []) or []:
        if not getattr(o, "quantite", None):
            continue
        cle = (str(o.lot), _unite_normale(o.unite))
        entree = dpgf.setdefault(cle, {"quantite": 0.0, "lignes": 0})
        entree["quantite"] = round(entree["quantite"] + float(o.quantite), 2)
        entree["lignes"] += 1

    lignes: list[dict] = []
    for cle in sorted(set(releve) | set(dpgf)):
        lot, unite = cle
        q_dpgf = dpgf.get(cle, {}).get("quantite", 0.0)
        q_releve = releve.get(cle, 0.0)
        ecart = round(q_releve - q_dpgf, 2)
        ecart_pct = round(100.0 * ecart / q_dpgf, 1) if q_dpgf else None
        if q_dpgf and q_releve:
            statut = "concordant" if abs(ecart_pct) <= seuil else "écart à examiner"
        elif q_releve:
            # le plan relève un lot que la DPGF ne couvre pas : ce n'est pas une erreur,
            # c'est un périmètre plus large que la consultation
            statut = "lot hors périmètre DPGF"
        else:
            statut = "aucun relevé sur ce lot"
        lignes.append({
            "lot": lot, "unite": unite, "dpgf": round(q_dpgf, 2), "releve": round(q_releve, 2),
            "ecart": ecart, "ecart_pct": ecart_pct, "statut": statut,
            "lignes_dpgf": dpgf.get(cle, {}).get("lignes", 0),
        })
    return lignes


def totaux_regard(comparaison: list[dict]) -> dict:
    """Ce que dit la comparaison : combien de couples comparables, combien à examiner."""
    communs = [l for l in comparaison
               if l["dpgf"] > 0 and l["releve"] > 0]
    return {
        "lignes": len(comparaison),
        "comparables": len(communs),
        "concordantes": sum(1 for l in communs if l["statut"] == "concordant"),
        "signalees": sum(1 for l in communs if l["statut"] == "écart à examiner"),
        "hors_perimetre": sum(1 for l in comparaison
                              if l["statut"] == "lot hors périmètre DPGF"),
        "sans_releve": sum(1 for l in comparaison
                           if l["statut"] == "aucun relevé sur ce lot"),
        "ecart_max": max((abs(l["ecart_pct"] or 0) for l in communs), default=0.0),
        "seuil": SEUIL_ECART_DPGF,
    }


# --------------------------------------------------------------------------- #
# Contrôles (C36 à C38) — branchés dans le moteur via `plans.alertes_releves`
# --------------------------------------------------------------------------- #
def alertes(annotations) -> list:
    """Trois contrôles de plus : correction sans motif, métré non validé, écart avec la DPGF."""
    from .plans import AlerteReleve

    sortie: list = []
    sans_motif, a_valider, revalider = [], [], []
    for a in annotations:
        for local in a.locaux:
            for cle, v in valeurs(local, a.echelle).items():
                if v["statut"] == "corrigée, à valider" and not v["motif"]:
                    sans_motif.append((local, cle, v))
                elif v["statut"] == "à valider":
                    a_valider.append((local, cle, v))
                elif v["statut"] == "à revalider":
                    revalider.append((local, cle, v))
    if sans_motif:
        local, cle, v = sans_motif[0]
        sortie.append(AlerteReleve(
            "C36", "majeur",
            f"{len(sans_motif)} grandeur(s) corrigée(s) sans motif — "
            f"« {v['libelle']} » de {local.nom}",
            local.nom,
            "Une valeur retenue qui s'écarte du calcul doit pouvoir s'expliquer : trémie, "
            "cloison non dessinée, hauteur réelle. Le motif est ce qui rend la note "
            "défendable en réunion."))
    if revalider:
        local, cle, v = revalider[0]
        sortie.append(AlerteReleve(
            "C37", "majeur",
            f"{len(revalider)} grandeur(s) modifiée(s) après validation — "
            f"« {v['libelle']} » de {local.nom}",
            local.nom,
            "La valeur a changé depuis le visa : la validation est caduque. Revalidez la "
            "grandeur, sinon la note présentera un visa qui ne correspond plus au chiffre."))
    if a_valider:
        local, cle, v = a_valider[0]
        sortie.append(AlerteReleve(
            "C38", "information",
            f"{len(a_valider)} grandeur(s) encore à valider avant toute utilisation — "
            f"« {v['libelle']} » de {local.nom}",
            local.nom,
            "Le métré au regard n'entre pas dans la DPGF : il est là pour être relu. Tant "
            "que la validation n'est pas faite, la note reste un projet de relevé."))
    return sortie


def alertes_regard(comparaison: list[dict]) -> list:
    """Un écart notable entre le relevé et la DPGF est signalé, jamais corrigé d'office."""
    from .plans import AlerteReleve

    sortie = []
    for ligne in comparaison:
        if ligne["statut"] != "écart à examiner":
            continue
        sortie.append(AlerteReleve(
            "C39", "majeur",
            f"lot {ligne['lot']} en {ligne['unite']} : {num(ligne['releve'])} relevés pour "
            f"{num(ligne['dpgf'])} à la DPGF ({num(ligne['ecart_pct'], 1)} %)",
            f"lot {ligne['lot']}",
            "Écart entre ce que le plan donne et ce que la DPGF demande. Il ne se corrige pas "
            "tout seul : soit le plan a été mal relevé, soit la DPGF est à revoir — c'est "
            "exactement la question à poser au maître d'œuvre (C39)."))
    return sortie


# --------------------------------------------------------------------------- #
# Traces et exports
# --------------------------------------------------------------------------- #
def journal(annotations) -> list[dict]:
    """Trace de toutes les modifications et validations, dans l'ordre chronologique."""
    evenements: list[dict] = []
    for a in annotations:
        for local in a.locaux:
            for cle, correction in (getattr(local, "corrections", None) or {}).items():
                evenements.append({
                    "plan": a.plan, "page": a.page + 1, "local": local.nom,
                    "grandeur": cle, "type": "correction",
                    "valeur": correction.get("valeur"), "motif": correction.get("motif", ""),
                })
            for cle, visa in (getattr(local, "validation", None) or {}).items():
                evenements.append({
                    "plan": a.plan, "page": a.page + 1, "local": local.nom,
                    "grandeur": cle, "type": "validation",
                    "valeur": visa.get("valeur"), "par": visa.get("par", ""),
                    "le": visa.get("le", ""),
                })
    return evenements


def ecrire_metres_valides(chemin: Path, annotations) -> Path:
    """Une ligne par grandeur et par local : ce qui est calculé, ce qui est retenu, et l'état."""
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with chemin.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["plan", "page", "local", "local_id", "grandeur", "libelle", "unite",
                    "valeur_calculee", "valeur_retenue", "ecart", "motif",
                    "statut", "valide_par", "valide_le"])
        for a in annotations:
            for local in a.locaux:
                for cle, v in valeurs(local, a.echelle).items():
                    w.writerow([a.plan, a.page + 1, local.nom, local.id, cle, v["libelle"],
                                v["unite"], num(v["calculee"], 3), num(v["retenue"], 3),
                                num(v["ecart"], 3), v["motif"], v["statut"],
                                v["valide_par"], v["valide_le"]])
    return chemin


def ecrire_comparaison(chemin: Path, comparaison: list[dict]) -> Path:
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with chemin.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["lot", "unite", "quantite_dpgf", "quantite_relevee", "ecart",
                    "ecart_pct", "statut", "lignes_dpgf"])
        for l in comparaison:
            w.writerow([l["lot"], l["unite"], num(l["dpgf"], 2), num(l["releve"], 2),
                        num(l["ecart"], 2),
                        # un pourcentage n'a de sens que si les deux quantités existent
                        "" if (l["ecart_pct"] is None or not l["dpgf"] or not l["releve"])
                        else num(l["ecart_pct"], 1),
                        l["statut"], l["lignes_dpgf"]])
    return chemin


def ecrire_journal(chemin: Path, annotations) -> Path:
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    charge = {"evenements": journal(annotations),
              "synthese": synthese_validation(annotations)}
    chemin.write_text(json.dumps(charge, ensure_ascii=False, indent=1), encoding="utf-8")
    return chemin
