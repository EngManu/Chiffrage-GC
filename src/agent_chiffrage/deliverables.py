"""Etape 5 - livrables : DPGF chiffree, note d'hypotheses, points a valider,
rapport de controles, tracabilite et journal d'execution."""
from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from . import verify, workbook
from .core import num, pct
from .pipeline import Resultat

COULEURS_STATUT = {
    "chiffre": "C6EFCE",
    "chiffre_a_verifier": "FFEB9C",
    "a_valider": "FFC7CE",
    "non_metree": "D9D9D9",
}
LIBELLES_STATUT = {
    "chiffre": "chiffre",
    "chiffre_a_verifier": "chiffre - a verifier",
    "a_valider": "a valider",
    "non_metree": "non metre",
}


def _entete(resultat: Resultat) -> list[str]:
    return [
        f"DPGF chiffree - {resultat.projet.nom}",
        f"Code projet {resultat.projet.code} | phase {resultat.projet.phase} | "
        f"date de reference {resultat.projet.date_reference} | "
        f"lecture {resultat.provider}",
    ]


# --------------------------------------------------------------------------- #
# DPGF chiffree
# --------------------------------------------------------------------------- #
COLONNES = ["Lot", "Ref. CCTP", "Designation", "Unite", "Quantite",
            "P.U. debourse sec", "P.U. vente propose", "Montant HT",
            "Statut", "Confiance", "Source du prix", "Tracabilite du metre"]


def ecrire_dpgf_csv(chemin: Path, resultat: Resultat) -> None:
    with chemin.open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.writer(fh, delimiter=";")
        writer.writerow(COLONNES)
        for o in resultat.ouvrages:
            writer.writerow([
                o.lot, o.ref_cctp, o.designation, o.unite,
                _fr(o.quantite), _fr(o.debourse_sec, 2), _fr(o.prix_vente_propose, 2),
                _fr(o.montant, 2), LIBELLES_STATUT.get(o.statut, o.statut),
                _fr(o.confiance, 2), o.source_prix or "",
                " | ".join(o.trace_metre),
            ])
        writer.writerow([])
        writer.writerow(["", "", "TOTAL HT chiffre", "", "", "", "", _fr(resultat.totaux["total_ht"], 2)])
        writer.writerow(["", "", f"Lignes non chiffrees ({resultat.totaux['nb_lignes_non_chiffrees']})", "", "", "", "", "a valider"])


def _fr(x, dec: int = 2) -> str:
    if x is None:
        return ""
    return f"{x:.{dec}f}".replace(".", ",")


def ecrire_classeur(chemin: Path, resultat: Resultat, analyse=None, variantes=None,
                    comparaisons=None, echeancier=None) -> None:
    """Classeur de travail : Notice / DPGF / Synthese / Analyse / Variantes / Metre /
    Ressources / Controles / Hypotheses / Offres / Echeancier, reliees par formules."""
    workbook.ecrire_classeur(chemin, resultat, formules=True, analyse=analyse,
                             variantes=variantes, comparaisons=comparaisons,
                             echeancier=echeancier)


def ecrire_classeur_valeurs(chemin: Path, resultat: Resultat, analyse=None,
                            variantes=None, comparaisons=None, echeancier=None) -> None:
    """Meme classeur, valeurs figees : lecture, archivage, apercu sans recalcul."""
    workbook.ecrire_classeur(chemin, resultat, formules=False, analyse=analyse,
                             variantes=variantes, comparaisons=comparaisons,
                             echeancier=echeancier)


def ecrire_note_decision(chemin: Path, resultat: Resultat) -> None:
    """Note de decision : ce qui est decide par l'agent, ce qui ne l'est pas."""
    p, t = resultat.projet, resultat.totaux
    ventil = sorted(resultat.ventilation.values(), key=lambda v: v["lot"])
    chiffrees = [o for o in resultat.ouvrages if o.montant]
    non_chiffrees = [o for o in resultat.ouvrages if not o.montant]
    bloquants = resultat.alertes_par_gravite("bloquant")
    majeurs = resultat.alertes_par_gravite("majeur")
    total = t["total_ht"] or 0.0
    incert = p.incertitude_pct / 100.0
    ds = sum((o.debourse_sec or 0) * (o.quantite or 0) for o in chiffrees)

    lignes = [
        f"# Note de decision - {p.nom}",
        "",
        f"Projet `{p.code}` | phase **{p.phase}** | prix au {p.date_reference} | "
        f"lecture du CCTP : {resultat.provider}",
        "",
        "## 1. Ce que l'agent a decide",
        "",
        f"- Decomposition du CCTP en **{len(resultat.ouvrages)} ouvrages elementaires**, "
        f"dont {len(chiffrees)} chiffres.",
        f"- Metre de **{sum(1 for o in resultat.ouvrages if o.quantite is not None)} quantites** "
        "a partir des releves de plans, avec regle et trace de calcul.",
        f"- Rapprochement de chaque ouvrage a une **ligne de prix sourcee** "
        f"({sum(1 for o in resultat.ouvrages if o.code_lib)} ouvrages rapproches).",
        "- Application des hypotheses d'entreprise : "
        f"FG {num(p.coefficients.get('frais_generaux_pct', 0), 1)} %, "
        f"marge {num(p.coefficients.get('marge_pct', 0), 1)} %, "
        f"TVA {num(p.coefficients.get('tva_pct', 0), 1)} %.",
        f"- Execution des controles de coherence et recensement de "
        f"**{len(resultat.alertes)} points** ({len(bloquants)} bloquants, {len(majeurs)} majeurs).",
        "",
        "## 2. Ce que l'agent n'a pas decide",
        "",
        "| Sujet | Qui decide | Pourquoi |",
        "| :-- | :-- | :-- |",
        "| Prix de vente final | **entreprise / economiste** | FG et marge sont des hypotheses, "
        "pas une politique commerciale |",
        "| Choix des entreprises | maitre d'ouvrage | hors perimetre de l'agent |",
        "| Prix unitaires non sources | entreprise (devis, bordereau) | aucun prix n'est invente |",
        "| Quantites non metreables | economiste | signalees, non comblees |",
        "| Conformite reglementaire | maitre d'oeuvre | RE2020, accessibilite, incendie non verifies |",
        "",
        "## 3. Chiffre a retenir",
        "",
        "| Element | Valeur |",
        "| :-- | --: |",
        f"| Deboursé sec cumule des lignes chiffrees | {num(ds)} EUR |",
        f"| Total HT (FG et marge compris) | **{num(total)} EUR** |",
        f"| Fourchette de phase ({num(p.incertitude_pct, 1)} %) | "
        f"{num(total * (1 - incert))} a {num(total * (1 + incert))} EUR |",
    ]
    if p.surface_plancher_totale:
        lignes.append(f"| Ratio | {num(total / p.surface_plancher_totale, 0)} EUR/m2 de plancher |")
    lignes.append(f"| Lignes non chiffrees (exclues) | {len(non_chiffrees)} |")

    lignes += ["", "## 4. Ventilation par lot", "",
               "| Lot | Libelle | Montant HT | Part | Lignes | dont a valider |",
               "| :-- | :-- | --: | --: | --: | --: |"]
    for v in ventil:
        lignes.append(f"| {v['lot']} | {v['libelle']} | {num(v['montant'])} | "
                      f"{num(v['part_pct'], 1)} % | {v['nb_lignes']} | {v['nb_non_chiffrees']} |")
    lignes.append(f"| | **Total** | **{num(total)}** | 100,0 % | "
                  f"{sum(v['nb_lignes'] for v in ventil)} | "
                  f"{sum(v['nb_non_chiffrees'] for v in ventil)} |")

    lignes += ["", "## 5. Conditions de validation", ""]
    if bloquants or non_chiffrees:
        lignes.append("Le chiffrage **ne peut pas etre valide en l'etat** :")
        for a in bloquants:
            lignes.append(f"- bloquant **{a.code}** : {a.message}")
        for o in non_chiffrees:
            lignes.append(f"- non chiffre : `{o.ref_cctp}` {o.designation} "
                          f"({o.origine_quantite})")
    else:
        lignes.append("Aucun point bloquant : le chiffrage peut etre soumis a validation "
                      "humaine du prix de vente.")
    lignes += [
        "",
        "## 6. Comment relire le classeur",
        "",
        "1. Feuille **DPGF** : chaque quantite est un `SUMIFS` vers la feuille Metre ; chaque "
        "prix unitaire un `INDEX/MATCH` vers la feuille Ressources.",
        "2. Feuille **Metre** : une ligne par element, avec descriptif, dimensions, deduction, "
        "coefficient de perte, formule de calcul et commentaire sur les cas particuliers.",
        "3. Feuille **Ressources** : saisir un prix unitaire en colonne H pour le substituer ; "
        "la DPGF se recalcule.",
        "4. Feuille **Notice** : FG, marge, TVA, surface, incertitude et seuil de confiance.",
    ]
    chemin.write_text("\n".join(lignes) + "\n", encoding="utf-8")


def ecrire_points_a_valider(chemin: Path, resultat: Resultat) -> None:
    with chemin.open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.writer(fh, delimiter=";")
        writer.writerow(["n", "gravite", "code", "cible", "point a valider",
                         "detail", "decision attendue", "statut"])
        for i, a in enumerate(resultat.alertes, start=1):
            decision = "humain" if a.gravite in {"bloquant", "majeur"} else "pour information"
            writer.writerow([i, a.gravite, a.code, a.cible, a.message, a.detail, decision, "ouvert"])


# --------------------------------------------------------------------------- #
# Tracabilite inverse
# --------------------------------------------------------------------------- #
def ecrire_tracabilite(chemin: Path, resultat: Resultat) -> None:
    with chemin.open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.writer(fh, delimiter=";")
        writer.writerow(["ouvrage_id", "batiment", "lot", "ref_cctp", "designation",
                         "unite", "quantite", "origine_quantite", "elements_source",
                         "regle_de_metre", "code_bibliotheque", "source_prix", "statut"])
        for o in resultat.ouvrages:
            elements = [t for t in o.trace_metre if t.startswith(("A-", "B-"))]
            writer.writerow([
                o.id, o.batiment, o.lot, o.ref_cctp, o.designation, o.unite,
                _fr(o.quantite), o.origine_quantite, " | ".join(elements),
                " | ".join(o.trace_metre), o.code_lib or "", o.source_prix or "", o.statut,
            ])


# --------------------------------------------------------------------------- #
# Journal d'execution
# --------------------------------------------------------------------------- #
def ecrire_journal(chemin: Path, resultat: Resultat) -> None:
    par_gravite: dict[str, int] = {}
    for a in resultat.alertes:
        par_gravite[a.gravite] = par_gravite.get(a.gravite, 0) + 1
    charge = {
        "genere_le": datetime.now().isoformat(timespec="seconds"),
        "projet": {
            "code": resultat.projet.code, "nom": resultat.projet.nom,
            "phase": resultat.projet.phase,
            "surface_plancher_m2": resultat.projet.surface_plancher_totale,
            "nb_logements": resultat.projet.nb_logements_total,
        },
        "lecture_cctp": resultat.provider,
        "duree_s": resultat.duree_s,
        "etapes": resultat.journal_execution,
        "resultats": {
            "ouvrages": len(resultat.ouvrages),
            "quantites_metrees": sum(1 for o in resultat.ouvrages if o.quantite is not None),
            "lignes_chiffrees": resultat.totaux["nb_lignes_chiffrees"],
            "lignes_non_chiffrees": resultat.totaux["nb_lignes_non_chiffrees"],
            "total_ht": resultat.totaux["total_ht"],
            "prix_m2_plancher": round(resultat.prix_m2, 2) if resultat.prix_m2 else None,
            "alertes_par_gravite": par_gravite,
        },
        "rapprochements": resultat.journal_decomposition,
        "alertes": [
            {"code": a.code, "gravite": a.gravite, "cible": a.cible,
             "message": a.message, "detail": a.detail}
            for a in resultat.alertes
        ],
        "garde_fous": [
            "aucun prix sans source : chaque P.U. renvoie a une ligne de bibliotheque ou a un devis",
            "aucune quantite inventee : une quantite non metreable sort en 'a valider'",
            "le prix de vente final n'est jamais fixe par l'agent (FG et marge = hypothese d'entreprise)",
            "tracabilite inverse : chaque quantite se rejoue jusqu'a l'element de plan",
        ],
    }
    chemin.write_text(json.dumps(charge, ensure_ascii=False, indent=2), encoding="utf-8")


# --------------------------------------------------------------------------- #
# Note d'hypotheses
# --------------------------------------------------------------------------- #
def ecrire_note_hypotheses(chemin: Path, resultat: Resultat) -> None:
    p = resultat.projet
    t = resultat.totaux
    ventil = sorted(resultat.ventilation.values(), key=lambda v: v["lot"])
    part_tech = sum(v["part_pct"] for v in ventil if v["famille"] == "technique")
    bloquants = resultat.alertes_par_gravite("bloquant")
    majeurs = resultat.alertes_par_gravite("majeur")

    lignes = [
        f"# Note d'hypotheses - {p.nom}",
        "",
        f"**Code projet** : {p.code}  ",
        f"**Phase** : {p.phase}  ",
        f"**Date de reference des prix** : {p.date_reference}  ",
        f"**Mission** : produire une DPGF chiffree tous corps d'etat a partir du DCE, "
        f"signaler les hypotheses et les points a valider. Le prix de vente final n'est pas fixe par l'agent.",
        "",
        "## 1. Perimetre",
        "",
        "| Batiment | Libelle | Plancher (m2) | Habitable (m2) | Logements |",
        "| :-- | :-- | --: | --: | --: |",
    ]
    for b in p.batiments:
        lignes.append(f"| {b.code} | {b.libelle} | {num(b.surface_plancher_m2, 0)} | "
                      f"{num(b.surface_habitable_m2, 0)} | {b.nb_logements} |")
    lignes += [
        f"| **Total** | | **{num(p.surface_plancher_totale, 0)}** | "
        f"**{num(sum(b.surface_habitable_m2 for b in p.batiments), 0)}** | "
        f"**{p.nb_logements_total}** |",
        "",
        "## 2. Resultat du chiffrage",
        "",
        f"- Total HT des lignes chiffrees : **{num(t['total_ht'], 0)} EUR**",
        f"- Ratio : **{num(resultat.prix_m2, 0) if resultat.prix_m2 else '-'} EUR/m2 de plancher** "
        f"(fourchette de reference : {num(resultat.references.get('prix_m2_plancher_ht', {}).get('min', 0), 0)} "
        f"a {num(resultat.references.get('prix_m2_plancher_ht', {}).get('max', 0), 0)} EUR/m2)",
        f"- Incertitude de phase {p.phase} : **+/- {num(p.incertitude_pct, 1)} %** "
        f"(soit {num(t['total_ht'] * (1 - p.incertitude_pct / 100), 0)} a "
        f"{num(t['total_ht'] * (1 + p.incertitude_pct / 100), 0)} EUR)",
        f"- Lignes non chiffrees : **{t['nb_lignes_non_chiffrees']}** sur {t['nb_lignes']} "
        f"(le total ci-dessus ne les couvre pas)",
        f"- Part des lots techniques : **{pct(part_tech)}** "
        f"(plage attendue {num(p.hypotheses.get('part_lots_techniques_min_pct', 25), 0)}-"
        f"{num(p.hypotheses.get('part_lots_techniques_max_pct', 40), 0)} %)",
        "",
        "| Lot | Libelle | Montant HT | Part | Famille |",
        "| :-- | :-- | --: | --: | :-- |",
    ]
    for v in ventil:
        lignes.append(f"| {v['lot']} | {v['libelle']} | {num(v['montant'], 0)} | "
                      f"{pct(v['part_pct'])} | {v['famille']} |")
    lignes.append(f"| | **Total** | **{num(t['total_ht'], 0)}** | **100,0 %** | |")

    lignes += [
        "",
        "## 3. Base de prix",
        "",
        f"- Prix unitaires issus de la bibliotheque d'entreprise (debourse sec = fournitures + "
        f"main d'oeuvre + materiel), chaque ligne portant sa source et sa date de mise a jour.",
        f"- Passage au prix de vente propose : debourse sec x (1 + "
        f"{num(p.coefficients.get('frais_generaux_pct', 0), 1)} % de frais generaux) x (1 + "
        f"{num(p.coefficients.get('marge_pct', 0), 1)} % de marge). "
        f"Ces deux coefficients sont une **hypothese d'entreprise**, pas une donnee du projet.",
        "- Les prix des lots 13.1 et 13.2 ne sont pas documentes : le chiffrage reports la "
        "fourchette connue et sort la ligne en 'a valider'.",
        "",
        "## 4. Hypotheses de metre",
        "",
        f"- Deduction des ouvertures : {'active' if p.hypotheses.get('deduire_ouvertures', True) else 'desactivee'}, "
        "selon la regle de mesurage propre a chaque article du CCTP (seuil 0,5 m2 pour l'ITE, 1 m2 "
        "pour les cloisons et peintures, 2 m2 pour les voiles).",
        f"- Taux de perte et chutes : appliques par famille d'ouvrage, "
        f"{num(p.hypotheses.get('taux_perte_par_defaut_pct', 10), 0)} % par defaut "
        "(5 % platerie et materiaux secs, 10 % ITE, carrelage et sols souples).",
        f"- Stockage ECS : le CCTP du batiment B ne prescrit pas de volume. Hypothese appliquee : "
        f"{num(p.hypotheses.get('stockage_ecs_litres_par_logement', 50), 0)} litres par logement, "
        "soit 1 500 litres pour 30 logements. **A valider par le bureau d'etudes.**",
        "- Forfaits (ens) : quantites non mesurables verifiees sur plan par l'economiste.",
        "- Les quantites marquees 'origine projet' sont deduites du programme (nombre de logements) "
        "et non des plans.",
        "",
        "## 5. Ce que l'agent n'a pas fait",
        "",
        "- Il n'a pas fixe le prix de vente : les frais generaux et la marge restent une decision d'entreprise.",
        "- Il n'a pas invente de prix manquant ni de quantite absente : ces lignes sont listees ci-dessous.",
        "- Il n'a pas analyse les offres des entreprises, ni juge de la recevabilite technique.",
        "- Il n'a pas verifie la conformite reglementaire (RE2020, accessibilite, incendie) : "
        "hors perimetre de la mission.",
        "",
        "## 6. Points a valider avant remise",
        "",
    ]
    if bloquants or majeurs:
        lignes += ["| Gravite | Code | Cible | Point |", "| :-- | :-- | :-- | :-- |"]
        for a in bloquants + majeurs:
            lignes.append(f"| {a.gravite} | {a.code} | {a.cible} | {a.message} |")
    else:
        lignes.append("Aucun point bloquant ou majeur remonte.")
    lignes += [
        "",
        "## 7. Conditions de validite",
        "",
        "- Chiffrage etabli sur les pieces du DCE listees en annexe du journal d'execution, "
        "a la date de reference indiquee.",
        "- Toute modification du CCTP ou des plans remet le chiffrage en cause sur les lignes concernees.",
        "- Les lignes 'a valider' doivent etre traitees avant toute utilisation du total.",
        "",
        f"*Document genere automatiquement par l'agent economiste TCE le "
        f"{datetime.now().strftime('%d/%m/%Y a %H:%M')} - lecture {resultat.provider}.*",
    ]
    chemin.write_text("\n".join(lignes) + "\n", encoding="utf-8")


# --------------------------------------------------------------------------- #
# Rapport de controles
# --------------------------------------------------------------------------- #
def ecrire_rapport_controles(chemin: Path, resultat: Resultat) -> None:
    lignes = [
        f"# Rapport de controles - {resultat.projet.nom}",
        "",
        f"Controles executes par l'agent sur {len(resultat.ouvrages)} ouvrages, "
        f"en {resultat.duree_s} s.",
        "",
        "| Gravite | Nombre |", "| :-- | --: |",
    ]
    for gravite in ("bloquant", "majeur", "mineur", "information"):
        lignes.append(f"| {gravite} | {len(resultat.alertes_par_gravite(gravite))} |")
    lignes += ["", "## Points remontes", ""]
    gravite_courante = None
    for a in resultat.alertes:
        if a.gravite != gravite_courante:
            gravite_courante = a.gravite
            lignes += [f"### {gravite_courante.capitalize()}", ""]
        lignes.append(f"- **{a.code}** ({a.cible}) - {a.message}")
        if a.detail:
            lignes.append(f"  - {a.detail}")
    if not resultat.alertes:
        lignes.append("Aucun point remonte.")
    lignes += [
        "",
        "## Controles appliques",
        "",
        "| Code | Objet |", "| :-- | :-- |",
        "| C01 | article du CCTP absent de la DPGF |",
        "| C02 | ligne de DPGF sans article de CCTP |",
        "| C03 | part d'un lot hors bande de reference |",
        "| C04 | part des lots techniques hors plage 25-40 % |",
        "| C06 | ECS prescrit sans volume de stockage |",
        "| C07 | interface inter-lots a verifier |",
        "| C08 | aucun prix source pour un ouvrage |",
        "| C09 | prix non fige (fourchette seule) |",
        "| C10 | quantite non metreable |",
        "| C11 | unite de mesurage non explicite |",
        "| C12 | clause d'exclusion reperee au CCTP |",
        "| C13 | element de plan non repris par le CCTP (trou de chiffrage) |",
        "| C14 | rapprochement bibliotheque incertain |",
        "| C15 | meme ouvrage dans deux lots (risque de double compte) |",
        "| C16 | ratio global EUR/m2 hors fourchette |",
        "| C17 | ecart d'epaisseur d'isolation entre pieces du DCE |",
    ]
    chemin.write_text("\n".join(lignes) + "\n", encoding="utf-8")


def tout_ecrire(dossier: Path, resultat: Resultat, analyse=None,
                variantes=None, comparaisons=None,
                echeancier=None) -> list[Path]:
    """Ecrit l'ensemble des livrables et renvoie leurs chemins.

    `analyse` (analyse documentaire) et `variantes` (resultats de variantes) sont
    optionnels : le pipeline en ligne de commande peut tourner sans eux.
    """
    dossier.mkdir(parents=True, exist_ok=True)
    chemins = [
        dossier / "DPGF_chiffree.xlsx",
        dossier / "DPGF_chiffree_valeurs.xlsx",
        dossier / "DPGF_chiffree.csv",
        dossier / "note_hypotheses.md",
        dossier / "note_decision.md",
        dossier / "points_a_valider.csv",
        dossier / "rapport_controles.md",
        dossier / "tracabilite_metre.csv",
        dossier / "journal_execution.json",
        dossier / "verification_classeur.md",
    ]
    ecrire_classeur(chemins[0], resultat, analyse=analyse, variantes=variantes,
                    comparaisons=comparaisons, echeancier=echeancier)
    ecrire_classeur_valeurs(chemins[1], resultat, analyse=analyse, variantes=variantes,
                            comparaisons=comparaisons, echeancier=echeancier)
    ecrire_dpgf_csv(chemins[2], resultat)
    ecrire_note_hypotheses(chemins[3], resultat)
    ecrire_note_decision(chemins[4], resultat)
    ecrire_points_a_valider(chemins[5], resultat)
    ecrire_rapport_controles(chemins[6], resultat)
    ecrire_tracabilite(chemins[7], resultat)
    ecrire_journal(chemins[8], resultat)
    verdict = verify.verifier_classeur(chemins[0], resultat)
    verify.ecrire_rapport_verification(chemins[9], verdict, resultat)
    return chemins
