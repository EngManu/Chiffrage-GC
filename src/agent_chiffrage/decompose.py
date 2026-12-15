"""Etapes 1 et rapprochement - decomposition du CCTP en ouvrages elementaires.

Deux modes :
  * LLM : lecture semantique du CCTP (si un provider est disponible) ;
  * heuristique : parseur deterministe du format de CCTP normalise.
Les deux produisent la meme structure : une liste d'Ouvrage non chiffres.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable

from .core import Ouvrage, cle_lot, jetons, normaliser, parse_nombre, parse_parametres

RE_LOT = re.compile(r"^#{1,3}\s*LOT\s*(\d{1,2})\s*[-–—:]?\s*(.*)$", re.IGNORECASE)
RE_ARTICLE = re.compile(r"^#{2,5}\s*Article\s*(\d{1,2}(?:\.\d{1,3})+)\s*[-–—:]?\s*(.*)$",
                        re.IGNORECASE)
RE_ART_SIMPLE = re.compile(r"^\s*(\d{1,2}(?:\.\d{1,3})+)\s+[-–—]?\s*([A-Za-zÀ-ÿ].{3,})$")
# Repli : titres d'article numerotes sans le mot « Article » (## 1.2 Descriptif ...),
# frequents dans les CCTP uniques livres sans decoupage en lots.
# Le numero doit etre pointe (1.2, 4.1.3) : un titre de chapitre (« ## 1. Terrassement »)
# n'est pas un article et ne doit pas produire d'ouvrage.
RE_ART_NUM = re.compile(r"^#{1,5}\s*(\d{1,2}(?:[.\-]\d{1,3}){1,2})\s*[-–—:.]?\s+(\S.{3,})$")
RE_UNITE = re.compile(r"^(?:unit[eé]|unite)\s*:\s*(.*)$", re.IGNORECASE)
RE_MESURAGE = re.compile(r"^mode\s+de\s+mesurage\s*:\s*(.*)$", re.IGNORECASE)

UNITES_CONNUES = {"m2", "m²", "m3", "m³", "ml", "u", "ens", "lgt", "forfait", "t", "kg",
                  "h", "j", "mois", "ff"}


def _unite_canonique(u: str) -> str:
    u = normaliser(u).replace("²", "2").replace("³", "3")
    u = u.strip()
    correspondances = {
        "m2": "m2", "metre carre": "m2", "metres carres": "m2",
        "m3": "m3", "metre cube": "m3", "ml": "ml", "metre lineaire": "ml",
        "metres lineaires": "ml", "u": "u", "unite": "u", "unites": "u",
        "ens": "ens", "ensemble": "ens", "forfait": "ens", "ff": "ens",
        "lgt": "lgt", "logement": "lgt", "t": "t", "tonne": "t", "kg": "kg",
    }
    return correspondances.get(u, u)


def parser_cctp(texte: str, batiment: str, source: str = "") -> list[Ouvrage]:
    """Parseur deterministe : lit les titres de lot et d'article du CCTP."""
    ouvrages: list[Ouvrage] = []
    lot, lot_libelle = "", ""
    courant: Ouvrage | None = None
    mesurage: list[str] = []
    description: list[str] = []
    collecte = False

    def clore() -> None:
        nonlocal courant, mesurage, description, collecte
        if courant is not None:
            courant.mode_mesurage = re.sub(r"\s+", " ", " ".join(mesurage)).strip()
            courant.description = re.sub(r"\s+", " ", " ".join(description)).strip()
            ouvrages.append(courant)
        courant, mesurage, description, collecte = None, [], [], False

    for brute in texte.splitlines():
        ligne = brute.rstrip()
        m_lot = RE_LOT.match(ligne)
        if m_lot:
            clore()
            lot = f"{int(m_lot.group(1)):02d}"
            lot_libelle = m_lot.group(2).strip(" -\u2013\u2014:") or lot
            continue

        m_art = RE_ARTICLE.match(ligne) or RE_ART_NUM.match(ligne)
        if m_art:
            clore()
            ref = m_art.group(1)
            courant = Ouvrage(
                id=f"{batiment}-{lot}-{ref}",
                batiment=batiment,
                lot=lot,
                lot_libelle=lot_libelle,
                ref_cctp=ref,
                designation=m_art.group(2).strip(" -\u2013\u2014:"),
                unite="",
                source_cctp=source,
            )
            continue

        if courant is None:
            continue

        m_unite = RE_UNITE.match(ligne.strip())
        if m_unite:
            courant.unite = _unite_canonique(m_unite.group(1))
            collecte = False
            continue

        m_mes = RE_MESURAGE.match(ligne.strip())
        if m_mes:
            mesurage = [m_mes.group(1)]
            collecte = True
            continue

        if not ligne.strip():
            collecte = False
            continue

        if collecte:
            mesurage.append(ligne.strip())
        else:
            description.append(ligne.strip())

    clore()

    # Unite deduite si absente (marque l'ouvrage comme a confirmer)
    for o in ouvrages:
        if not o.unite:
            o.unite = "ens"
            o.alertes.append("unite non explicite dans le CCTP : 'ens' par defaut, a confirmer")
    return ouvrages


def parser_via_llm(provider, textes: dict[str, str], batiment: str,
                   source: str) -> list[Ouvrage] | None:
    """Lecture LLM lot par lot ; renvoie None si le provider n'intervient pas."""
    lots = re.split(r"(?im)^#{1,3}\s*LOT\s*\d{1,2}.*$", textes)
    entetes = re.findall(r"(?im)^#{1,3}\s*(LOT\s*\d{1,2}\s*[-–—:]?\s*.*)$", textes)
    if not entetes:
        return None
    ouvrages: list[Ouvrage] = []
    for entete, corps in zip(entetes, lots[1:]):
        m = re.search(r"(\d{1,2})", entete)
        lot = f"{int(m.group(1)):02d}" if m else ""
        libelle = re.sub(r"^LOT\s*\d{1,2}\s*[-–—:]?\s*", "", entete).strip()
        bruts = provider.lire_cctp(f"# {entete}\n{corps}", lot)
        if not bruts:
            return None
        for b in bruts:
            ref = str(b.get("ref_cctp", "")).strip()
            ouvrages.append(
                Ouvrage(
                    id=f"{batiment}-{lot}-{ref}",
                    batiment=batiment,
                    lot=lot,
                    lot_libelle=libelle,
                    ref_cctp=ref,
                    designation=str(b.get("designation", "")).strip(),
                    unite=_unite_canonique(str(b.get("unite", "ens"))),
                    mode_mesurage=str(b.get("mode_mesurage", "")).strip(),
                    score_rapprochement=float(b.get("confiance", 0.0) or 0.0),
                    source_cctp=source,
                )
            )
    return ouvrages or None


# --------------------------------------------------------------------------- #
# Rapprochement CCTP <-> bibliotheque de prix
# --------------------------------------------------------------------------- #
def score_rapprochement(ouvrage: Ouvrage, ligne_biblio: dict) -> float:
    a = jetons(ouvrage.designation)
    b = jetons(f"{ligne_biblio['designation']} {ligne_biblio.get('aliases') or ''}")
    if not a or not b:
        return 0.0
    inter = a & b
    couverture_biblio = len(inter) / len(b)
    couverture_ouvrage = len(inter) / len(a)
    score = 0.55 * couverture_biblio + 0.45 * couverture_ouvrage
    if ouvrage.unite and ouvrage.unite == ligne_biblio.get("unite"):
        score += 0.05
    elif ouvrage.unite and ligne_biblio.get("unite"):
        # une unite de mesurage differente interdit de fait l'equivalence :
        # un enduit en m2 n'est pas un enduit de soubassement en ml
        score -= 0.15
    if ouvrage.lot and ouvrage.lot == ligne_biblio.get("lot"):
        score += 0.10
    return max(0.0, min(score, 1.0))


def rapprocher(ouvrages: list[Ouvrage], bibliotheque: list[dict],
               seuil: float = 0.45) -> list[dict]:
    """Affecte a chaque ouvrage la meilleure ligne de bibliotheque + son metreur."""
    journal: list[dict] = []
    for o in ouvrages:
        candidats = sorted(
            ((score_rapprochement(o, l), l) for l in bibliotheque),
            key=lambda t: t[0], reverse=True,
        )
        score, ligne = candidats[0] if candidats else (0.0, None)
        second = candidats[1][0] if len(candidats) > 1 else 0.0
        if ligne is not None and score >= seuil:
            o.code_lib = ligne["code_ouvrage"]
            o.libelle_lib = ligne["designation"]
            o.score_rapprochement = round(score, 3)
            o.metreur = ligne.get("code_metreur") or None
            o.parametres = parse_parametres(ligne.get("parametres"))
            o.taux_perte_pct = float(ligne.get("taux_perte_pct") or 0.0)
            o.source_prix = ligne.get("source") or None
            if ligne.get("unite") and ligne["unite"] != o.unite:
                o.alertes.append(
                    f"unite du CCTP ({o.unite}) differente de la bibliotheque ({ligne['unite']})"
                )
            if second and score - second < 0.05:
                o.alertes.append(
                    f"rapprochement ambigu (ecart {score - second:.2f} avec '{candidats[1][1]['designation']}')"
                )
        else:
            o.code_lib = None
            o.score_rapprochement = round(score, 3)
            o.alertes.append("aucun ouvrage equivalent dans la bibliotheque de prix")
        journal.append({
            "ouvrage": o.id,
            "designation": o.designation,
            "code_lib": o.code_lib,
            "score": o.score_rapprochement,
            "second_score": round(second, 3),
            "metreur": o.metreur,
        })
    return journal


def controler_couverture(ouvrages: list[Ouvrage], dpgf: list) -> list[tuple[str, str, str]]:
    """Compare la liste des articles du CCTP et celle de la DPGF vierge.

    Retourne [(code, message, cible)].
    """
    ecarts: list[tuple[str, str, str]] = []
    # Une DPGF livree sans colonne « lot » renseignee ne permet de rapprocher que par
    # reference d'article : c'est le cas des dossiers non decoupes, ou les lots sont
    # attribues par la nomenclature par defaut.
    if dpgf and all(not (getattr(d, "lot", "") or "").strip() for d in dpgf):
        refs_cctp = {o.ref_cctp for o in ouvrages}
        refs_dpgf = {d.ref_cctp for d in dpgf}
        for o in ouvrages:
            if o.ref_cctp not in refs_dpgf:
                ecarts.append((
                    "C01",
                    f"article {o.ref_cctp} présent au CCTP mais absent de la DPGF "
                    f"— « {o.designation} »",
                    o.id,
                ))
        for d in dpgf:
            if d.ref_cctp not in refs_cctp:
                ecarts.append((
                    "C02",
                    f"ligne DPGF réf. {d.ref_cctp} — « {d.designation} » — sans article "
                    f"correspondant au CCTP",
                    f"DPGF-{d.ref_cctp}",
                ))
        return ecarts

    cles_cctp = {(o.lot, o.ref_cctp) for o in ouvrages}
    cles_dpgf = {(d.lot, d.ref_cctp) for d in dpgf}
    for o in ouvrages:
        if (o.lot, o.ref_cctp) not in cles_dpgf:
            ecarts.append((
                "C01",
                f"article {o.ref_cctp} du lot {o.lot} présent au CCTP mais absent de la DPGF "
                f"— « {o.designation} »",
                o.id,
            ))
    for d in dpgf:
        if (d.lot, d.ref_cctp) not in cles_cctp:
            ecarts.append((
                "C02",
                f"ligne DPGF lot {d.lot}, réf. {d.ref_cctp} — « {d.designation} » — sans article "
                f"correspondant au CCTP",
                f"DPGF-{d.lot}-{d.ref_cctp}",
            ))
    return ecarts
