"""Etape 0 - ingestion : lecture et normalisation des pieces du DCE.

Le prototype s'appuie sur des entrees texte (markdown / csv), ce qui correspond a
la sortie d'un convertisseur type markitdown applique aux PDF du DCE. En
production, brancher ici : PDF -> markitdown, IFC -> ifcopenshell, XLSX -> openpyxl.
"""
from __future__ import annotations

import csv
import re
from pathlib import Path
from typing import Iterable

from .core import ArticleDPGF, Projet, cle_lot, parse_nombre


def charger_projet(chemin: Path) -> Projet:
    return Projet.depuis_json(chemin)


def decouvrir_cctp(dossier_dce: Path, projet: Projet) -> dict[str, tuple[Path, str]]:
    """Associe chaque CCTP a un batiment, via le nom de fichier (batiment_X)."""
    codes = {b.code.upper(): b.code for b in projet.batiments}
    sortie: dict[str, tuple[Path, str]] = {}
    for fichier in sorted(dossier_dce.glob("CCTP*")):
        if fichier.suffix.lower() not in {".md", ".txt", ".markdown"}:
            continue
        m = re.search(r"batiment[_-]?([A-Za-z0-9]+)", fichier.stem, re.IGNORECASE)
        code = m.group(1).upper() if m else "A"
        code = codes.get(code, code)
        sortie.setdefault(code, (fichier, fichier.read_text(encoding="utf-8")))
    return sortie


def charger_dpgf(chemin: Path) -> list[ArticleDPGF]:
    """Lit une DPGF vierge (csv ';') : lot;ref_cctp;designation;unite;quantite;prix_unitaire."""
    if not Path(chemin).exists():
        return []
    lignes: list[ArticleDPGF] = []
    with Path(chemin).open(encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh, delimiter=";"):
            if not (row.get("designation") or "").strip():
                continue
            lignes.append(
                ArticleDPGF(
                    lot=cle_lot(row.get("lot", "")),
                    ref_cctp=(row.get("ref_cctp") or "").strip(),
                    designation=(row.get("designation") or "").strip(),
                    unite=(row.get("unite") or "").strip(),
                    quantite=parse_nombre(row.get("quantite")),
                    prix_unitaire=parse_nombre(row.get("prix_unitaire")),
                )
            )
    return lignes


def charger_releves_plans(chemin: Path) -> list[dict]:
    """Quantitatif brut issu des plans : une ligne = un element graphique."""
    if not Path(chemin).exists():
        return []
    numeriques = ("surface_m2", "lineaire_ml", "hauteur_m", "nb_unites",
                  "nb_ouvertures", "surface_ouvertures_m2")
    contenu = Path(chemin).read_text(encoding="utf-8-sig")
    try:
        separateur = csv.Sniffer().sniff(contenu.splitlines()[0], delimiters=";,\t").delimiter
    except csv.Error:
        separateur = ";"
    rows = list(csv.DictReader(contenu.splitlines(), delimiter=separateur))
    for r in rows:
        for champ in numeriques:
            r[champ] = parse_nombre(r.get(champ)) or 0.0
        r["nb_unites"] = int(r.get("nb_unites") or 0)
        r["nb_ouvertures"] = int(r.get("nb_ouvertures") or 0)
    return rows


def chemin_bibliotheque(racine: Path, dossier_dce: Path) -> Path:
    """Bibliotheque propre au dossier si elle existe, sinon bibliotheque generale."""
    for nom in ("bibliotheque_prix.csv", "bibliotheque_prix.xlsx"):
        locale = Path(dossier_dce) / nom
        if locale.exists():
            return locale
    return Path(racine) / "data" / "bibliotheque" / "bibliotheque_prix.csv"


def charger_bibliotheque(chemin: Path) -> list[dict]:
    """Bibliotheque de prix unitaires (debourse sec documente).

    Accepte le CSV du dossier et, depuis la v0.6, un classeur Excel : une entreprise
    tient sa bibliotheque de prix dans Excel, lui demander un export CSV est une
    friction inutile.
    """
    chemin = Path(chemin)
    if chemin.suffix.lower() in {".xlsx", ".xls"}:
        from .ingest_dce import _lignes_xlsx
        brut = _lignes_xlsx(chemin)
        if not brut:
            return []
        entetes = [str(c) if c is not None else "" for c in brut[0]]
        rows = [{entetes[i]: (ligne[i] if i < len(ligne) else None)
                 for i in range(len(entetes))} for ligne in brut[1:]]
    else:
        with chemin.open(encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.DictReader(fh, delimiter=";"))
    for r in rows:
        r["lot"] = cle_lot(r.get("lot", ""))
        for champ in ("fournitures_eur", "main_oeuvre_eur", "materiel_eur", "taux_perte_pct"):
            r[champ] = parse_nombre(r.get(champ))
    return rows


def charger_ratios(chemin: Path) -> dict[str, dict]:
    with Path(chemin).open(encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh, delimiter=";"))
    sortie = {}
    for r in rows:
        sortie[cle_lot(r["lot"])] = {
            "libelle": r["libelle"],
            "part_min_pct": parse_nombre(r["part_min_pct"]) or 0.0,
            "part_max_pct": parse_nombre(r["part_max_pct"]) or 100.0,
            "famille": r.get("famille", ""),
        }
    return sortie
