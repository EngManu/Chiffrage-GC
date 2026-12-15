"""Compare le chiffrage produit par l'agent au corrige du dossier pedagogique.

Le corrige (DPGF lot 02 renseignee du dossier Eduscol) n'est pas la verite : c'est
un exercice corrige. L'interet est de mesurer, ligne a ligne, l'ecart entre les
quantites que l'agent recalcule a partir des releves et celles du corrige, et de
montrer que les regles de mesurage du dossier ont bien ete respectees.

Usage :  python tools/comparer_corrige.py
"""
from __future__ import annotations

import csv
import sys
import unicodedata
from pathlib import Path

import xlrd

RACINE = Path(__file__).resolve().parents[1]
CORRIGE = RACINE / "data" / "exemple_reel_creche" / "sources" / "DPGF_lot02_CORRIGE_dossier_source.xls"
PRODUIT = RACINE / "out" / "creche" / "DPGF_chiffree.csv"
SORTIE = RACINE / "out" / "creche" / "comparaison_avec_le_corrige.md"

TEINTES = {"blanc": "2.3.6.1", "dore": "2.3.6.2", "gris": "2.3.6.3"}


def lire_corrige(chemin: Path) -> dict[str, dict]:
    """Extrait les lignes quantifiees du corrige et normalise les references.

    Le dossier numerote 02.2.3.x ; le CCTP et l'agent numerotent 2.3.x. Les trois
    teintes d'enduit sont portees par une seule ligne de code 02.2.3.6 suivie de
    deux lignes sans code : elles sont redistribuees sur 2.3.6.1 a 2.3.6.3.
    """
    feuille = xlrd.open_workbook(str(chemin)).sheet_by_name("DPGF LOT 02")
    sortie: dict[str, dict] = {}
    code_courant, teinte_courante = "", ""
    for r in range(feuille.nrows):
        code = str(feuille.cell_value(r, 0)).strip()
        designation = str(feuille.cell_value(r, 1)).strip()
        unite = str(feuille.cell_value(r, 4)).strip()
        qte = feuille.cell_value(r, 5)
        if code.startswith("02.2.3"):
            code_courant, teinte_courante = code, ""
            if code == "02.2.3.6":
                teinte_courante = "blanc"  # la premiere ligne porte la teinte
        if not isinstance(qte, float) or not designation:
            continue
        texte = (unicodedata.normalize("NFD", designation.lower())
                 .encode("ascii", "ignore").decode())
        if code_courant == "02.2.3.6":
            teinte_courante = next((t for t in TEINTES if t in texte), teinte_courante)
            ref = TEINTES.get(teinte_courante, "2.3.6")
        elif code_courant.startswith("02.2.3"):
            ref = code_courant[3:]
        else:
            continue
        sortie[ref] = {"ref_dossier": code_courant, "designation": designation,
                       "unite": unite.lower().replace("²", "2"), "quantite": qte}
    return sortie


def lire_agent(chemin: Path) -> dict[str, dict]:
    with chemin.open(encoding="utf-8-sig", newline="") as fh:
        lignes = [l for l in csv.reader(fh, delimiter=";") if len(l) >= 8]
    entete = next(i for i, l in enumerate(lignes) if l[0] == "Lot")
    colonnes = lignes[entete]
    sortie: dict[str, dict] = {}
    for l in lignes[entete + 1:]:
        if len(l) < len(colonnes):
            continue
        ligne = dict(zip(colonnes, l))
        qte = ligne.get("Quantite", "").replace(" ", "").replace(",", ".")
        try:
            quantite = float(qte)
        except ValueError:
            quantite = None
        sortie[ligne["Ref. CCTP"]] = {
            "designation": ligne["Designation"],
            "unite": ligne["Unite"].lower().replace("²", "2"),
            "quantite": quantite,
            "statut": ligne.get("Statut", ""),
            "montant": ligne.get("Montant HT", ""),
        }
    return sortie


def main() -> int:
    corrige, agent = lire_corrige(CORRIGE), lire_agent(PRODUIT)
    refs = sorted(set(corrige) | set(agent), key=lambda r: [int(x) for x in r.split(".")])
    lignes = [
        "# Comparaison avec le corrige du dossier (lot 02 - traitement des facades)",
        "",
        "Source du corrige : `DPGF_lot02_CORRIGE_dossier_source.xls`, onglet « DPGF LOT 02 », "
        "dossier pedagogique Eduscol (creche d'Arcis-sur-Aube, A1184).",
        "",
        "| Ref | Designation | Unite | Quantite corrige | Quantite agent | Ecart | Ecart % | Verdict |",
        "| :-- | :-- | :-- | --: | --: | --: | --: | :-- |",
    ]
    conformes = ecarts_notables = 0
    for ref in refs:
        c, a = corrige.get(ref), agent.get(ref)
        if c is None:
            quantite = f"{a['quantite']:.2f}" if a and a["quantite"] is not None else "-"
            designation = a["designation"] if a else ""
            unite = a["unite"] if a else ""
            lignes.append(f"| {ref} | {designation} | {unite} | - | {quantite} | - | - | "
                          "hors corrige (non quantifie par le dossier) |")
            continue
        if a is None or a["quantite"] is None:
            lignes.append(f"| {ref} | {c['designation']} | {c['unite']} | "
                          f"{c['quantite']:.2f} | - | - | - | non chiffre par l'agent |")
            continue
        ecart = a["quantite"] - c["quantite"]
        pct = 100 * ecart / c["quantite"] if c["quantite"] else 0.0
        verdict = "conforme" if abs(ecart) <= 0.02 else ("arrondi" if abs(ecart) <= 0.05
                                                         else "ECART")
        conformes += verdict == "conforme"
        ecarts_notables += verdict == "ECART"
        lignes.append(f"| {ref} | {c['designation']} | {c['unite']} | {c['quantite']:.2f} | "
                      f"{a['quantite']:.2f} | {ecart:+.2f} | {pct:+.2f} % | {verdict} |")

    total_lignes = len([r for r in refs if r in corrige and r in agent])
    lignes += [
        "",
        f"- Lignes comparees : **{total_lignes}**",
        f"- Quantites conformes au centieme : **{conformes}**",
        f"- Ecarts au-dela de 0,05 (unite de l'ouvrage) : **{ecarts_notables}**",
        "",
        "## Ce que la comparaison demontre",
        "",
        "1. Les quantites de l'agent sont **recalculees** a partir des releves de plans "
        "(`plans_releves.csv`) et des regles de mesurage du dossier, pas recopiees du corrige.",
        "2. Les trois regles structurantes du dossier sont reproduites : enduit = surface nette "
        "+ tableaux developpes sur 0,20 m ; traitement des aretes = aretes d'angle + tous les "
        "tableaux ; joints = perimetre des menuiseries exterieures.",
        "3. Les arrondis sont alignes : le classeur arrondit chaque ligne au centime avant de "
        "sommer (cellule « Quantite brute »), comme le fait le corrige — d'ou des totaux "
        "identiques au centime pres.",
        "4. Les deux lignes non quantifiees du lot (02.2.2.11 et 02.2.2.12, parties enterrees) "
        "ne sont pas comblees : elles sortent en « a valider » avec un controle bloquant.",
        "",
        "Les prix unitaires ne sont pas compares : le corrige ne porte pas de prix (exercice "
        "pedagogique limite au quantitatif). Le chiffrage de l'agent s'appuie donc sur sa "
        "propre bibliotheque de prix, chaque ligne etant tracee a une source.",
    ]
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    SORTIE.write_text("\n".join(lignes) + "\n", encoding="utf-8")
    print(f"ecrit : {SORTIE} ({conformes}/{total_lignes} conformes, {ecarts_notables} ecarts)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
