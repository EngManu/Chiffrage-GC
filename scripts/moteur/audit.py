# -*- coding: utf-8 -*-
"""Audit d'un dossier BatiChif au format JSON (export de l'onglet Projet).

Reproduit les règles de `src/js/audit.js` côté ligne de commande : utile en CI,
dans un script de nuit, ou pour vérifier un dossier reçu d'un tiers.

    python3 scripts/batchif.py audit examples/projet-demo.json
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import prix

__all__ = ["auditer", "score", "mention", "POIDS", "competences", "points_competences"]

DATA = Path(__file__).resolve().parents[2] / "src" / "data" / "competences"

POIDS = {"bloquant": 12, "majeur": 4, "mineur": 1.5, "info": 0}

SIGNAUX_LOT = {
    "01": r"terrass|fouille|d[ée]blai",
    "02": r"fondation|semelle|radier|longrine",
    "03": r"ma[cç]onnerie|b[ée]ton|dalle|voile|plancher|bloc|brique",
    "04": r"toiture|couverture|charpente|tuile|[ée]tanch",
    "05": r"menuiserie|fen[êe]tre|porte|volet|baie",
    "06": r"plomberie|[ée]lectric|chauffage|vmc|ventilation|sanitaire|clim",
    "07": r"enduit|peinture|carrelage|isolant|isolation|rev[êe]tement",
    "08": r"vrd|r[ée]seau|assainissement|voirie",
}


def _constat(cid, gravite, categorie, titre, constat="", action="", ref="", lot=None):
    return {"id": cid, "gravite": gravite, "categorie": categorie, "titre": titre,
            "constat": constat, "action": action, "ref": ref, "lot": lot}


def _total_ligne(ligne: dict) -> float:
    return float(ligne.get("qte") or 0) * float(ligne.get("pu") or 0)


_CACHE_COMPETENCES = None


def competences() -> list:
    """Registre des compétences (même source que la plateforme)."""
    global _CACHE_COMPETENCES
    if _CACHE_COMPETENCES is None:
        fiches = []
        if DATA.exists():
            for f in sorted(DATA.glob("*.json")):
                fiches.extend(json.loads(f.read_text(encoding="utf-8")))
        _CACHE_COMPETENCES = fiches
    return _CACHE_COMPETENCES


def points_competences(projet: dict) -> dict:
    """Avancement des points de contrôle des compétences appliquées au projet."""
    etat = (projet.get("skills") or {})
    appliquees = etat.get("appliquees") or {}
    coches = etat.get("coches") or {}
    par_id = {c["id"]: c for c in competences()}
    total = faits = 0
    restants = []
    for cid in appliquees:
        c = par_id.get(cid)
        if not c:
            continue
        checks = coches.get(cid) or {}
        for i, ctrl in enumerate(c.get("controles") or []):
            total += 1
            if checks.get(str(i)) or checks.get(i):
                faits += 1
            else:
                restants.append({"competence": cid, "point": ctrl["point"],
                                 "gravite": ctrl["gravite"], "ref": ctrl.get("ref", "")})
    return {"appliquees": len(appliquees), "total": total, "faits": faits, "restants": restants}


def auditer(projet: dict) -> dict:
    """Retourne {"constats": [...], "score": int, "mention": {...}, "compte": {...}}."""
    R = []
    ouvrages = projet.get("ouvrages") or []
    lots = projet.get("lots") or []
    pieces = projet.get("pieces") or []
    reg = projet.get("reglages") or {}
    tva_taux = float(projet.get("tva") or 0)

    surface = sum(float(p.get("surface") or 0) for p in pieces)
    brut = sum(_total_ligne(l) for o in ouvrages for l in (o.get("lignes") or []))
    modulation = float(reg.get("modulation") or 1)
    deb = brut * modulation
    frais = deb * float(reg.get("fraisChantier") or 0) / 100
    benef = (deb + frais) * float(reg.get("benefice") or 0) / 100
    ht = deb + frais + benef

    # --- complétude
    if not ouvrages:
        R.append(_constat("vide", "bloquant", "Complétude", "Aucun ouvrage chiffré",
                          "Le dossier ne contient aucune ligne de chiffrage.",
                          "Lancer le chiffrage puis vérifier le métré.", "js/pipeline.js"))
    if surface <= 0:
        R.append(_constat("surface", "majeur", "Complétude", "Aucune surface de plancher renseignée",
                          "Sans surface, les ratios et les prix au m² ne peuvent pas être calculés.",
                          "Renseigner les pièces et leurs surfaces.", "js/plan.js"))

    for o in ouvrages:
        lignes = o.get("lignes") or []
        if not lignes:
            R.append(_constat(f"ouvrage-vide-{o.get('id')}", "majeur", "Complétude",
                              "Ouvrage sans ligne de prix : " + str(o.get("designation", "?")),
                              "Un ouvrage sans décomposition ne peut pas être contrôlé.",
                              "Décomposer l'ouvrage ou le supprimer.", "décomposition de prix"))
        for l in lignes:
            if float(l.get("pu") or 0) <= 0:
                R.append(_constat(f"pu0-{l.get('id')}", "bloquant", "Prix",
                                  "Prix unitaire à zéro : " + str(l.get("designation") or l.get("ref")),
                                  f"Quantité {l.get('qte')} {l.get('unite', '')} valorisée à 0.",
                                  "Renseigner un prix unitaire ou retirer la ligne.", "contrôle DQE"))
            if float(l.get("qte") or 0) <= 0:
                R.append(_constat(f"qte0-{l.get('id')}", "mineur", "Quantités",
                                  "Quantité nulle : " + str(l.get("designation") or l.get("ref")),
                                  "Une ligne à quantité nulle alourdit le devis sans le valoriser.",
                                  "Vérifier le métré ou supprimer la ligne.", "contrôle métré"))

    # --- arithmétique : total mémorisé de chaque ouvrage vs somme de ses lignes
    for o in ouvrages:
        stocke = o.get("total")
        if stocke is None:
            continue
        attendu = sum(_total_ligne(l) for l in (o.get("lignes") or []))
        if abs(attendu - float(stocke)) > 1:
            R.append(_constat("somme-" + str(o.get("id")), "bloquant", "Arithmétique",
                              "Total d'ouvrage incohérent : " + str(o.get("designation")),
                              f"Lignes {attendu:.2f} € contre total mémorisé {float(stocke):.2f} €.",
                              "Recalculer le chiffrage et vérifier les arrondis.",
                              "contrôle arithmétique"))
    if not prix.taux_tva_valide(tva_taux / 100):
        R.append(_constat("tva-taux", "majeur", "Fiscalité",
                          f"Taux de TVA inhabituel : {tva_taux} %",
                          "Les taux courants en travaux sont 20 %, 10 % et 5,5 %.",
                          "Vérifier la nature des travaux.", "CGI art. 278 à 279-0 bis"))

    # --- marge
    if float(reg.get("fraisChantier") or 0) < 3:
        R.append(_constat("frais", "majeur", "Marge",
                          f"Frais de chantier très faibles : {reg.get('fraisChantier')} %",
                          "Installation, conduite et protections sont rarement couverts sous 3 %.",
                          "Remonter les frais ou les intégrer aux prix.", "6 à 12 % du déboursé"))
    if float(reg.get("benefice") or 0) < 0:
        R.append(_constat("benefice-neg", "bloquant", "Marge", "Bénéfice négatif",
                          "Le dossier est vendu sous son coût de revient.",
                          "Corriger le coefficient.", "contrôle de gestion"))
    if ht > 0:
        marge = (ht - deb) / ht
        if marge < 0.08:
            R.append(_constat("marge-faible", "majeur", "Marge",
                              f"Marge sur prix de vente faible : {marge * 100:.1f} %",
                              "La marge ne couvre pas les aléas courants.",
                              "Réviser les prix unitaires ou les coefficients.", "contrôle de gestion"))

    # --- ratios
    if surface > 0 and ht > 0:
        par_m2 = ht / surface
        renove = bool(re.search(r"r[ée]nov|r[ée]habilit|extension",
                                (projet.get("descriptif") or ""), re.I))
        mini, maxi = (700, 3200) if renove else (1100, 3200)
        if not mini <= par_m2 <= maxi:
            R.append(_constat("ratio-m2", "majeur", "Cohérence",
                              f"Prix au m² hors plage : {par_m2:.0f} €/m²",
                              f"Plage de contrôle {mini} à {maxi} €/m² pour ce type de projet.",
                              "Vérifier métré, surfaces et prix unitaires.",
                              "ratios indicatifs — à remplacer par votre base"))

    # --- lots annoncés non chiffrés
    texte = ((projet.get("descriptif") or "") + " " + (projet.get("cctp") or "")).lower()
    par_id = {l.get("id"): l for l in lots}
    montant_lot = {}
    for o in ouvrages:
        lot = par_id.get(o.get("lotId"))
        if not lot:
            continue
        # un sous-lot (03.1) se rattache au lot racine (03)
        racine = par_id.get(lot.get("parent")) if lot.get("parent") else None
        code = (racine or lot).get("code")
        montant_lot[code] = montant_lot.get(code, 0) + sum(
            _total_ligne(l) for l in (o.get("lignes") or []))
    for code, motif in SIGNAUX_LOT.items():
        if re.search(motif, texte) and not montant_lot.get(code, 0) > 0:
            nom = next((l.get("nom") for l in lots if l.get("code") == code), code)
            R.append(_constat(f"lot-manquant-{code}", "majeur", "Complétude",
                              "Lot annoncé et non chiffré : " + str(nom),
                              "Le descriptif mentionne ce poste mais aucune ligne ne le couvre.",
                              "Chiffrer le lot ou l'exclure explicitement.", "contrôle de complétude",
                              lot=code))

    # --- doublons
    vus = set()
    for o in ouvrages:
        cle = re.sub(r"\s+", " ", str(o.get("designation") or "")).strip().lower()
        if not cle:
            continue
        if cle in vus:
            R.append(_constat("doublon-" + str(o.get("id")), "mineur", "Cohérence",
                              "Ouvrage en doublon : " + str(o.get("designation")),
                              "La même désignation apparaît plusieurs fois.",
                              "Fusionner ou différencier les ouvrages.", "contrôle DQE"))
        vus.add(cle)

    # --- compétences appliquées (mêmes règles que la plateforme)
    pc = points_competences(projet)
    if pc["appliquees"]:
        if pc["total"] and pc["faits"] * 2 < pc["total"]:
            R.append(_constat("skills-a-traiter", "majeur", "Compétence",
                              f"Points de contrôle métier non traités : {pc['total'] - pc['faits']} sur {pc['total']}",
                              f"{round(pc['faits'] * 100 / pc['total'])} % des vérifications des compétences "
                              f"appliquées sont faites ({pc['appliquees']} compétences mobilisées).",
                              "Cocher les points dans l'onglet Compétences.", "js/skills.js"))
        if pc["appliquees"] < 3:
            R.append(_constat("skills-peu", "mineur", "Compétence",
                              f"Peu de compétences mobilisées : {pc['appliquees']}",
                              "Un dossier complet mobilise le métré, le chiffrage et les lots techniques présents.",
                              "Vérifier les suggestions de l'onglet Compétences.", "js/skills.js"))

    org = {"bloquant": 0, "majeur": 1, "mineur": 2, "info": 3}
    R.sort(key=lambda x: (org.get(x["gravite"], 9), x["categorie"]))
    s = score(R)
    return {"constats": R, "score": s, "mention": mention(s, R), "compte": compte(R),
            "ht": round(ht, 2), "surface": round(surface, 2),
            "points_competences": {"total": pc["total"], "faits": pc["faits"],
                                   "appliquees": pc["appliquees"], "restants": pc["restants"]}}


def score(constats) -> int:
    return max(0, round(100 - sum(POIDS.get(c["gravite"], 0) for c in constats)))


def compte(constats) -> dict:
    c = {"bloquant": 0, "majeur": 0, "mineur": 0, "info": 0}
    for x in constats:
        c[x["gravite"]] = c.get(x["gravite"], 0) + 1
    return c


def mention(s: int, constats=None) -> dict:
    if constats is not None:
        c = compte(constats)
        if c["bloquant"]:
            return {"note": "D", "libelle": "Non diffusable en l'état"}
        if c["majeur"] >= 3:
            return {"note": "C", "libelle": "Trous à combler"}
        if c["majeur"]:
            return {"note": "B", "libelle": "À vérifier avant envoi"}
        if c["mineur"]:
            return {"note": "B", "libelle": "Bon état, points mineurs"}
        return {"note": "A", "libelle": "Prêt à diffuser"}
    seuils = ((90, "A", "Prêt à diffuser"), (75, "B", "À vérifier avant envoi"),
              (60, "C", "Trous à combler"))
    for seuil, note, lib in seuils:
        if s >= seuil:
            return {"note": note, "libelle": lib}
    return {"note": "D", "libelle": "Non diffusable en l'état"}
