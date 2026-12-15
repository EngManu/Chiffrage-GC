"""Echéancier prévisionnel : transformer un total en courbe de dépense mensuelle.

Un chiffrage ne dit pas *quand* l'argent part. Ce module répartit le montant de chaque lot
sur des mois, soit à partir d'un planning fourni avec le dossier (`planning.csv`), soit
selon une hypothèse explicite — jamais silencieuse.

Hypothèse par défaut, quand aucun planning n'est fourni :
  - les lots sont enchaînés dans l'ordre de leur code ;
  - la durée d'un lot est proportionnelle à son poids dans le total, bornée entre 1 et
    6 mois ;
  - la dépense d'un lot est répartie uniformément sur ses mois.
C'est une **hypothèse de répartition**, pas un planning d'exécution : elle sert à vérifier
l'ordre de grandeur de la trésorerie, et doit être remplacée par le planning réel.

Ce que le module ne fait pas : il ne décale pas les prix dans le temps (pas d'actualisation
financière), il ne modélise pas les retenues de garantie ni les délais de paiement.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path

from .core import cle_lot, num, parse_nombre, pct

DUREE_MIN = 1
DUREE_MAX = 6
FICHIER_PLANNING = "planning.csv"


@dataclass
class LotPlanifie:
    lot: str
    libelle: str
    montant: float
    mois_debut: int
    duree_mois: int
    origine: str = "hypothèse"      # planning | hypothèse

    @property
    def mois_fin(self) -> int:
        return self.mois_debut + self.duree_mois - 1

    @property
    def montant_mensuel(self) -> float:
        return self.montant / self.duree_mois if self.duree_mois else 0.0


@dataclass
class Mois:
    mois: int
    montant: float
    cumul: float
    part_pct: float
    cumul_pct: float


@dataclass
class Echeancier:
    lots: list[LotPlanifie] = field(default_factory=list)
    mois: list[Mois] = field(default_factory=list)
    total_ht: float = 0.0
    source: str = "hypothèse"
    note: str = ""

    @property
    def duree_mois(self) -> int:
        return max((m.mois for m in self.mois), default=0)

    @property
    def mois_pic(self) -> Mois | None:
        return max(self.mois, key=lambda m: m.montant, default=None)

    def mois_a(self, part: float) -> Mois | None:
        """Premier mois où le cumul atteint `part` (0,8 = 80 %)."""
        for m in self.mois:
            if m.cumul_pct >= part * 100.0:
                return m
        return self.mois[-1] if self.mois else None

    def resume(self) -> dict:
        return {
            "duree_mois": self.duree_mois,
            "total_ht": round(self.total_ht, 2),
            "source": self.source,
            "note": self.note,
            "mois": [{"mois": m.mois, "montant": round(m.montant, 2),
                      "cumul": round(m.cumul, 2), "part_pct": round(m.part_pct, 1),
                      "cumul_pct": round(m.cumul_pct, 1)} for m in self.mois],
            "lots": [{"lot": l.lot, "libelle": l.libelle, "montant": round(l.montant, 2),
                      "mois_debut": l.mois_debut, "duree_mois": l.duree_mois,
                      "origine": l.origine} for l in self.lots],
            "mois_pic": ({"mois": self.mois_pic.mois, "montant": round(self.mois_pic.montant, 2)}
                         if self.mois_pic else None),
            "mois_80": ({"mois": m.mois, "cumul_pct": round(m.cumul_pct, 1)}
                        if (m := self.mois_a(0.8)) else None),
        }


# --------------------------------------------------------------------------- #
# Lecture d'un planning fourni
# --------------------------------------------------------------------------- #
def charger_planning(dossier: Path) -> dict[str, tuple[int, int]]:
    """`planning.csv` : lot;mois_debut;duree_mois. Les colonnes absentes sont ignorées."""
    chemin = Path(dossier) / FICHIER_PLANNING
    if not chemin.exists():
        return {}
    sortie: dict[str, tuple[int, int]] = {}
    with chemin.open(encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh, delimiter=";"):
            if not (row.get("lot") or "").strip():
                continue
            debut = parse_nombre(row.get("mois_debut")) or 1
            duree = parse_nombre(row.get("duree_mois")) or 1
            sortie[cle_lot(row["lot"])] = (max(1, int(debut)), max(1, int(duree)))
    return sortie


# --------------------------------------------------------------------------- #
# Construction
# --------------------------------------------------------------------------- #
def _duree_hypothese(part: float) -> int:
    """Durée proportionnelle au poids du lot, bornée : 1 mois pour 8 %, 6 mois pour 50 %."""
    duree = round(part * 100.0 / 8.0)
    return max(DUREE_MIN, min(DUREE_MAX, duree))


def construire(resultat, planning: dict[str, tuple[int, int]] | None = None) -> Echeancier:
    """Répartit le total HT du chiffrage sur des mois. Déterministe et explicite."""
    planning = planning or {}
    ventilation = getattr(resultat, "ventilation", {}) or {}
    total = float(resultat.totaux.get("total_ht") or 0.0)
    lignes = [(lot, v.get("libelle") or "", float(v.get("montant") or 0.0))
              for lot, v in sorted(ventilation.items()) if (v.get("montant") or 0.0) > 0]
    if not lignes:
        return Echeancier(total_ht=total, source="indisponible",
                          note="Aucun montant chiffré : aucun échéancier possible.")

    lots: list[LotPlanifie] = []
    if planning:
        for lot, libelle, montant in lignes:
            debut, duree = planning.get(lot, (0, 0))
            if debut:
                lots.append(LotPlanifie(lot=lot, libelle=libelle, montant=montant,
                                        mois_debut=debut, duree_mois=duree,
                                        origine="planning"))
            else:                       # lot absent du planning : hypothèse locale
                lots.append(LotPlanifie(lot=lot, libelle=libelle, montant=montant,
                                        mois_debut=1,
                                        duree_mois=_duree_hypothese(montant / total if total else 0),
                                        origine="hypothèse"))
        # les lots « hypothèse » sont décalés après les lots planifiés déjà positionnés
        fin_planifiee = max((l.mois_fin for l in lots if l.origine == "planning"), default=0)
        for l in lots:
            if l.origine == "hypothèse":
                l.mois_debut = fin_planifiee + 1
                fin_planifiee = l.mois_fin
        source = "planning fourni (lots non planifiés : hypothèse)"
        note = ("Le planning du dossier est utilisé tel quel. Les lots qui n'y figurent pas "
                "sont placés après, selon l'hypothèse par défaut.")
    else:
        debut = 1
        for lot, libelle, montant in lignes:
            duree = _duree_hypothese(montant / total if total else 0)
            lots.append(LotPlanifie(lot=lot, libelle=libelle, montant=montant,
                                    mois_debut=debut, duree_mois=duree))
            debut += duree
        source = "hypothèse de répartition"
        note = ("Aucun planning fourni : lots enchaînés dans l'ordre de leur code, durée "
                "proportionnelle au poids du lot (1 à 6 mois), répartition uniforme. "
                "Hypothèse à remplacer par le planning réel — déposez un `planning.csv` "
                "(lot;mois_debut;duree_mois) pour l'utiliser tel quel.")

    nb_mois = max(l.mois_fin for l in lots)
    par_mois = [0.0] * (nb_mois + 1)
    for l in lots:
        for m in range(l.mois_debut, l.mois_fin + 1):
            par_mois[m] += l.montant_mensuel
    cumul = 0.0
    total_reparti = sum(par_mois) or 1.0
    mois: list[Mois] = []
    for m in range(1, nb_mois + 1):
        montant = round(par_mois[m], 2)
        cumul = round(cumul + montant, 2)
        mois.append(Mois(mois=m, montant=montant, cumul=cumul,
                         part_pct=100.0 * montant / total_reparti,
                         cumul_pct=100.0 * cumul / total_reparti))
    return Echeancier(lots=lots, mois=mois, total_ht=round(sum(par_mois), 2),
                      source=source, note=note)


# --------------------------------------------------------------------------- #
# Ecritures
# --------------------------------------------------------------------------- #
def ecrire_csv(chemin: Path, echeancier: Echeancier) -> None:
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with chemin.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["mois", "montant_ht", "cumul_ht", "part_pct", "cumul_pct"])
        for m in echeancier.mois:
            w.writerow([m.mois, num(m.montant), num(m.cumul), num(m.part_pct, 1),
                        num(m.cumul_pct, 1)])
        w.writerow([])
        w.writerow(["lot", "libelle", "montant_ht", "mois_debut", "duree_mois", "origine"])
        for l in echeancier.lots:
            w.writerow([l.lot, l.libelle, num(l.montant), l.mois_debut, l.duree_mois,
                        l.origine])


def ecrire_rapport(chemin: Path, echeancier: Echeancier, resultat) -> None:
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    lignes = ["# Échéancier prévisionnel", "",
              f"Dossier : **{resultat.projet.nom}** · montant réparti : "
              f"**{num(echeancier.total_ht)} € HT** · durée : {echeancier.duree_mois} mois",
              "", f"Source de la répartition : **{echeancier.source}**.", ""]
    if echeancier.note:
        lignes += [echeancier.note, ""]
    if not echeancier.mois:
        lignes += ["Aucun montant à répartir.", ""]
        chemin.write_text("\n".join(lignes), encoding="utf-8")
        return

    pic = echeancier.mois_pic
    m80 = echeancier.mois_a(0.8)
    lignes += ["## Points de repère", "",
               f"- Mois de plus forte dépense : **M{pic.mois}** ({num(pic.montant)} €)",
               f"- 80 % de la dépense atteints fin **M{m80.mois}** ({pct(m80.cumul_pct)})"
               if m80 else "- 80 % de la dépense : non atteint", ""]
    lignes += ["## Courbe mensuelle", "",
               "| Mois | Montant HT | Cumul HT | Part du total | Cumul % |",
               "| --: | --: | --: | --: | --: |"]
    for m in echeancier.mois:
        lignes.append(f"| M{m.mois} | {num(m.montant)} € | {num(m.cumul)} € | "
                      f"{pct(m.part_pct)} | {pct(m.cumul_pct)} |")
    lignes += ["", "## Par lot", "",
               "| Lot | Libellé | Montant | Début | Durée | Origine |",
               "| :-- | :-- | --: | --: | --: | :-- |"]
    for l in echeancier.lots:
        lignes.append(f"| {l.lot} | {l.libelle} | {num(l.montant)} € | M{l.mois_debut} | "
                      f"{l.duree_mois} mois | {l.origine} |")
    lignes += ["", "## Ce que cet échéancier ne fait pas", "",
               "- Il ne remplace pas un planning d'exécution : pas de liens de dépendance, "
               "pas de chemin critique.",
               "- Il n'actualise pas les prix dans le temps (pas d'indexation, pas de "
               "révision de prix).",
               "- Il ignore les retenues de garantie, les avances et les délais de paiement.",
               ""]
    chemin.write_text("\n".join(lignes), encoding="utf-8")
