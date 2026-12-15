"""Etape 4 - controles de coherence.

C'est ici que l'agent apporte le plus : il ne recalcule pas seulement, il cherche
les trous. Chaque controle est identifie par un code stable, repris dans le
journal d'execution et dans la liste des points a valider.
"""
from __future__ import annotations

import re
from collections import defaultdict

from .core import Alerte, Ouvrage, Projet, normaliser, num, pct
from .decompose import controler_couverture
from .metre import METREUR_CATEGORIES

# Interfaces inter-lots a verifier systematiquement (trous classiques), exprimees dans le
# decoupage en 14 lots des dossiers qui apportent leur propre cadre.
INTERFACES = [
    ("04", "05", "ITE / menuiseries exterieures : appuis de baie, calfeutrement, tableaux"),
    ("06", "07", "cloisons / menuiseries interieures : huisseries, renforts, chassis"),
    ("02", "09", "gros oeuvre / plomberie : reservations, fourreaux, trémies"),
    ("02", "11", "gros oeuvre / electricite : fourreaux, gaines, attentes"),
    ("10", "11", "CVC / electricite : alimentation et commande des equipements"),
    ("02", "12", "gros oeuvre / ascenseurs : gaine, cuvette, charges en fond de fosse"),
    ("10", "13", "CVC batiment A / process batiment B : reseaux inter-batiments, bouclage ECS"),
    ("03", "14", "couverture / bardage : raccords d'etancheite et rives"),
]


# Memes interfaces, exprimes dans la nomenclature par defaut 0 a 17 : sans cette table, les
# alertes C07 designeraient des lots qui ne sont pas les bons corps d'etat.
INTERFACES_NOMENCLATURE = [
    ("06", "08", "façades / menuiseries extérieures : appuis de baie, calfeutrement, tableaux"),
    ("09", "10", "plâtrerie / menuiseries intérieures : huisseries, renforts, châssis"),
    ("01", "13", "gros œuvre / plomberie : réservations, fourreaux, trémies"),
    ("01", "15", "gros œuvre / électricité : fourreaux, gaines, attentes"),
    ("13", "15", "CVC / électricité : alimentation et commande des équipements"),
    ("01", "14", "gros œuvre / ascenseurs : gaine, cuvette, charges en fond de fosse"),
    ("05", "06", "couverture / façades : raccords d'étanchéité et rives"),
    ("07", "08", "serrurerie / menuiseries extérieures : garde-corps, grilles, fixations"),
]


def _alerte(code, gravite, message, cible="", detail=""):
    return Alerte(code=code, gravite=gravite, message=message, cible=cible, detail=detail)


def controle_couverture_cctp_dpgf(ouvrages, dpgf) -> list[Alerte]:
    sortie = []
    for code, message, cible in controler_couverture(ouvrages, dpgf):
        sortie.append(_alerte(code, "majeur", message, cible,
                              "vérifier si l'ouvrage est volontairement exclu du marché"))
    return sortie


def controle_rapprochement_prix(ouvrages, seuil_confiance: float) -> list[Alerte]:
    sortie = []
    for o in ouvrages:
        if o.code_lib is None:
            sortie.append(_alerte(
                "C08", "bloquant",
                f"aucun prix source pour le lot {o.lot}, art. {o.ref_cctp} — « {o.designation} »",
                o.id, "ajouter une ligne de bibliothèque ou obtenir un devis fournisseur"))
        elif o.fourchette:
            sortie.append(_alerte(
                "C09", "majeur",
                f"prix non figé sur le lot {o.lot} art. {o.ref_cctp} : fourchette seule disponible",
                o.id, o.fourchette))
        elif o.score_rapprochement < 0.60:
            sortie.append(_alerte(
                "C14", "mineur",
                f"rapprochement incertain ({o.score_rapprochement:.2f}) sur le lot {o.lot} "
                f"art. {o.ref_cctp} — « {o.designation} »",
                o.id, "vérifier manuellement l'ouvrage de référence retenu"))
    return sortie


def controle_metre(ouvrages) -> list[Alerte]:
    sortie = []
    for o in ouvrages:
        if o.quantite is None and o.code_lib:
            sortie.append(_alerte(
                "C10", "bloquant",
                f"quantité non mesurable : lot {o.lot} art. {o.ref_cctp} - '{o.designation}'",
                o.id, " / ".join(o.trace_metre) or "aucune règle de mesurage applicable"))
        for a in o.alertes:
            if "volume de stockage ECS" in a:
                sortie.append(_alerte(
                    "C06", "majeur",
                    "dimensionnement ECS : le CCTP prescrit l'ECS sans volume de stockage",
                    o.id, a))
            elif "unite non explicite" in a:
                sortie.append(_alerte(
                    "C11", "mineur",
                    f"unité de mesurage non explicite : lot {o.lot} art. {o.ref_cctp}",
                    o.id, a))
    return sortie


def controle_releves_non_valorises(releves: list[dict], ouvrages: list[Ouvrage]) -> list[Alerte]:
    """Un element geometrique releve au plan sans article de CCTP = trou de chiffrage."""
    categories_utilisees = set()
    for o in ouvrages:
        if o.metreur:
            categories_utilisees |= set(METREUR_CATEGORIES.get(o.metreur, ()))
    par_categorie = defaultdict(list)
    for r in releves:
        if r["categorie"] not in categories_utilisees:
            par_categorie[r["categorie"]].append(r["element_id"])
    sortie = []
    for categorie, ids in sorted(par_categorie.items()):
        sortie.append(_alerte(
            "C13", "majeur",
            f"élément relevé au plan mais non repris par le CCTP : '{categorie}' "
            f"({len(ids)} élément(s))",
            ", ".join(ids[:4]),
            "soit l'ouvrage manque au CCTP, soit il est à la charge d'un autre lot : "
            "trou de chiffrage potentiel"))
    return sortie


def controle_ratios(ouvrages, projet: Projet, ratios: dict, references: dict,
                    cadre_lots: dict | None = None) -> list[Alerte]:
    sortie = []
    par_lot: dict[str, float] = defaultdict(float)
    for o in ouvrages:
        if o.montant:
            par_lot[o.lot] += o.montant
    total = sum(par_lot.values())
    # Dossier partiel (un seul lot fourni) : les contrats de bandes de parts et de
    # ratio global ne s'appliquent pas au perimetre - on informe, on n'alarme pas.
    partiel = bool(projet.hypotheses.get("perimetre_partiel"))
    gravite_part = "information" if partiel else "majeur"
    note_partiel = (" — sans objet sur un dossier partiel (périmètre : "
                    f"{projet.hypotheses.get('perimetre_chiffrage', 'lot unique')})")
    if total <= 0:
        return [_alerte("C05", "bloquant", "aucune ligne chiffrée : contrôle de ratio impossible")]

    # Les bandes de parts par lot sont etablies sur un decoupage 14 lots : appliquees a un
    # dossier ventile selon la nomenclature par defaut (0 a 17), elles comparent des codes
    # qui ne designent pas les memes corps d'etat. On le dit, on ne compare pas.
    nomenclature_imposee = bool((cadre_lots or {}).get("applique"))
    if nomenclature_imposee:
        sortie.append(_alerte(
            "C20", "information",
            "répartition par lot non comparée aux bandes de référence : le dossier est "
            "ventilé selon la nomenclature par défaut 0 à 17, les bandes de parts sont "
            "établies sur un découpage en 14 lots qui ne désigne pas les mêmes corps d'état",
            "projet",
            "relire la répartition lot par lot ; les ratios de référence ne sont pas transposables"))

    for lot, montant in sorted(par_lot.items()):
        if nomenclature_imposee:
            break
        ref = ratios.get(lot)
        if not ref:
            continue
        part = 100.0 * montant / total
        if part < ref["part_min_pct"] or part > ref["part_max_pct"]:
            sortie.append(_alerte(
                "C03", gravite_part,
                f"lot {lot} ({ref['libelle']}) à {pct(part)} du chiffrage, hors bande "
                f"{num(ref['part_min_pct'],1)}-{num(ref['part_max_pct'],1)} %",
                f"lot {lot}",
                f"montant lot {num(montant / 1000, 1)} k€ — vérifier quantités, prix ou oublis"
                + (note_partiel if partiel else "")))

    part_technique = sum(v for k, v in par_lot.items()
                         if ratios.get(k, {}).get("famille") == "technique" and not nomenclature_imposee)
    part_technique_pct = 100.0 * part_technique / total
    h = projet.hypotheses
    mini = float(h.get("part_lots_techniques_min_pct", 25.0))
    maxi = float(h.get("part_lots_techniques_max_pct", 40.0))
    if ratios.get("10", {}).get("famille") == "technique" and not nomenclature_imposee:
        if not (mini <= part_technique_pct <= maxi):
            sortie.append(_alerte(
                "C04", gravite_part,
                f"lots techniques à {pct(part_technique_pct)} du chiffrage, hors plage "
                f"{num(mini,0)}-{num(maxi,0)} % attendue en logement collectif",
                "lots 09/10/11/13",
                "un écart de cette ampleur vient presque toujours d'un lot technique sous-métré"
                + (note_partiel if partiel else "")))

    reference = references.get("prix_m2_plancher_ht", {})
    if reference and projet.surface_plancher_totale:
        prix_m2 = total / projet.surface_plancher_totale
        if prix_m2 < reference.get("min", 0) or prix_m2 > reference.get("max", 10 ** 9):
            sortie.append(_alerte(
                "C16", gravite_part,
                f"ratio global à {num(prix_m2, 0)} €/m² de plancher, hors fourchette "
                f"{num(reference.get('min', 0), 0)}-{num(reference.get('max', 0), 0)} €/m²",
                "projet",
                "fourchette de référence pour du logement collectif IDF, travaux TCE HT"
                + (note_partiel if partiel else "")))
    return sortie


def controle_interfaces(ouvrages, cadre_lots: dict | None = None) -> list[Alerte]:
    lots_valorises = {o.lot for o in ouvrages if o.montant}
    sortie = []
    paires = INTERFACES_NOMENCLATURE if (cadre_lots or {}).get("applique") else INTERFACES
    for lot_a, lot_b, libelle in paires:
        if lot_a in lots_valorises and lot_b in lots_valorises:
            sortie.append(_alerte(
                "C07", "information",
                f"interface à vérifier : {libelle}",
                f"lots {lot_a} / {lot_b}",
                "contrôle d'interface : l'agent signale, l'économiste tranche"))
    return sortie


def controle_doubles_comptes(ouvrages) -> list[Alerte]:
    par_famille = defaultdict(list)
    for o in ouvrages:
        if o.code_lib and o.montant:
            par_famille[(o.metreur, o.unite)].append(o)
    sortie = []
    for (metreur, unite), lignes in par_famille.items():
        lots = {o.lot for o in lignes}
        if len(lots) > 1:
            detail = " ; ".join(f"lot {o.lot} art. {o.ref_cctp} ({o.designation})" for o in lignes)
            sortie.append(_alerte(
                "C15", "mineur",
                f"ouvrage de même nature ({metreur}, {unite}) présent dans {len(lots)} lots : "
                f"risque de double compte",
                ", ".join(f"lot {l}" for l in sorted(lots)), detail))
    return sortie


# Un nombre en mm sur une ligne qui parle d'isolation par l'exterieur (ITE, ITE PSE...).
RE_LIGNE_ITE = re.compile(r"\bITE\b|isolation\s+par\s+l[' ]?exterieur", re.IGNORECASE)
RE_MILLIMETRES = re.compile(r"(\d{2,3})\s*mm")


def controle_coherence_epaisseurs(textes_cctp: dict[str, str]) -> list[Alerte]:
    """Detecte un ecart d'epaisseur d'isolation entre deux pieces du DCE."""
    valeurs: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for batiment, texte in textes_cctp.items():
        for ligne in texte.splitlines():
            if not RE_LIGNE_ITE.search(ligne):
                continue
            for m in RE_MILLIMETRES.finditer(ligne):
                valeurs[m.group(1)].append((batiment, ligne.strip()[:120]))
                break
    if len(valeurs) < 2:
        return []
    mesurees = sorted(int(v) for v in valeurs)
    ecart = mesurees[-1] - mesurees[0]
    if ecart < 20:
        return []
    detail = " | ".join(
        f"{ep} mm : {occurrences[0][1]}" for ep, occurrences in sorted(valeurs.items(), key=lambda kv: int(kv[0]))
    )
    return [_alerte(
        "C17", "majeur",
        f"ecart de {ecart} mm sur l'epaisseur d'isolation exterieure entre deux pieces du DCE "
        f"({mesurees[0]} mm et {mesurees[-1]} mm)",
        "lots 04 / 05",
        detail)]


RE_EXCLUSION = re.compile(
    r"(hors\s+marche|hors\s+perimetre|non\s+compris|a\s+la\s+charge\s+de|exclu)", re.IGNORECASE)


def controle_clauses_exclusion(textes_cctp: dict[str, str]) -> list[Alerte]:
    sortie = []
    for batiment, texte in textes_cctp.items():
        lot = ""
        for ligne in texte.splitlines():
            m = re.match(r"^#{1,3}\s*LOT\s*(\d{1,2})", ligne)
            if m:
                lot = f"{int(m.group(1)):02d}"
                continue
            if lot and RE_EXCLUSION.search(ligne) and len(ligne.strip()) > 15:
                sortie.append(_alerte(
                    "C12", "information",
                    f"clause d'exclusion ou de limites de prestation reperee au lot {lot} "
                    f"(batiment {batiment})",
                    f"lot {lot}", ligne.strip()[:160]))
    return sortie


def executer_controles(ouvrages, dpgf, releves, projet, ratios, references,
                       textes_cctp, seuil_confiance, cadre_lots: dict | None = None) -> list[Alerte]:
    alertes: list[Alerte] = []
    alertes += controle_couverture_cctp_dpgf(ouvrages, dpgf)
    alertes += controle_rapprochement_prix(ouvrages, seuil_confiance)
    alertes += controle_metre(ouvrages)
    alertes += controle_releves_non_valorises(releves, ouvrages)
    alertes += controle_ratios(ouvrages, projet, ratios, references, cadre_lots)
    alertes += controle_doubles_comptes(ouvrages)
    alertes += controle_coherence_epaisseurs(textes_cctp)
    alertes += controle_clauses_exclusion(textes_cctp)
    alertes += controle_interfaces(ouvrages, cadre_lots)
    ordre = {"bloquant": 0, "majeur": 1, "mineur": 2, "information": 3}
    return sorted(alertes, key=lambda a: (ordre.get(a.gravite, 9), a.code))
