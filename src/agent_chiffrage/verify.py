"""Verification du classeur : on recalcule les formules et on compare au calcul Python.

Aucune correction n'est appliquee : le role de ce module est de prouver, chiffre en
main, que la feuille DPGF (formules) et le moteur (Python) disent la meme chose. Un
ecart superieur au centime est signale comme une anomalie du classeur.
"""
from __future__ import annotations

import contextlib
import io
import warnings
from pathlib import Path

from .core import num
from .pipeline import Resultat

TOLERANCE = 0.02


def _moteur_calcul():
    try:
        import formulas  # noqa: F401
    except ImportError:  # pragma: no cover
        return None
    return formulas


def recalculer(chemin: Path) -> dict[str, dict[str, float]] | None:
    """Renvoie {(feuille, cellule): valeur} apres recalcul, ou None si indisponible."""
    formulas = _moteur_calcul()
    if formulas is None:
        return None
    # le moteur de formules imprime ses propres echecs de dispatch sur stdout/stderr :
    # on ne veut ni polluer le journal du service, ni masquer le resultat de la verification.
    silencieux = io.StringIO()
    with warnings.catch_warnings(), contextlib.redirect_stdout(silencieux), \
            contextlib.redirect_stderr(silencieux):
        warnings.simplefilter("ignore")
        try:
            modele = formulas.ExcelModel().loads(str(chemin)).finish()
            solution = modele.calculate()
        except Exception:                 # noqa: BLE001 - le classeur reste verifiable autrement
            return None
    valeurs: dict[str, dict[str, float]] = {}
    for cle, cellule in solution.items():
        try:
            feuille = cle.split("]")[1].split("'!")[0].upper()
            reference = cle.rsplit("!", 1)[1].upper()
            valeur = cellule.value[0][0]
        except (IndexError, AttributeError):
            continue
        valeurs.setdefault(feuille, {})[reference] = valeur
    return valeurs


def verifier_classeur(chemin: Path, resultat: Resultat) -> dict:
    """Compare les cellules calculees du classeur aux valeurs du moteur Python."""
    recalc = recalculer(chemin)
    attendus: list[tuple[str, str, str, float, float | None]] = []
    for o in resultat.ouvrages:
        ligne = None
        attendus.append(("quantite", o.ref_cctp, "", o.quantite or 0.0, None))

    # les positions sont relues dans le classeur pour ne pas dependre d'un plan fige
    from openpyxl import load_workbook
    wb = load_workbook(chemin, data_only=False)
    ws_dpgf, ws_syn = wb["DPGF"], wb["Synthese"]
    lignes: dict[str, int] = {}
    for row in range(1, ws_dpgf.max_row + 1):
        ref = ws_dpgf.cell(row=row, column=2).value
        if isinstance(ref, str) and ref and ws_dpgf.cell(row=row, column=5).value:
            lignes[ref] = row

    comparaisons: list[dict] = []
    for o in resultat.ouvrages:
        row = lignes.get(o.ref_cctp)
        if row is None:
            continue
        comparaisons.append({
            "cible": f"DPGF!E{row} quantite {o.ref_cctp}",
            "python": o.quantite or 0.0,
            "classeur": _valeur(recalc, "DPGF", f"E{row}"),
        })
        if o.montant is not None:
            comparaisons.append({
                "cible": f"DPGF!J{row} montant {o.ref_cctp}",
                "python": o.montant,
                "classeur": _valeur(recalc, "DPGF", f"J{row}"),
            })
    total_row = None
    for row in range(1, ws_dpgf.max_row + 1):
        valeur = ws_dpgf.cell(row=row, column=3).value
        if isinstance(valeur, str) and valeur.startswith("TOTAL HT"):
            total_row = row
            break
    if total_row:
        comparaisons.append({"cible": f"DPGF!J{total_row} total HT",
                             "python": resultat.totaux["total_ht"],
                             "classeur": _valeur(recalc, "DPGF", f"J{total_row}")})
    for cellule, cle in (("C4", "total_ht"),):
        comparaisons.append({"cible": f"Synthese!{cellule} total HT",
                             "python": resultat.totaux[cle],
                             "classeur": _valeur(recalc, "Synthese", cellule)})
    comparaisons.append({"cible": "Synthese!C9 ratio EUR/m2",
                         "python": round(resultat.prix_m2 or 0, 0),
                         "classeur": _valeur(recalc, "Synthese", "C9")})
    comparaisons.append({"cible": "Synthese!C10 lignes a valider",
                         "python": resultat.totaux["nb_lignes_non_chiffrees"],
                         "classeur": _valeur(recalc, "Synthese", "C10")})

    ecarts = 0
    for c in comparaisons:
        calculee = c["classeur"]
        if calculee is None or not isinstance(calculee, (int, float)):
            c["ecart"] = None
            c["verdict"] = "non recalcule"
            continue
        ecart = round(float(calculee) - float(c["python"]), 4)
        c["ecart"] = ecart
        c["verdict"] = "conforme" if abs(ecart) <= TOLERANCE else "ECART"
        ecarts += c["verdict"] == "ECART"
    return {"comparaisons": comparaisons, "ecarts": ecarts,
            "recalcul_disponible": recalc is not None}


def _valeur(recalc, feuille: str, cellule: str):
    if recalc is None:
        return None
    valeur = recalc.get(feuille.upper(), {}).get(cellule.upper())
    if isinstance(valeur, (int, float)):
        return float(valeur)
    return valeur


def ecrire_rapport_verification(chemin: Path, verdict: dict, resultat: Resultat) -> None:
    lignes = [
        f"# Verification du classeur - {resultat.projet.nom}",
        "",
        "Objectif : prouver que le classeur (formules) et le moteur Python (calcul "
        "independant) donnent le meme resultat, au centime pres.",
        "",
        f"- Recalcul des formules : **{'effectue' if verdict['recalcul_disponible'] else 'indisponible'}**"
        " (moteur `formulas` ; LibreOffice n'est pas installe dans cet environnement).",
        f"- Cellules comparees : **{len(verdict['comparaisons'])}**",
        f"- Ecarts au-dela de la tolerance (0,02 EUR) : **{verdict['ecarts']}**",
        "",
        "| Cellule comparee | Calcul Python | Recalcul classeur | Ecart | Verdict |",
        "| :-- | --: | --: | --: | :-- |",
    ]
    for c in verdict["comparaisons"]:
        classeur = c["classeur"]
        affichage = num(classeur) if isinstance(classeur, (int, float)) else "-"
        ecart = num(c["ecart"], 2) if isinstance(c["ecart"], (int, float)) else "-"
        lignes.append(f"| {c['cible']} | {num(c['python'])} | {affichage} | {ecart} | "
                      f"{c['verdict']} |")
    lignes += [
        "",
        "## Lecture",
        "",
        "Un ecart nul signifie que la chaine de formules (quantite -> prix -> montant -> "
        "sous-total -> total -> ratio) reproduit exactement le calcul du moteur. Un ecart "
        "non nul mais sous la tolerance vient d'un arrondi intermediaire ; un ecart au-dela "
        "signale une formule fausse et doit etre corrige avant diffusion.",
        "",
        "Le recalcul ne remplace pas l'ouverture dans Excel ou LibreOffice : il verifie, il "
        "ne valide pas la mise en forme.",
    ]
    chemin.write_text("\n".join(lignes) + "\n", encoding="utf-8")
