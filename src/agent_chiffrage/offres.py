"""Analyse comparative des offres recues : qui est comparable, qui est aberrant.

Un chiffrage ne sert a rien s'il ne permet pas de trancher entre des offres. Ce module
compare chaque offre d'entreprise a la DPGF de l'agent, ligne a ligne, et qualifie les
ecarts. Il ne « choisit » jamais une entreprise : il montre ce qui est comparable, ce qui
manque, ce qui est anormalement bas, et ce qui n'est pas comparable du tout.

Regles :
  - un ecart de prix unitaire n'est juge que si l'unite et la quantite sont comparables ;
  - une ligne absente de l'offre est un oubli presume, jamais un prix nul suppose ;
  - une offre peut etre moins-chere parce qu'elle est incomplete : les deux constats
    sont toujours donnes ensemble.
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from pathlib import Path

from .core import Alerte, cle_lot, num, parse_nombre, pct

# seuils de qualification, explicites et modifiables
SEUIL_ABERRANT_PCT = 40.0        # ecart de P.U. au-dela duquel la ligne est a examiner
SEUIL_OFFRE_BASSE_PCT = -15.0    # ecart global en dessous duquel l'offre est « basse »
SEUIL_OFFRE_HAUTE_PCT = 25.0     # ecart global au-dela duquel l'offre est « haute »

EXTENSIONS = {".csv", ".txt", ".xlsx", ".xls"}
# ces fichiers accompagnent souvent les offres : ce ne sont pas des offres
_NOMS_IGNORES = ("lisez", "readme", "notice", "modele", "modèle", "template", "exemple")

# synonymes de colonnes acceptes : une offre d'entreprise n'a jamais exactement
# l'entete attendu, et refuser le fichier serait absurde.
_ALIAS_REF = ("ref_cctp", "ref", "reference", "no", "num", "numero", "code", "article")
_ALIAS_LOT = ("lot", "lot_code", "code_lot")
_ALIAS_DESIGNATION = ("designation", "libelle", "description", "prestation", "ouvrage")
_ALIAS_UNITE = ("unite", "unit", "u", "um")
_ALIAS_QUANTITE = ("quantite", "qte", "quantity", "qty")
_ALIAS_PU = ("prix_unitaire", "pu", "prix", "price", "pu_ht", "prix_unit")
_ALIAS_MONTANT = ("montant", "total", "montant_ht", "amount", "total_ht")


@dataclass
class LigneOffre:
    lot: str
    ref: str
    designation: str
    unite: str
    quantite: float | None = None
    pu: float | None = None
    montant: float | None = None

    @property
    def montant_calcule(self) -> float | None:
        if self.montant is not None:
            return self.montant
        if self.pu is not None and self.quantite is not None:
            return round(self.pu * self.quantite, 2)
        return None


@dataclass
class Offre:
    entreprise: str
    chemin: Path
    lignes: list[LigneOffre] = field(default_factory=list)
    avertissements: list[str] = field(default_factory=list)

    @property
    def total_ht(self) -> float:
        return round(sum(l.montant_calcule or 0.0 for l in self.lignes), 2)

    @property
    def nb_lignes_chiffrees(self) -> int:
        return sum(1 for l in self.lignes if l.montant_calcule is not None)


@dataclass
class EcartLigne:
    ref: str
    designation: str
    unite: str
    quantite_agent: float | None
    pu_agent: float | None
    montant_agent: float | None
    pu_offre: float | None
    montant_offre: float | None
    nature: str            # concordante | prix_aberrant | absente | en_trop | unite_divergente
    ecart: float | None = None
    ecart_pct: float | None = None

    @property
    def commentaire(self) -> str:
        return {
            "concordante": "prix cohérent avec le chiffrage de l'agent",
            "prix_aberrant": "écart de prix unitaire supérieur au seuil : à justifier",
            "absente": "ligne de la DPGF absente de l'offre : oubli présumé",
            "en_trop": "ligne proposée hors DPGF : option ou erreur de report",
            "unite_divergente": "unité ou quantité différente : comparaison impossible",
        }.get(self.nature, "")


@dataclass
class ComparaisonOffre:
    offre: Offre
    total_ht: float
    ecart_ht: float
    ecart_pct: float
    lignes: list[EcartLigne]
    nb_concordantes: int = 0
    nb_aberrantes: int = 0
    nb_absentes: int = 0
    nb_en_trop: int = 0
    nb_unites_divergentes: int = 0
    rang: int = 0
    verdict: str = "comparable"
    commentaire: str = ""

    @property
    def entreprise(self) -> str:
        return self.offre.entreprise

    @property
    def ecart_moyenne_pct(self) -> float | None:
        return None      # renseigne apres coup par `comparer`


# --------------------------------------------------------------------------- #
# Lecture des offres
# --------------------------------------------------------------------------- #
def _chercher_colonne(entetes: list[str], alias: tuple[str, ...]) -> str | None:
    normalises = {re.sub(r"[^a-z0-9_]", "", str(h).lower()): h for h in entetes if h}
    for candidat in alias:
        if candidat in normalises:
            return normalises[candidat]
    for cle, original in normalises.items():
        for candidat in alias:
            if cle.startswith(candidat) or candidat in cle:
                return original
    return None


def _lignes_fichier(chemin: Path) -> list[dict]:
    """Rend une liste de dictionnaires, quel que soit le format d'entree."""
    suffixe = chemin.suffix.lower()
    if suffixe in {".xlsx", ".xls"}:
        from .ingest_dce import _lignes_xlsx
        brut = _lignes_xlsx(chemin)
        if not brut:
            return []
        entetes = [str(c) if c is not None else "" for c in brut[0]]
        sortie = []
        for ligne in brut[1:]:
            valeurs = list(ligne) + [None] * (len(entetes) - len(ligne))
            sortie.append({entetes[i]: valeurs[i] for i in range(len(entetes))})
        return sortie
    texte = chemin.read_text(encoding="utf-8-sig", errors="replace")
    entete = texte.splitlines()[0] if texte.splitlines() else ""
    try:
        separateur = csv.Sniffer().sniff(entete, delimiters=";,\t").delimiter
    except csv.Error:
        separateur = ";" if entete.count(";") >= entete.count(",") else ","
    return list(csv.DictReader(texte.splitlines(), delimiter=separateur))


def charger_offre(chemin: Path, entreprise: str | None = None) -> Offre:
    """Lit une offre d'entreprise, en toleraant les entetes et les formats."""
    chemin = Path(chemin)
    nom = entreprise or _nom_entreprise(chemin)
    offre = Offre(entreprise=nom, chemin=chemin)
    rows = _lignes_fichier(chemin)
    if not rows:
        offre.avertissements.append("fichier vide ou illisible")
        return offre
    entetes = list(rows[0].keys())
    c_ref = _chercher_colonne(entetes, _ALIAS_REF)
    c_lot = _chercher_colonne(entetes, _ALIAS_LOT)
    c_des = _chercher_colonne(entetes, _ALIAS_DESIGNATION)
    c_uni = _chercher_colonne(entetes, _ALIAS_UNITE)
    c_qte = _chercher_colonne(entetes, _ALIAS_QUANTITE)
    c_pu = _chercher_colonne(entetes, _ALIAS_PU)
    c_mnt = _chercher_colonne(entetes, _ALIAS_MONTANT)
    if not c_ref and not c_des:
        offre.avertissements.append(
            "aucune colonne de référence ni de désignation : offre non exploitable")
        return offre
    for r in rows:
        ref = str(r.get(c_ref) or "").strip() if c_ref else ""
        designation = str(r.get(c_des) or "").strip() if c_des else ""
        if not ref and not designation:
            continue
        offre.lignes.append(LigneOffre(
            lot=cle_lot(r.get(c_lot)) if c_lot and r.get(c_lot) else "",
            ref=ref,
            designation=designation,
            unite=str(r.get(c_uni) or "").strip() if c_uni else "",
            quantite=parse_nombre(r.get(c_qte)) if c_qte else None,
            pu=parse_nombre(r.get(c_pu)) if c_pu else None,
            montant=parse_nombre(r.get(c_mnt)) if c_mnt else None,
        ))
    if c_pu is None and c_mnt is None:
        offre.avertissements.append("aucune colonne de prix : offre non chiffree")
    return offre


def _nom_entreprise(chemin: Path) -> str:
    """'offre_batipose_2026.csv' -> 'Batipose'."""
    base = chemin.stem
    base = re.sub(r"^(offres?|devis|proposition)[_-]?", "", base, flags=re.IGNORECASE)
    base = re.sub(r"[_-]?\d{4}([_-]\d{2})?$", "", base)
    base = base.replace("_", " ").replace("-", " ").strip()
    return base.title() if base else chemin.stem


def decouvrir_offres(dossier: Path) -> list[Path]:
    """Toutes les offres deposees avec le dossier : `offres/` ou fichiers `offre_*`."""
    dossier = Path(dossier)
    chemins: list[Path] = []
    def _est_offre(p: Path) -> bool:
        return (p.is_file() and p.suffix.lower() in EXTENSIONS
                and not any(motif in p.stem.lower() for motif in _NOMS_IGNORES))

    sous_dossier = dossier / "offres"
    if sous_dossier.is_dir():
        chemins += [p for p in sorted(sous_dossier.iterdir()) if _est_offre(p)]
    for p in sorted(dossier.iterdir()) if dossier.is_dir() else []:
        if _est_offre(p) and re.match(r"^(offres?|devis)[_-]", p.name, re.IGNORECASE):
            chemins.append(p)
    vus, sortie = set(), []
    for p in chemins:
        if p.resolve() not in vus:
            vus.add(p.resolve())
            sortie.append(p)
    return sortie


def charger_offres(dossier: Path) -> list[Offre]:
    return [charger_offre(p) for p in decouvrir_offres(dossier)]


# --------------------------------------------------------------------------- #
# Comparaison
# --------------------------------------------------------------------------- #
def _cle(ligne) -> str:
    # Ouvrage porte `ref_cctp`, LigneOffre porte `ref` : la comparaison doit se faire
    # sur la même clé, sinon tout ressort « en trop » d'un côté et « absente » de l'autre.
    ref = (getattr(ligne, "ref_cctp", "") or getattr(ligne, "ref", "") or "").strip()
    if ref:
        return ref
    return "~" + re.sub(r"\s+", " ", (getattr(ligne, "designation", "") or "").lower()).strip()


def comparer(resultat, offres: list[Offre],
             seuil_aberrant: float = SEUIL_ABERRANT_PCT,
             seuil_bas: float = SEUIL_OFFRE_BASSE_PCT,
             seuil_haut: float = SEUIL_OFFRE_HAUTE_PCT) -> list[ComparaisonOffre]:
    """Compare chaque offre a la DPGF de l'agent. Aucune offre n'est ecartee d'office."""
    # seules les lignes reellement chiffrees par l'agent sont comparables : une ligne
    # sans quantite n'a pas de montant, donc pas d'ecart a mesurer.
    agent = {_cle(o): o for o in resultat.ouvrages
             if o.prix_vente_propose is not None and o.montant is not None}
    total_agent = float(resultat.totaux["total_ht"] or 0.0)
    comparaisons: list[ComparaisonOffre] = []

    for offre in offres:
        vues: set[str] = set()
        lignes: list[EcartLigne] = []
        for l in offre.lignes:
            cle = _cle(l)
            ag = agent.get(cle)
            if ag is None:
                lignes.append(EcartLigne(
                    ref=l.ref or cle, designation=l.designation, unite=l.unite,
                    quantite_agent=None, pu_agent=None, montant_agent=None,
                    pu_offre=l.pu, montant_offre=l.montant_calcule, nature="en_trop"))
                continue
            vues.add(cle)
            unite_ok = (not l.unite) or (not ag.unite) or l.unite.strip().lower() == ag.unite.strip().lower()
            quantite_ok = (l.quantite is None or ag.quantite is None
                           or abs(l.quantite - ag.quantite) <= max(0.02, 0.01 * abs(ag.quantite)))
            if not unite_ok or not quantite_ok:
                lignes.append(EcartLigne(
                    ref=cle, designation=ag.designation, unite=ag.unite,
                    quantite_agent=ag.quantite, pu_agent=ag.prix_vente_propose,
                    montant_agent=ag.montant, pu_offre=l.pu,
                    montant_offre=l.montant_calcule, nature="unite_divergente"))
                continue
            pu, mnt = ag.prix_vente_propose, l.montant_calcule
            ecart = round((mnt or 0.0) - (ag.montant or 0.0), 2)
            ecart_pct = (100.0 * ecart / ag.montant) if ag.montant else None
            nature = "concordante"
            if l.pu is None:
                nature = "absente" if mnt in (None, 0) else "concordante"
            elif ecart_pct is not None and abs(ecart_pct) > seuil_aberrant:
                nature = "prix_aberrant"
            lignes.append(EcartLigne(
                ref=cle, designation=ag.designation, unite=ag.unite,
                quantite_agent=ag.quantite, pu_agent=pu, montant_agent=ag.montant,
                pu_offre=l.pu, montant_offre=mnt, nature=nature,
                ecart=ecart, ecart_pct=ecart_pct))
        for cle, ag in agent.items():
            if cle not in vues:
                lignes.append(EcartLigne(
                    ref=cle, designation=ag.designation, unite=ag.unite,
                    quantite_agent=ag.quantite, pu_agent=ag.prix_vente_propose,
                    montant_agent=ag.montant, pu_offre=None, montant_offre=None,
                    nature="absente"))

        total = offre.total_ht
        ecart_ht = round(total - total_agent, 2)
        ecart_pct = round(100.0 * ecart_ht / total_agent, 2) if total_agent else 0.0
        cmp_ = ComparaisonOffre(offre=offre, total_ht=total, ecart_ht=ecart_ht,

                                ecart_pct=ecart_pct, lignes=lignes)
        cmp_.nb_concordantes = sum(1 for l in lignes if l.nature == "concordante")
        cmp_.nb_aberrantes = sum(1 for l in lignes if l.nature == "prix_aberrant")
        cmp_.nb_absentes = sum(1 for l in lignes if l.nature == "absente")
        cmp_.nb_en_trop = sum(1 for l in lignes if l.nature == "en_trop")
        cmp_.nb_unites_divergentes = sum(1 for l in lignes if l.nature == "unite_divergente")
        cmp_.verdict, cmp_.commentaire = _qualifier(cmp_, seuil_bas, seuil_haut)
        comparaisons.append(cmp_)

    # classement : uniquement les offres de perimetre identique (aucune ligne manquante,
    # aucune ligne en trop, unites concordantes). Une offre incomplete n'est pas classee :
    # la mettre en tete reviendrait a recommander l'offre la plus fragile.
    comparables = [c for c in comparaisons
                   if c.verdict in {"comparable", "à examiner"}
                   and not c.nb_absentes and not c.nb_en_trop and not c.nb_unites_divergentes]
    for rang, c in enumerate(sorted(comparables, key=lambda x: x.total_ht), start=1):
        c.rang = rang
    return comparaisons


def _qualifier(c: ComparaisonOffre, seuil_bas: float, seuil_haut: float) -> tuple[str, str]:
    if c.nb_unites_divergentes > len(c.lignes) / 2 and c.lignes:
        return "non comparable", ("unités ou quantités divergentes sur la majorité des lignes : "
                                  "demander une offre au format de la DPGF avant de comparer")
    if not c.offre.lignes:
        return "non comparable", "offre illisible ou vide"
    motifs: list[str] = []
    if c.nb_absentes:
        motifs.append(f"{c.nb_absentes} ligne(s) de la DPGF absente(s)")
    if c.nb_en_trop:
        motifs.append(f"{c.nb_en_trop} ligne(s) hors DPGF")
    if c.nb_aberrantes:
        motifs.append(f"{c.nb_aberrantes} prix unitaire(s) hors seuil")
    if c.ecart_pct <= seuil_bas:
        base = "offre anormalement basse au regard du chiffrage de l'agent"
        if c.nb_absentes:
            base += " — l'écart s'explique probablement par les lignes manquantes"
        return "anormalement basse", base + (f" ({', '.join(motifs)})" if motifs else "")
    if c.ecart_pct >= seuil_haut:
        return "haute", ("offre nettement supérieure au chiffrage de l'agent : vérifier le "
                         "périmètre et les hypothèses de prix"
                         + (f" ({', '.join(motifs)})" if motifs else ""))
    if c.nb_absentes or c.nb_en_trop or c.nb_aberrantes:
        return "à examiner", "; ".join(motifs)
    return "comparable", "périmètre identique et prix cohérents ligne à ligne"


def alertes(comparaisons: list[ComparaisonOffre]) -> list[Alerte]:
    """Trois contrôles de plus : offre incomplete, offre aberrante, perimetre different."""
    sortie: list[Alerte] = []
    for c in comparaisons:
        nom = c.offre.entreprise
        if c.nb_absentes:
            sortie.append(Alerte(
                code="C29", gravite="majeur",
                message=(f"offre {nom} : {c.nb_absentes} ligne(s) de la DPGF non chiffrée(s) "
                         f"sur {len(c.lignes)}"),
                cible=nom,
                detail=("Les lignes absentes ne sont pas des prix nuls : sans elles, l'offre "
                        "n'est pas comparable. Demander le complément avant analyse.")))
        if c.verdict == "anormalement basse":
            sortie.append(Alerte(
                code="C30", gravite="majeur",
                message=(f"offre {nom} anormalement basse : {pct(c.ecart_pct)} par rapport au "
                         f"chiffrage de l'agent"),
                cible=nom,
                detail=(f"Écart de {num(c.ecart_ht)} € HT. Un écart de ce niveau s'explique "
                        "par un périmètre incomplet, un prix d'appel ou une erreur de report : "
                        "il ne s'interprète jamais seul.")))
        if c.nb_unites_divergentes:
            sortie.append(Alerte(
                code="C31", gravite="mineur",
                message=(f"offre {nom} : {c.nb_unites_divergentes} ligne(s) avec unité ou "
                         "quantité différentes de la DPGF"),
                cible=nom,
                detail="La comparaison ligne à ligne est impossible : exiger une offre au "
                       "format de la DPGF (unité et quantité imposées par le DCE)."))
    return sortie


# --------------------------------------------------------------------------- #
# Ecritures
# --------------------------------------------------------------------------- #
def ecrire_comparaison_csv(chemin: Path, comparaisons: list[ComparaisonOffre]) -> None:
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with chemin.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["entreprise", "verdict", "rang", "total_ht_offre", "ecart_ht",
                    "ecart_pct", "ref", "designation", "unite", "quantite_agent",
                    "pu_agent", "montant_agent", "pu_offre", "montant_offre",
                    "ecart_ligne", "ecart_ligne_pct", "nature"])
        for c in comparaisons:
            for l in c.lignes:
                w.writerow([c.offre.entreprise, c.verdict, c.rang or "", num(c.total_ht),
                            num(c.ecart_ht), num(c.ecart_pct), l.ref, l.designation, l.unite,
                            num(l.quantite_agent), num(l.pu_agent), num(l.montant_agent),
                            num(l.pu_offre), num(l.montant_offre), num(l.ecart),
                            num(l.ecart_pct), l.nature])


def ecrire_rapport(chemin: Path, comparaisons: list[ComparaisonOffre], resultat) -> None:
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    total_agent = float(resultat.totaux["total_ht"] or 0.0)
    lignes = ["# Analyse comparative des offres", "",
              f"Dossier : **{resultat.projet.nom}** ({resultat.projet.code}) · "
              f"chiffrage de l'agent : **{num(total_agent)} € HT** · "
              f"{len(comparaisons)} offre(s) analysée(s)", ""]
    if not comparaisons:
        lignes += ["Aucune offre déposée. Déposez les offres dans `offres/` "
                   "(un fichier par entreprise, colonnes `ref_cctp;designation;unite;"
                   "quantite;prix_unitaire`) pour obtenir cette analyse.", ""]
        chemin.write_text("\n".join(lignes), encoding="utf-8")
        return

    lignes += ["## Synthèse", "",
               "| Entreprise | Total HT | Écart / agent | Verdict | Lignes manquantes | "
               "Prix hors seuil | Rang |",
               "| :-- | --: | --: | :-- | --: | --: | --: |"]
    for c in comparaisons:
        lignes.append(
            f"| {c.offre.entreprise} | {num(c.total_ht)} € | {num(c.ecart_ht)} € "
            f"({pct(c.ecart_pct)}) | {c.verdict} | {c.nb_absentes} | {c.nb_aberrantes} | "
            f"{c.rang or '—'} |")
    lignes += ["", "Le classement ne porte que sur les offres comparables : une offre "
               "incomplète n'est jamais « la moins chère ».", ""]

    for c in comparaisons:
        lignes += [f"## {c.offre.entreprise}", "",
                   f"- Fichier : `{c.offre.chemin.name}`",
                   f"- Total HT proposé : **{num(c.total_ht)} €** "
                   f"({num(c.ecart_ht)} € / agent, {pct(c.ecart_pct)})",
                   f"- Verdict : **{c.verdict}** — {c.commentaire}",
                   f"- Lignes : {c.nb_concordantes} concordante(s), {c.nb_aberrantes} "
                   f"hors seuil, {c.nb_absentes} absente(s), {c.nb_en_trop} hors DPGF, "
                   f"{c.nb_unites_divergentes} non comparable(s)"]
        if c.offre.avertissements:
            lignes.append(f"- Avertissements de lecture : "
                          f"{'; '.join(c.offre.avertissements)}")
        interessantes = [l for l in c.lignes
                         if l.nature in {"absente", "prix_aberrant", "en_trop",
                                         "unite_divergente"}]
        if interessantes:
            lignes += ["", "| Réf. | Désignation | P.U. agent | P.U. offre | Écart | "
                           "Nature | Commentaire |",
                       "| :-- | :-- | --: | --: | --: | :-- | :-- |"]
            for l in interessantes:
                lignes.append(
                    f"| {l.ref} | {l.designation[:60]} | {num(l.pu_agent)} | "
                    f"{num(l.pu_offre)} | {num(l.ecart)} | {l.nature} | {l.commentaire} |")
        lignes.append("")

    lignes += ["## Ce que cette analyse ne fait pas", "",
               "- Elle ne désigne pas une entreprise : le choix intègre la technique, les "
               "références, le planning et le risque, que l'agent ne voit pas.",
               "- Elle ne corrige pas les offres : une ligne manquante reste manquante, "
               "elle est signalée.",
               "- Elle compare des prix de vente rendus : les écarts de décomposition "
               "(main-d'œuvre, fournitures) ne sont pas analysés.", ""]
    chemin.write_text("\n".join(lignes), encoding="utf-8")
