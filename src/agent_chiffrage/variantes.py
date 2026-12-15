"""Variantes : presenter une offre de base et une ou plusieurs solutions alternatives.

Une variante n'est pas un chiffrage parallele : c'est une **transformation declaree** du
chiffrage de base. Chaque ecart est donc imputable a une ligne de variante (substitution
de ressource, ajout, suppression, coefficient de quantite), et non a un recalcul opaque.

Le fichier d'entree `variantes.csv` decrit les transformations :

    code_variante;libelle_variante;description;ref_cctp;action;code_ressource;facteur;\
designation;unite;quantite_ref;commentaire

    action = substituer | ajouter | supprimer
"""
from __future__ import annotations

import csv
import copy
from dataclasses import dataclass, field
from pathlib import Path

from .core import Ouvrage, num, pct
from .pipeline import Resultat
from . import pricing

ACTIONS = {"substituer", "ajouter", "supprimer"}


@dataclass
class Substitution:
    ref_cctp: str
    action: str
    code_ressource: str = ""
    facteur: float = 1.0
    designation: str = ""
    unite: str = ""
    quantite_ref: str = ""
    commentaire: str = ""


@dataclass
class Variante:
    code: str
    libelle: str
    description: str = ""
    lignes: list[Substitution] = field(default_factory=list)


@dataclass
class LigneVariante:
    ref_cctp: str
    designation: str
    unite: str
    nature: str                 # substituee | ajoutee | supprimee | quantite
    quantite: float | None = None
    pu_base: float | None = None
    pu_variante: float | None = None
    montant_base: float | None = None
    montant_variante: float | None = None
    commentaire: str = ""

    @property
    def ecart(self) -> float:
        base = self.montant_base or 0.0
        var = self.montant_variante or 0.0
        return round(var - base, 2)


@dataclass
class ResultatVariante:
    code: str
    libelle: str
    description: str
    total_ht: float
    total_base: float
    lignes_modifiees: list[LigneVariante] = field(default_factory=list)

    @property
    def ecart_ht(self) -> float:
        return round(self.total_ht - self.total_base, 2)

    @property
    def ecart_pct(self) -> float:
        return round(100 * self.ecart_ht / self.total_base, 2) if self.total_base else 0.0

    @property
    def ajouts(self) -> list[LigneVariante]:
        return [l for l in self.lignes_modifiees if l.nature == "ajoutee"]


# --------------------------------------------------------------------------- #
# Lecture du fichier de variantes
# --------------------------------------------------------------------------- #
def charger_variantes(chemin: Path) -> list[Variante]:
    if chemin is None or not Path(chemin).exists():
        return []
    with Path(chemin).open(encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh, delimiter=";"))
    variantes: dict[str, Variante] = {}
    for r in rows:
        code = (r.get("code_variante") or "").strip()
        if not code:
            continue
        v = variantes.setdefault(code, Variante(
            code=code, libelle=(r.get("libelle_variante") or code).strip(),
            description=(r.get("description") or "").strip()))
        action = (r.get("action") or "").strip().lower()
        if action not in ACTIONS:
            continue
        try:
            facteur = float(str(r.get("facteur") or "1").replace(",", "."))
        except ValueError:
            facteur = 1.0
        v.lignes.append(Substitution(
            ref_cctp=(r.get("ref_cctp") or "").strip(), action=action,
            code_ressource=(r.get("code_ressource") or "").strip(), facteur=facteur,
            designation=(r.get("designation") or "").strip(),
            unite=(r.get("unite") or "").strip(),
            quantite_ref=(r.get("quantite_ref") or "").strip(),
            commentaire=(r.get("commentaire") or "").strip()))
    return list(variantes.values())


# --------------------------------------------------------------------------- #
# Application
# --------------------------------------------------------------------------- #
def _par_ref(ouvrages: list[Ouvrage], ref: str) -> Ouvrage | None:
    for o in ouvrages:
        if o.ref_cctp.strip().upper() == ref.strip().upper():
            return o
    return None


def _rechiffrer(ouvrage: Ouvrage, projet, ligne_biblio: dict, seuil: float) -> None:
    ouvrage.code_lib = ligne_biblio["code_ouvrage"]
    ouvrage.libelle_lib = ligne_biblio["designation"]
    ouvrage.source_prix = ligne_biblio.get("source")
    ouvrage.alertes = []
    pricing.chiffrer(ouvrage, projet, {ligne_biblio["code_ouvrage"]: ligne_biblio}, seuil)


def appliquer_variante(resultat: Resultat, variante: Variante,
                       bibliotheque: list[dict]) -> ResultatVariante:
    """Retourne le chiffrage de la variante et la liste des lignes impactees."""
    biblio = {l["code_ouvrage"]: l for l in bibliotheque}
    seuil = float(resultat.projet.hypotheses.get("seuil_confiance_validation", 0.75))
    base_total = resultat.totaux["total_ht"]
    ouvrages = copy.deepcopy(resultat.ouvrages)
    impactees: list[LigneVariante] = []
    ajouts: list[tuple[Substitution, Ouvrage]] = []

    for sub in variante.lignes:
        cible = _par_ref(ouvrages, sub.ref_cctp) if sub.ref_cctp else None
        if sub.action == "supprimer":
            if cible is None:
                continue
            impactees.append(LigneVariante(
                ref_cctp=cible.ref_cctp, designation=cible.designation, unite=cible.unite,
                nature="supprimee", quantite=cible.quantite,
                pu_base=cible.prix_vente_propose, montant_base=cible.montant,
                montant_variante=0.0, commentaire=sub.commentaire or "ouvrage retire de l'offre"))
            cible.montant = None
            cible.prix_vente_propose = None
            cible.statut = "variante_supprimee"
            continue

        if sub.action == "substituer":
            if cible is None or sub.code_ressource not in biblio:
                continue
            base_montant, base_pu = cible.montant, cible.prix_vente_propose
            if sub.facteur and sub.facteur != 1.0 and cible.quantite is not None:
                cible.quantite = round(cible.quantite * sub.facteur, 2)
            _rechiffrer(cible, resultat.projet, biblio[sub.code_ressource], seuil)
            impactees.append(LigneVariante(
                ref_cctp=cible.ref_cctp, designation=cible.designation, unite=cible.unite,
                nature="substituee", quantite=cible.quantite, pu_base=base_pu,
                pu_variante=cible.prix_vente_propose, montant_base=base_montant,
                montant_variante=cible.montant,
                commentaire=sub.commentaire or
                f"ressource {sub.code_ressource} au lieu de l'ouvrage de base"))
            continue

        if sub.action == "ajouter":
            if sub.code_ressource not in biblio:
                continue
            source = _par_ref(ouvrages, sub.quantite_ref) if sub.quantite_ref else cible
            quantite = source.quantite if source is not None else None
            if quantite is not None and sub.facteur and sub.facteur != 1.0:
                quantite = round(quantite * sub.facteur, 2)
            nouveau = Ouvrage(
                id=f"{variante.code}-{sub.ref_cctp or len(ajouts) + 1}",
                batiment=source.batiment if source is not None else "A",
                lot=source.lot if source is not None else "",
                lot_libelle=source.lot_libelle if source is not None else "",
                ref_cctp=sub.ref_cctp or f"{variante.code}-{len(ajouts) + 1}",
                designation=sub.designation or biblio[sub.code_ressource]["designation"],
                unite=sub.unite or biblio[sub.code_ressource].get("unite", ""),
                quantite=quantite,
                origine_quantite="variante",
                trace_metre=[f"ligne ajoutée par la variante {variante.code}"
                             + (f" (quantité reprise de {sub.quantite_ref})" if sub.quantite_ref else "")],
            )
            if quantite is not None:
                _rechiffrer(nouveau, resultat.projet, biblio[sub.code_ressource], seuil)
            ajouts.append((sub, nouveau))
            ouvrages.append(nouveau)
            impactees.append(LigneVariante(
                ref_cctp=nouveau.ref_cctp, designation=nouveau.designation,
                unite=nouveau.unite, nature="ajoutee", quantite=quantite,
                pu_variante=nouveau.prix_vente_propose, montant_variante=(nouveau.montant or 0) or None,
                commentaire=sub.commentaire or "ouvrage ajoute par la variante"))

    total = round(sum(o.montant or 0.0 for o in ouvrages), 2)
    return ResultatVariante(code=variante.code, libelle=variante.libelle,
                            description=variante.description, total_ht=total,
                            total_base=base_total, lignes_modifiees=impactees)


# --------------------------------------------------------------------------- #
# Rapport
# --------------------------------------------------------------------------- #
def ecrire_rapport_variantes(chemin: Path, variantes: list[ResultatVariante],
                             resultat: Resultat) -> None:
    """Présentation d'une ou plusieurs variantes, en markdown.

    Même exigence que l'analyse documentaire : chaque écart est rattaché à une ligne, et
    les lignes ajoutées par la variante sont signalées puis surlignées dans le classeur.
    """
    p = resultat.projet
    lignes = [
        f"# Présentation des variantes — {p.nom}",
        "",
        f"Offre de base : **{num(resultat.totaux['total_ht'])} € HT** "
        f"(phase {p.phase}, incertitude ± {num(p.incertitude_pct, 1)} %)",
        "",
        "Une variante est une transformation **déclarée** de l'offre de base : chaque écart "
        "est rattaché à une ligne, avec son prix de base, son prix de variante et sa "
        "quantité. Les lignes ajoutées par la variante sont surlignées en vert dans le "
        "classeur (feuille Variantes) et signalées « AJOUT variante » dans cette note.",
        "",
    ]
    if not variantes:
        lignes += ["Aucune variante définie pour ce dossier.", "",
                   "Pour en présenter une, fournir `variantes.csv` :", "",
                   "```",
                   "code_variante;libelle_variante;description;ref_cctp;action;code_ressource;"
                   "facteur;designation;unite;quantite_ref;commentaire",
                   "```", ""]
        chemin.write_text("\n".join(lignes), encoding="utf-8")
        return

    lignes += ["| Variante | Total HT | Écart / base | Écart % | Lignes modifiées |",
               "| :-- | --: | --: | --: | --: |"]
    for v in variantes:
        lignes.append(f"| {v.libelle} | {num(v.total_ht)} | {num(v.ecart_ht)} | "
                      f"{pct(v.ecart_pct)} | {len(v.lignes_modifiees)} |")

    for v in variantes:
        lignes += ["", f"## {v.libelle}", ""]
        if v.description:
            lignes += [v.description, ""]
        lignes += ["| Réf. | Désignation | Nature | Qté | P.U. base | P.U. variante | "
                   "Montant base | Montant variante | Écart | Commentaire |",
                   "| :-- | :-- | :-- | --: | --: | --: | --: | --: | --: | :-- |"]
        for l in v.lignes_modifiees:
            nature = {"substituee": "substitution", "ajoutee": "**AJOUT variante**",
                      "supprimee": "suppression"}.get(l.nature, l.nature)
            lignes.append(
                f"| {l.ref_cctp} | {l.designation[:55]} | {nature} | {num(l.quantite)} | "
                f"{num(l.pu_base)} | {num(l.pu_variante)} | {num(l.montant_base)} | "
                f"{num(l.montant_variante)} | {num(l.ecart)} | {l.commentaire[:70]} |")
        lignes += ["", f"**Total variante : {num(v.total_ht)} € HT** "
                       f"({num(v.ecart_ht)} €, {pct(v.ecart_pct)} par rapport à l'offre de base).",
                   "", "Cette variante n'est pas une offre : elle est soumise à validation "
                       "humaine du prix de vente, comme l'offre de base.", ""]
    chemin.write_text("\n".join(lignes), encoding="utf-8")
