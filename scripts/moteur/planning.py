# -*- coding: utf-8 -*-
"""Planning : jours ouvrés, durées et chemin critique.

Volontairement simple et déterministe : un réseau de tâches en fin-début,
calculé au plus tôt / au plus tard, avec les jours fériés français.
"""
from __future__ import annotations

import datetime as dt
from typing import Iterable, Sequence

__all__ = [
    "jours_feries", "est_ouvre", "jours_ouvres", "date_fin", "chemin_critique",
    "duree_totale",
]

# Jours fériés fixes ; les fêtes mobiles (Pâques, Pentecôte) sont calculées.
FERIES_FIXES = ((1, 1), (5, 1), (5, 8), (7, 14), (8, 15), (11, 1), (11, 11), (12, 25))


def _paques(annee: int) -> dt.date:
    """Algorithme de Meeus/Jones/Butcher (grégorien)."""
    a = annee % 19
    b, c = divmod(annee, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mois = (h + l - 7 * m + 114) // 31
    jour = ((h + l - 7 * m + 114) % 31) + 1
    return dt.date(annee, mois, jour)


def jours_feries(annee: int) -> set:
    """Jours fériés légaux métropolitains."""
    p = _paques(annee)
    mobiles = (p + dt.timedelta(days=1), p + dt.timedelta(days=39), p + dt.timedelta(days=50))
    return {dt.date(annee, m, j) for (m, j) in FERIES_FIXES} | set(mobiles)


def est_ouvre(jour: dt.date, feries: Iterable[dt.date] = ()) -> bool:
    """Du lundi au vendredi, hors jours fériés."""
    return jour.weekday() < 5 and jour not in set(feries)


def jours_ouvres(debut: dt.date, duree: int, feries: Iterable[dt.date] = None) -> dt.date:
    """Date de fin après `duree` jours ouvrés, début inclus."""
    if duree <= 0:
        return debut
    feries = set(feries) if feries is not None else jours_feries(debut.year) | jours_feries(debut.year + 1)
    jour, restants = debut, duree
    while True:
        if est_ouvre(jour, feries):
            restants -= 1
            if restants == 0:
                return jour
        jour += dt.timedelta(days=1)


def date_fin(debut: dt.date, duree: int, feries: Iterable[dt.date] = None) -> dt.date:
    """Alias explicite de `jours_ouvres`."""
    return jours_ouvres(debut, duree, feries)


def chemin_critique(taches: Sequence[dict]) -> dict:
    """Réseau fin-début.

    `taches` : [{"id": "GO", "duree": 10, "apres": []}, …]

    Retourne, pour chaque tâche : début au plus tôt, fin au plus tôt, début au
    plus tard, marge totale ; et la liste des tâches critiques (marge = 0).
    """
    par_id = {t["id"]: t for t in taches}
    if len(par_id) != len(taches):
        raise ValueError("identifiants de tâches en double")
    for t in taches:
        for a in t.get("apres") or []:
            if a not in par_id:
                raise ValueError(f"dépendance inconnue : {a} (tâche {t['id']})")

    # tri topologique
    ordre, vus = [], set()

    def visiter(tid, pile=()):
        if tid in vus:
            return
        if tid in pile:
            raise ValueError(f"cycle de dépendances autour de {tid}")
        for a in par_id[tid].get("apres") or []:
            visiter(a, pile + (tid,))
        vus.add(tid)
        ordre.append(tid)

    for t in taches:
        visiter(t["id"])

    # au plus tôt
    debut_tot, fin_tot = {}, {}
    for tid in ordre:
        t = par_id[tid]
        debut_tot[tid] = max([fin_tot[a] for a in (t.get("apres") or [])], default=0)
        fin_tot[tid] = debut_tot[tid] + int(t.get("duree") or 0)

    fin_projet = max(fin_tot.values(), default=0)

    # au plus tard (parcours inverse)
    debut_tard, fin_tard = {}, {}
    for tid in reversed(ordre):
        succ = [s["id"] for s in taches if tid in (s.get("apres") or [])]
        fin_tard[tid] = min([debut_tard[s] for s in succ], default=fin_projet)
        debut_tard[tid] = fin_tard[tid] - int(par_id[tid].get("duree") or 0)

    detail = {}
    for tid in ordre:
        detail[tid] = {
            "duree": int(par_id[tid].get("duree") or 0),
            "debut_tot": debut_tot[tid],
            "fin_tot": fin_tot[tid],
            "debut_tard": debut_tard[tid],
            "fin_tard": fin_tard[tid],
            "marge": debut_tard[tid] - debut_tot[tid],
        }
    critiques = [tid for tid in ordre if detail[tid]["marge"] == 0]
    return {"duree_totale": fin_projet, "taches": detail, "critiques": critiques}


def duree_totale(taches: Sequence[dict]) -> int:
    """Durée du projet en jours ouvrés (chemin le plus long)."""
    return chemin_critique(taches)["duree_totale"]
