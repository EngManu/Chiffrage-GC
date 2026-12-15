"""Analyse documentaire : incoherences des pieces et ecarts avec la DPGF fournie.

Deux objets, deux usages :
  * `Constat`  : une incoherence localisee sur une piece (CCTP, plans, DPGF, croise) avec
                 la gravite et l'action attendue — c'est le rapport d'analyse demande a
                 chaque execution ;
  * `LigneDiff`: la comparaison ligne a ligne entre la DPGF fournie par le maitre
                 d'ouvrage et la DPGF produite : lignes ajoutees par l'agent (a
                 surligner), lignes non couvertes, quantites ou unites divergentes.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .core import ArticleDPGF, num, pct
from .pipeline import Resultat

# code de controle -> (piece concernee, action attendue)
LOCALISATION = {
    "C01": ("Croisé CCTP / DPGF", "ajouter la ligne manquante à la DPGF ou justifier son absence"),
    "C02": ("DPGF fournie", "vérifier si la ligne relève d'un autre lot ou d'un oubli de CCTP"),
    "C03": ("Chiffrage", "vérifier quantités, prix et oublis du lot"),
    "C04": ("Chiffrage", "vérifier le métré des lots techniques"),
    "C05": ("Chiffrage", "aucune ligne chiffrée : dossier incomplet"),
    "C06": ("CCTP", "faire préciser le dimensionnement par le maître d'œuvre"),
    "C07": ("Croisé lots", "vérifier l'interface entre lots (qui fournit, qui pose)"),
    "C08": ("Prix", "obtenir un devis ou une ligne de bibliothèque sourcée"),
    "C09": ("Prix", "figer un prix unitaire d'entreprise"),
    "C10": ("CCTP", "quantité non mesurable en l'état : demander la précision au maître d'œuvre"),
    "C11": ("CCTP", "unité de mesurage absente : faire préciser"),
    "C12": ("CCTP", "clause d'exclusion : vérifier qu'elle est bien hors offre"),
    "C13": ("Plans", "élément présent sur les plans mais absent du CCTP : trou de chiffrage"),
    "C14": ("Prix", "rapprochement incertain : vérifier l'ouvrage de référence"),
    "C15": ("Croisé CCTP", "risque de double compte entre deux lots"),
    "C16": ("Chiffrage", "ratio hors fourchette de référence"),
    "C17": ("CCTP / plans", "écart entre pièces : faire trancher par le maître d'œuvre"),
}


@dataclass
class Constat:
    piece: str
    code: str
    gravite: str
    constat: str
    detail: str = ""
    action: str = ""

    @property
    def ordre(self) -> int:
        return {"bloquant": 0, "majeur": 1, "mineur": 2, "information": 3}.get(self.gravite, 4)


@dataclass
class LigneDiff:
    ref_cctp: str
    designation: str
    unite: str
    nature: str              # ajoutee | non_couverte | quantite | unite | conforme | ajoutee_variante
    quantite_fournie: float | None = None
    quantite_agent: float | None = None
    ecart: float | None = None
    ecart_pct: float | None = None
    montant: float | None = None
    commentaire: str = ""


@dataclass
class Analyse:
    pieces: list = field(default_factory=list)
    constats: list[Constat] = field(default_factory=list)
    diff: list[LigneDiff] = field(default_factory=list)
    variantes: list = field(default_factory=list)
    avertissements: list[str] = field(default_factory=list)

    def par_gravite(self, gravite: str) -> list[Constat]:
        return [c for c in self.constats if c.gravite == gravite]

    @property
    def ajouts(self) -> list[LigneDiff]:
        return [d for d in self.diff if d.nature == "ajoutee"]

    @property
    def non_couvertes(self) -> list[LigneDiff]:
        return [d for d in self.diff if d.nature == "non_couverte"]

    def stats(self) -> dict:
        return {
            "pieces": len(self.pieces),
            "constats": len(self.constats),
            "bloquants": len(self.par_gravite("bloquant")),
            "majeurs": len(self.par_gravite("majeur")),
            "mineurs": len(self.par_gravite("mineur")),
            "informations": len(self.par_gravite("information")),
            "lignes_ajoutees": len(self.ajouts),
            "lignes_non_couvertes": len(self.non_couvertes),
            "lignes_ecart_quantite": len([d for d in self.diff if d.nature == "quantite"]),
        }


# --------------------------------------------------------------------------- #
# Comparaison DPGF fournie / DPGF produite
# --------------------------------------------------------------------------- #
def _cle(ref: str) -> str:
    return str(ref).strip().upper().replace(" ", "")


def comparer_dpgf(resultat: Resultat, fourni: list[ArticleDPGF]) -> list[LigneDiff]:
    """Diff ligne a ligne. Les lignes ajoutees par l'agent sont celles a surligner."""
    if not fourni:
        return []
    par_ref_fourni = {_cle(a.ref_cctp): a for a in fourni}
    par_ref_agent = {_cle(o.ref_cctp): o for o in resultat.ouvrages}

    diff: list[LigneDiff] = []
    for cle, o in par_ref_agent.items():
        f = par_ref_fourni.get(cle)
        if f is None:
            diff.append(LigneDiff(
                ref_cctp=o.ref_cctp, designation=o.designation, unite=o.unite,
                nature="ajoutee", quantite_agent=o.quantite, montant=o.montant,
                commentaire="article du CCTP absent de la DPGF fournie : ligne inseree par l'agent",
            ))
            continue
        if f.unite and o.unite and f.unite != o.unite:
            diff.append(LigneDiff(
                ref_cctp=o.ref_cctp, designation=o.designation, unite=o.unite,
                nature="unite", quantite_fournie=f.quantite, quantite_agent=o.quantite,
                montant=o.montant,
                commentaire=f"unité DPGF fournie « {f.unite} » / unité agent « {o.unite} »",
            ))
            continue
        if f.quantite is not None and o.quantite is not None:
            ecart = round(o.quantite - f.quantite, 4)
            seuil = max(0.02, 0.005 * abs(f.quantite))
            if abs(ecart) > seuil:
                diff.append(LigneDiff(
                    ref_cctp=o.ref_cctp, designation=o.designation, unite=o.unite,
                    nature="quantite", quantite_fournie=f.quantite,
                    quantite_agent=o.quantite, ecart=ecart,
                    ecart_pct=round(100 * ecart / f.quantite, 2) if f.quantite else None,
                    montant=o.montant,
                    commentaire="quantite recalculee depuis les relev\u00e9s de plans",
                ))
                continue
        diff.append(LigneDiff(
            ref_cctp=o.ref_cctp, designation=o.designation, unite=o.unite, nature="conforme",
            quantite_fournie=f.quantite, quantite_agent=o.quantite, montant=o.montant,
            commentaire="quantite identique" if f.quantite is not None else "DPGF fournie non quantifiee",
        ))
    for cle, f in par_ref_fourni.items():
        if cle not in par_ref_agent:
            diff.append(LigneDiff(
                ref_cctp=f.ref_cctp, designation=f.designation, unite=f.unite,
                nature="non_couverte", quantite_fournie=f.quantite,
                commentaire="ligne de la DPGF fournie sans article correspondant au CCTP",
            ))
    return diff


# --------------------------------------------------------------------------- #
# Analyse complete
# --------------------------------------------------------------------------- #
def analyser(resultat: Resultat, pieces: list | None = None,
             dpgf_fourni: list[ArticleDPGF] | None = None,
             avertissements: list[str] | None = None,
             variantes: list | None = None) -> Analyse:
    analyse = Analyse(pieces=list(pieces or []), avertissements=list(avertissements or []),
                      variantes=list(variantes or []))
    constats: list[Constat] = []

    # 1. constats issus des controles automatiques
    for alerte in resultat.alertes:
        piece, action = LOCALISATION.get(alerte.code, ("Chiffrage", "a arbitrer"))
        constats.append(Constat(piece=piece, code=alerte.code, gravite=alerte.gravite,
                                constat=alerte.message, detail=alerte.detail, action=action))

    # 2. lisibilite des pieces fournies
    for p in analyse.pieces:
        if p.avertissement:
            gravite = "bloquant" if (p.type == "cctp" and not p.lisible) else "majeur"
            if p.type == "plans":
                gravite = "information"
            constats.append(Constat(piece=p.nom, code="C21", gravite=gravite,
                                    constat=p.avertissement,
                                    detail=f"{p.octets / 1024:.0f} Ko"
                                           + (f", {p.pages} pages" if p.pages else ""),
                                    action="compléter la pièce ou fournir un format lisible"))
        elif not p.lisible and p.type not in {"plans", "inconnu"}:
            constats.append(Constat(piece=p.nom, code="C21", gravite="mineur",
                                    constat="pièce reçue mais non exploitée par l'agent",
                                    action="vérifier le format"))

    # 3. mode preparation : pas de quantitatif fourni
    if not any(o.quantite is not None for o in resultat.ouvrages):
        constats.append(Constat(
            piece="Plans", code="C22", gravite="majeur",
            constat="aucun quantitatif exploitable : les plans ne sont pas métrés automatiquement",
            detail=("l'agent a préparé la DPGF (décomposition, prix sources, feuille Métré vide) ; "
                    "les quantités sont à saisir dans la feuille Métré, tout se recalcule"),
            action="fournir plans_releves.csv ou saisir les dimensions dans la feuille Métré"))

    if resultat.projet.surface_plancher_totale <= 0:
        constats.append(Constat(
            piece="Projet", code="C23", gravite="mineur",
            constat="surface de plancher non fournie : ratio €/m² indisponible",
            action="renseigner la surface dans la feuille Notice"))

    # 4. comparaison avec la DPGF fournie
    analyse.diff = comparer_dpgf(resultat, dpgf_fourni or [])
    for ligne in analyse.diff:
        if ligne.nature == "ajoutee":
            constats.append(Constat(
                piece="DPGF fournie", code="C24", gravite="information",
                constat=f"ligne absente de la DPGF fournie, insérée par l'agent : "
                        f"{ligne.ref_cctp} {ligne.designation}",
                detail=f"{num(ligne.quantite_agent)} {ligne.unite} — {num(ligne.montant)} € hors taxes",
                action="valider l'insertion dans la DPGF avant remise"))
        elif ligne.nature == "quantite":
            constats.append(Constat(
                piece="DPGF fournie", code="C25", gravite="majeur",
                constat=f"quantité divergente sur {ligne.ref_cctp} : DPGF "
                        f"{num(ligne.quantite_fournie)} {ligne.unite} / métré agent "
                        f"{num(ligne.quantite_agent)} {ligne.unite}",
                detail=f"écart {num(ligne.ecart)} {ligne.unite} ({pct(ligne.ecart_pct)})",
                action="trancher entre la quantité du dossier et le métré"))
        elif ligne.nature == "unite":
            constats.append(Constat(
                piece="DPGF fournie", code="C26", gravite="majeur",
                constat=f"unité divergente sur {ligne.ref_cctp}", detail=ligne.commentaire,
                action="aligner l'unité de mesurage avant comparaison des prix"))
        elif ligne.nature == "non_couverte":
            constats.append(Constat(
                piece="DPGF fournie", code="C27", gravite="majeur",
                constat=f"ligne de la DPGF fournie non couverte par le CCTP : "
                        f"{ligne.ref_cctp} {ligne.designation}",
                action="vérifier si la ligne relève d'un autre lot ou d'un oubli de CCTP"))

    if dpgf_fourni and any(a.prix_unitaire for a in dpgf_fourni):
        constats.append(Constat(
            piece="DPGF fournie", code="C28", gravite="information",
            constat="la DPGF fournie contient déjà des prix unitaires",
            detail="les prix de l'agent ne les remplacent pas : ils sont proposés en regard, "
                   "la comparaison est laissee a l'economiste",
            action="aucune"))

    analyse.constats = sorted(constats, key=lambda c: (c.ordre, c.piece, c.code))
    return analyse


# --------------------------------------------------------------------------- #
# Rapport ecrit
# --------------------------------------------------------------------------- #
def ecrire_rapport_analyse(chemin: Path, analyse: Analyse, resultat: Resultat) -> None:
    """Rapport d'analyse documentaire, en markdown : il accompagne chaque execution."""
    s = analyse.stats()
    p = resultat.projet
    lignes = [
        f"# Analyse documentaire — {p.nom}",
        "",
        f"Phase **{p.phase}** · prix au {p.date_reference} · lecture du CCTP : "
        f"{resultat.provider} · exécution {resultat.duree_s} s",
        "",
        "Ce rapport est produit à chaque exécution. Il recense les incohérences rencontrées "
        "dans les pièces du DCE (CCTP, plans, DPGF), les pièces qui n'ont pas pu être "
        "exploitées et les écarts entre la DPGF fournie et la DPGF produite. Chaque point "
        "est **localisé** sur une pièce, **qualifié** (bloquant / majeur / mineur / "
        "information) et suivi de **l'action attendue**.",
        "",
        "## 1. Synthèse",
        "",
        "| Indicateur | Valeur |",
        "| :-- | --: |",
        f"| Pièces reçues | {s['pieces']} |",
        f"| Points d'analyse | {s['constats']} |",
        f"| dont bloquants | {s['bloquants']} |",
        f"| dont majeurs | {s['majeurs']} |",
        f"| dont mineurs | {s['mineurs']} |",
        f"| dont informations | {s['informations']} |",
        f"| Lignes insérées dans la DPGF (absentes de la DPGF fournie) | {s['lignes_ajoutees']} |",
        f"| Lignes de la DPGF fournie non couvertes | {s['lignes_non_couvertes']} |",
        f"| Lignes de quantité divergente | {s['lignes_ecart_quantite']} |",
        "",
    ]

    lignes += ["## 2. Pièces du dossier et ce que l'agent en a tiré", "",
               "| Pièce | Type | Volume | Exploitée | Extrait lu / motif de non-exploitation |",
               "| :-- | :-- | --: | :-- | :-- |"]
    for piece in analyse.pieces:
        volume = f"{piece.octets / 1024:.0f} Ko" + (f", {piece.pages} p." if piece.pages else "")
        lu = (piece.extrait or piece.avertissement or "")[:120].replace("|", "/").replace("\n", " ")
        lignes.append(f"| {piece.nom} | {piece.type} | {volume} | "
                      f"{'oui' if piece.lisible else 'non'} | {lu} |")

    lignes += ["", "## 3. Incohérences, par pièce", ""]
    piece_courante = None
    for c in analyse.constats:
        if c.piece != piece_courante:
            piece_courante = c.piece
            lignes += ["", f"### {piece_courante}", ""]
        lignes.append(f"- **{c.gravite.upper()} · {c.code}** — {c.constat}")
        if c.detail and c.detail != c.action:
            lignes.append(f"  - {c.detail}")
        if c.action:
            lignes.append(f"  - *Action attendue :* {c.action}")
    if not analyse.constats:
        lignes += ["Aucune incohérence détectée entre les pièces fournies.", ""]

    if analyse.diff:
        lignes += ["", "## 4. DPGF fournie → DPGF produite", "",
                   "| Réf. | Désignation | Nature | Qté fournie | Qté agent | Écart | Montant | Commentaire |",
                   "| :-- | :-- | :-- | --: | --: | --: | --: | :-- |"]
        for d in analyse.diff:
            libelle = {"ajoutee": "**ligne insérée**", "non_couverte": "non couverte",
                       "quantite": "quantité divergente", "unite": "unité divergente",
                       "conforme": "conforme"}.get(d.nature, d.nature)
            ecart = f"{d.ecart:+.2f}" if d.ecart is not None else ""
            lignes.append(
                f"| {d.ref_cctp} | {d.designation[:60]} | {libelle} | "
                f"{num(d.quantite_fournie)} | {num(d.quantite_agent)} | {ecart} | "
                f"{num(d.montant)} | {d.commentaire[:80]} |")
        lignes += ["", "Les lignes « **ligne insérée** » sont surlignées en vert dans le "
                       "classeur (feuille DPGF, colonne « Origine de la ligne ») et dans la "
                       "feuille Analyse. Les lignes non couvertes sont surlignées en rouge."]
    else:
        lignes += ["", "## 4. DPGF fournie → DPGF produite", "",
                   "Aucune DPGF n'a été fournie avec le dossier : il n'y a pas de "
                   "comparaison possible, donc pas de ligne insérée à signaler. La DPGF "
                   "produite fait foi, et les quantités restent tracées dans la feuille Métré."]

    if analyse.variantes:
        lignes += ["", "## 5. Variantes présentées", "",
                   "| Variante | Lignes modifiées | Total HT | Écart / base | Écart % |",
                   "| :-- | --: | --: | --: | --: |"]
        for v in analyse.variantes:
            lignes.append(f"| {v.libelle} | {len(v.lignes_modifiees)} | {num(v.total_ht)} | "
                          f"{num(v.ecart_ht)} | {pct(v.ecart_pct)} |")

    lignes += ["", "## 6. Ce que l'agent ne fait pas", "",
               "- il n'invente ni quantité ni prix : une ligne non mesurable ou sans prix "
               "source reste « à valider » et sort du total ;",
               "- il ne tranche pas les incohérences : il les localise, les chiffre et "
               "propose l'action ;",
               "- il ne lit pas les plans comme un métreur : les quantités viennent du "
               "quantitatif fourni ou de la saisie dans la feuille Métré ;",
               "- il ne fixe pas le prix de vente : frais généraux et marge sont des "
               "hypothèses d'entreprise, validées par l'économiste.", ""]
    chemin.write_text("\n".join(lignes), encoding="utf-8")
