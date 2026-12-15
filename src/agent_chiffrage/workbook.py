"""Classeur de chiffrage relie par formules.

Structure du classeur produit :

  Notice        parametres (FG, marge, TVA, surface, incertitude, seuil) + mode d'emploi
  DPGF          quantite (SUMIFS vers Metre), P.U. (INDEX/MATCH vers Ressources),
                P.U. vente, montant, statut : tout est formule
  Metre         un bloc par element : descriptif, dimensions, deduction, formule de
                calcul, coefficient de perte, commentaire sur les cas particuliers
  Ressources    debourse sec = fournitures + main d'oeuvre + materiel, avec une
                colonne de saisie pour valider ou modifier le prix unitaire
  Synthese      montants par lot (SUMIF), parts, ratio, incertitude de phase
  Controles     resultat des controles C01 a C28
  Offres        comparaison des offres recues a la DPGF de l'agent (v0.6)
  Echeancier    repartition mensuelle du montant, source explicite (v0.6)
  Hypotheses    hypotheses de metre et de prix
  Points a valider

Regle : toute cellule qui resulte d'une operation contient une formule. Le classeur
est ecrit deux fois : une version « formules » (de travail) et une version
« valeurs » (lecture, archivage, apercu).
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.workbook.defined_name import DefinedName

from .core import num
from .pipeline import Resultat

BLEU = "1F3864"
BLEU_CLAIR = "DCE6F1"
GRIS = "EDEDED"
VERT = "E6F4EA"
JAUNE = "FFF4D6"
ROUGE = "FDE8E8"
VERT_AJOUT = "D8F0DC"

FILL_ENTETE = PatternFill("solid", fgColor=BLEU)
FILL_TITRE = PatternFill("solid", fgColor=BLEU_CLAIR)
FILL_TOTAL = PatternFill("solid", fgColor=GRIS)
FILL_SAISIE = PatternFill("solid", fgColor="FFF9E6")
POLICE_ENTETE = Font(bold=True, color="FFFFFF", size=9)
POLICE_PETITE = Font(size=9)
FIN = Side(style="thin", color="BFBFBF")
BORD = Border(left=FIN, right=FIN, top=FIN, bottom=FIN)
FMT_QTE = '#,##0.00'
FMT_EUR = '#,##0.00'
FMT_MONTANT = '#,##0'
FMT_PCT = '0.0%'
FMT_POURCENT = '0.0" %"'


class Rédacteur:
    """Ecrit soit une formule, soit la valeur calculee selon le mode demande."""

    def __init__(self, formules: bool = True) -> None:
        self.formules = formules

    def cellule(self, ws, ligne: int, colonne: int, formule: str | None, valeur=None):
        c = ws.cell(row=ligne, column=colonne)
        if self.formules and formule:
            c.value = formule
        elif valeur is not None:
            c.value = valeur
        c.font = POLICE_PETITE
        c.border = BORD
        return c


def libelle_lot(lot: str) -> str:
    """Le code de lot est ecrit « LOT 02 » : une chaine purement numerique serait
    interpretee comme un nombre par certains moteurs de calcul (et par Excel dans
    les criteres SUMIF), ce qui casse silencieusement les liaisons."""
    return f"LOT {lot}"


def _largeurs(ws, largeurs: list[int]) -> None:
    for i, largeur in enumerate(largeurs, start=1):
        ws.column_dimensions[get_column_letter(i)].width = largeur


def _entete(ws, ligne: int, colonnes: list[str], hauteur: int = 30) -> None:
    for j, titre in enumerate(colonnes, start=1):
        c = ws.cell(row=ligne, column=j, value=titre)
        c.font = POLICE_ENTETE
        c.fill = FILL_ENTETE
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = BORD
    ws.row_dimensions[ligne].height = hauteur


def _titre(ws, ligne: int, texte: str, n_colonnes: int, taille: int = 14,
           couleur: str = BLEU) -> None:
    ws.merge_cells(start_row=ligne, start_column=1, end_row=ligne, end_column=n_colonnes)
    c = ws.cell(row=ligne, column=1, value=texte)
    c.font = Font(bold=True, size=taille, color=couleur)


def _sous_titre(ws, ligne: int, texte: str, n_colonnes: int) -> None:
    ws.merge_cells(start_row=ligne, start_column=1, end_row=ligne, end_column=n_colonnes)
    c = ws.cell(row=ligne, column=1, value=texte)
    c.font = Font(size=9, italic=True, color="595959")


# --------------------------------------------------------------------------- #
# Notice : parametres nommes
# --------------------------------------------------------------------------- #
def feuille_notice(ws, resultat: Resultat, red: Rédacteur) -> dict[str, str]:
    """Ecrit la notice et renvoie les references des cellules nommees."""
    p = resultat.projet
    _titre(ws, 1, "NOTICE — paramètres et mode d'emploi du classeur", 4)
    _sous_titre(ws, 2, f"{p.nom} | code {p.code} | phase {p.phase} | prix au "
                       f"{p.date_reference}", 4)

    lignes_param = [
        ("Frais généraux (FG)", p.coefficients.get("frais_generaux_pct", 0.0), "FG", FMT_POURCENT),
        ("Marge", p.coefficients.get("marge_pct", 0.0), "MARGE", FMT_POURCENT),
        ("TVA", p.coefficients.get("tva_pct", 20.0), "TVA", FMT_POURCENT),
        ("Surface de plancher (m²)", p.surface_plancher_totale, "SURFACE", FMT_MONTANT),
        ("Incertitude de phase", p.incertitude_pct, "INCERT", FMT_POURCENT),
        ("Seuil de confiance de validation", p.hypotheses.get("seuil_confiance_validation", 0.75), "SEUIL", '0.00'),
    ]
    ligne = 4
    _entete(ws, ligne, ["Paramètre", "Valeur", "Cellule nommée", "Commentaire"])
    refs: dict[str, str] = {}
    commentaires = {
        "FG": "hypothèse d'entreprise — modifiable ici, répercuté sur toute la DPGF",
        "MARGE": "hypothèse d'entreprise — le prix de vente final n'est jamais figé par l'agent",
        "TVA": "affichage TTC à titre indicatif",
        "SURFACE": "base du ratio €/m² de la synthèse",
        "INCERT": "barème : APS 15 %, APD 10 %, DCE 5 %",
        "SEUIL": "en dessous, la ligne sort « à vérifier »",
    }
    for libelle, valeur, nom, fmt in lignes_param:
        ligne += 1
        ws.cell(row=ligne, column=1, value=libelle).font = POLICE_PETITE
        c = ws.cell(row=ligne, column=2, value=valeur)
        c.number_format = fmt
        c.font = Font(bold=True, size=10)
        c.fill = FILL_SAISIE
        ws.cell(row=ligne, column=3, value=nom).font = Font(size=9, italic=True, color="8A97A5")
        ws.cell(row=ligne, column=4, value=commentaires[nom]).font = POLICE_PETITE
        for j in range(1, 5):
            ws.cell(row=ligne, column=j).border = BORD
        refs[nom] = f"Notice!$B${ligne}"

    # resultats calcules
    ligne += 2
    _titre(ws, ligne, "Résultats calculés par le classeur", 4, taille=11)
    resultats = [
        ("Total HT des lignes chiffrées", "=Synthese!$C$4", FMT_MONTANT,
         resultat.totaux["total_ht"]),
        ("Total HT minoré (incertitude de phase)", "=Synthese!$C$5", FMT_MONTANT,
         resultat.totaux["total_ht"] * (1 - resultat.projet.incertitude_pct / 100)),
        ("Total HT majoré (incertitude de phase)", "=Synthese!$C$6", FMT_MONTANT,
         resultat.totaux["total_ht"] * (1 + resultat.projet.incertitude_pct / 100)),
        ("TVA", "=Synthese!$C$7", FMT_MONTANT,
         resultat.totaux["total_ht"] * resultat.projet.coefficients.get("tva_pct", 20) / 100),
        ("Total TTC", "=Synthese!$C$8", FMT_MONTANT,
         resultat.totaux["total_ht"] * (1 + resultat.projet.coefficients.get("tva_pct", 20) / 100)),
        ("Ratio €/m² de plancher", "=Synthese!$C$9", FMT_MONTANT, round(resultat.prix_m2 or 0, 0)),
        ("Lignes non chiffrées (à valider)", "=Synthese!$C$10", "0",
         resultat.totaux["nb_lignes_non_chiffrees"]),
    ]
    for libelle, formule, fmt, valeur in resultats:
        ligne += 1
        ws.cell(row=ligne, column=1, value=libelle).font = POLICE_PETITE
        c = red.cellule(ws, ligne, 2, formule, valeur)
        c.number_format = fmt
        c.font = Font(bold=True, size=10)

    # mode d'emploi
    ligne += 2
    _titre(ws, ligne, "Mode d'emploi", 4, taille=11)
    mode = [
        "1. Modifier un prix unitaire : feuille « Ressources », colonne « Prix unitaire saisi » "
        "(H). Laisser vide pour utiliser le déboursé sec calculé (fournitures + main d'œuvre + matériel).",
        "2. Modifier une quantité : feuille « Métré », colonnes Nb / Longueur / Largeur / Hauteur / "
        "Surface relevée / Déduction / Coef. perte. La quantité retenue et la DPGF se recalculent.",
        "3. Comprendre une quantité : chaque ligne de la feuille « Métré » porte son descriptif, "
        "sa formule de calcul et, en commentaire, la règle de mesurage ou le cas particulier.",
        "4. Vérifier une ligne de DPGF : colonne « Code ressource » → feuille « Ressources » ; "
        "colonne « Règle de métré » → feuille « Métré ».",
        "5. Les paramètres FG, marge, TVA, surface, incertitude et seuil sont en haut de cette "
        "feuille : tout le classeur en dépend.",
        "6. Aucun prix n'est inventé : une ligne sans prix source sort en « à valider » et n'entre "
        "pas dans le total.",
    ]
    for texte in mode:
        ligne += 1
        ws.merge_cells(start_row=ligne, start_column=1, end_row=ligne, end_column=4)
        c = ws.cell(row=ligne, column=1, value=texte)
        c.font = POLICE_PETITE
        c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.row_dimensions[ligne].height = 28

    ligne += 2
    _titre(ws, ligne, "Garde-fous appliqués", 4, taille=11)
    for texte in [
        "Aucun prix sans source : chaque P.U. renvoie à une ligne de bibliothèque ou à un devis daté.",
        "Aucune quantité inventée : une quantité non métréable sort en « à valider ».",
        "Le prix de vente final n'est jamais décidé par l'agent : FG et marge sont des hypothèses.",
        "Traçabilité inverse : chaque quantité renvoie à l'élément de plan qui la produit.",
        "Incertitude de phase affichée sur tous les livrables.",
    ]:
        ligne += 1
        c = ws.cell(row=ligne, column=1, value="• " + texte)
        c.font = POLICE_PETITE
        ws.merge_cells(start_row=ligne, start_column=1, end_row=ligne, end_column=4)

    _largeurs(ws, [42, 16, 18, 78])
    return refs


# --------------------------------------------------------------------------- #
# Metre
# --------------------------------------------------------------------------- #
COLONNES_METRE = ["Lot", "Réf. DPGF", "Élément source", "Descriptif de l'élément",
                  "Nb", "Longueur (m)", "Largeur (m)", "Hauteur (m)",
                  "Surface relevée (m²)", "Déduction", "Quantité brute",
                  "Coef. perte %", "Quantité retenue", "Unité", "Origine",
                  "Commentaire / cas particulier"]


def _formule_brute(ligne: int, nature: str, a_surface: bool, a_hauteur: bool,
                   a_largeur: bool) -> str:
    if nature == "forfait":
        return "=1"
    if nature in {"compte", "projet"}:
        return f"=E{ligne}"
    if nature == "lineaire":
        return f"=ROUND(E{ligne}*F{ligne},2)"
    if a_surface:
        return f"=ROUND(E{ligne}*I{ligne}-J{ligne},2)"
    if a_hauteur:
        return f"=ROUND(E{ligne}*F{ligne}*H{ligne}-J{ligne},2)"
    return f"=ROUND(E{ligne}*F{ligne}*G{ligne}-J{ligne},2)"


def feuille_metre(ws, resultat: Resultat, red: Rédacteur) -> dict[str, int]:
    """Detail du metre : une ligne par element, formules de calcul comprises."""
    _titre(ws, 1, "MÉTRÉ — détail par élément, descriptif et cas particuliers", len(COLONNES_METRE))
    _sous_titre(ws, 2, "Chaque quantité de la DPGF est la somme (SUMIFS) des lignes de cette "
                       "feuille. Modifier une dimension recalcule la DPGF.", len(COLONNES_METRE))
    entete = 4
    _entete(ws, entete, COLONNES_METRE, hauteur=42)
    ligne = entete
    for o in resultat.ouvrages:
        for detail in o.detail_metre:
            ligne += 1
            a_surface = detail.surface > 0
            a_hauteur = detail.hauteur > 0
            a_largeur = detail.largeur > 0
            red.cellule(ws, ligne, 1, None, libelle_lot(o.lot))
            red.cellule(ws, ligne, 2, None, o.ref_cctp)
            red.cellule(ws, ligne, 3, None, detail.element_id)
            red.cellule(ws, ligne, 4, None, detail.designation)
            red.cellule(ws, ligne, 5, None, detail.nb)
            red.cellule(ws, ligne, 6, None, round(detail.longueur, 4) or None)
            red.cellule(ws, ligne, 7, None, round(detail.largeur, 4) or None)
            red.cellule(ws, ligne, 8, None, round(detail.hauteur, 4) or None)
            red.cellule(ws, ligne, 9, None, round(detail.surface, 4) or None)
            red.cellule(ws, ligne, 10, None, round(detail.deduction, 4) or None)
            c = red.cellule(ws, ligne, 11,
                            _formule_brute(ligne, detail.nature, a_surface, a_hauteur, a_largeur),
                            round(detail.quantite() / (1 + detail.perte_pct / 100), 2))
            c.number_format = FMT_QTE
            c = red.cellule(ws, ligne, 12, None, detail.perte_pct / 100 if detail.perte_pct else 0)
            c.number_format = '0.0%'
            c.fill = FILL_SAISIE
            c = red.cellule(ws, ligne, 13, f"=ROUND(K{ligne}*(1+L{ligne}),2)", round(detail.quantite(), 2))
            c.number_format = FMT_QTE
            c.font = Font(size=9, bold=True)
            red.cellule(ws, ligne, 14, None, o.unite)
            red.cellule(ws, ligne, 15, None, o.origine_quantite)
            c = red.cellule(ws, ligne, 16, None, detail.commentaire or "")
            c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = ws.cell(row=entete + 1, column=5)
    ws.auto_filter.ref = f"A{entete}:{get_column_letter(len(COLONNES_METRE))}{ligne}"
    _largeurs(ws, [6, 10, 20, 38, 7, 11, 10, 10, 12, 11, 12, 10, 13, 7, 11, 62])
    return {"premiere": entete + 1, "derniere": ligne}


# --------------------------------------------------------------------------- #
# Ressources
# --------------------------------------------------------------------------- #
COLONNES_RESSOURCES = ["Code", "Désignation de l'ouvrage de référence", "Unité",
                       "Fournitures (€)", "Main d'œuvre (€)", "Matériel (€)",
                       "Déboursé sec calculé", "Prix unitaire saisi (facultatif)",
                       "Déboursé sec retenu", "Source du prix", "Date",
                       "Utilisé par (nb de lignes DPGF)", "Commentaire"]


def feuille_ressources(ws, resultat: Resultat, red: Rédacteur, bornes: dict) -> dict:
    """Bibliotheque de prix : le debourse sec est recalcule, et une colonne de saisie
    permet de valider ou de modifier chaque prix unitaire."""
    from .ingest import charger_bibliotheque

    biblio = charger_bibliotheque(resultat.chemin_biblio)
    d1, d2 = bornes["dpgf"]

    _titre(ws, 1, "RESSOURCES — bibliothèque de prix et validation des prix unitaires",
           len(COLONNES_RESSOURCES))
    _sous_titre(ws, 2, "Déboursé sec = fournitures + main d'œuvre + matériel. Saisir un prix en "
                       "colonne H pour le substituer : la DPGF se recalcule immédiatement.",
               len(COLONNES_RESSOURCES))
    entete = 4
    _entete(ws, entete, COLONNES_RESSOURCES, hauteur=42)
    ligne = entete
    for item in biblio:
        ligne += 1
        red.cellule(ws, ligne, 1, None, item["code_ouvrage"])
        red.cellule(ws, ligne, 2, None, item["designation"])
        red.cellule(ws, ligne, 3, None, item.get("unite", ""))
        for col, champ in ((4, "fournitures_eur"), (5, "main_oeuvre_eur"), (6, "materiel_eur")):
            c = red.cellule(ws, ligne, col, None, item.get(champ))
            c.number_format = FMT_EUR
        ds = ((item.get("fournitures_eur") or 0) + (item.get("main_oeuvre_eur") or 0)
              + (item.get("materiel_eur") or 0))
        c = red.cellule(ws, ligne, 7,
                        f'=IF(COUNT(D{ligne}:F{ligne})=0,"",ROUND(D{ligne}+E{ligne}+F{ligne},2))', ds)
        c.number_format = FMT_EUR
        c = red.cellule(ws, ligne, 8, None, None)
        c.fill = FILL_SAISIE
        c.number_format = FMT_EUR
        c = red.cellule(ws, ligne, 9, f'=IF(H{ligne}<>"",H{ligne},IF(G{ligne}="","",G{ligne}))', None)
        c.number_format = FMT_EUR
        c.font = Font(size=9, bold=True)
        red.cellule(ws, ligne, 10, None, item.get("source") or "")
        red.cellule(ws, ligne, 11, None, item.get("date_maj") or "")
        c = red.cellule(ws, ligne, 12, f"=COUNTIF(DPGF!$G${d1}:$G${d2},A{ligne})", None)
        c.alignment = Alignment(horizontal="center")
        c.number_format = "0"
        red.cellule(ws, ligne, 13, None, "")
    ws.freeze_panes = ws.cell(row=entete + 1, column=2)
    ws.auto_filter.ref = f"A{entete}:{get_column_letter(len(COLONNES_RESSOURCES))}{ligne}"
    _largeurs(ws, [10, 46, 7, 14, 14, 12, 16, 17, 16, 46, 11, 12, 24])
    return {"premiere": entete + 1, "derniere": ligne}


# --------------------------------------------------------------------------- #
# DPGF
# --------------------------------------------------------------------------- #
COLONNES_DPGF = ["Lot", "Réf. CCTP", "Désignation", "Unité", "Quantité",
                 "Métreur (règle : voir Metre)", "Code ressource", "P.U. déboursé sec",
                 "P.U. vente proposé", "Montant HT", "Statut", "Confiance", "Source du prix",
                 "Origine de la ligne"]


def _plan_dpgf(ouvrages) -> dict:
    """Prevoit la disposition des lignes : une ligne par ouvrage et un sous-total par lot.
    Les bornes servent aux formules (pas de reference de colonne entiere)."""
    entete = 4
    ligne = entete
    lignes: list[tuple[int, object]] = []
    sous_totaux: list[dict] = []
    lot_courant, debut = None, None
    for o in ouvrages:
        if lot_courant is not None and o.lot != lot_courant:
            sous_totaux.append({"ligne": ligne + 1, "lot": lot_courant,
                                "premiere": debut, "derniere": ligne})
            ligne += 1
            debut = None
        if debut is None:
            lot_courant, debut = o.lot, ligne + 1
        ligne += 1
        lignes.append((ligne, o))
    if debut is not None:
        sous_totaux.append({"ligne": ligne + 1, "lot": lot_courant,
                            "premiere": debut, "derniere": ligne})
        ligne += 1
    total_row = ligne + 2
    return {"entete": entete, "lignes": lignes, "sous_totaux": sous_totaux,
            "premiere": entete + 1, "derniere": ligne, "total_row": total_row}


def _origines(analyse) -> dict[str, tuple[str, str]]:
    """ref -> (libelle d'origine, couleur de fond)."""
    if analyse is None or not getattr(analyse, "diff", None):
        return {}
    sortie: dict[str, tuple[str, str]] = {}
    for d in analyse.diff:
        if d.nature == "ajoutee":
            sortie[str(d.ref_cctp).upper()] = ("AJOUT agent (absente de la DPGF fournie)", VERT_AJOUT)
        elif d.nature == "quantite":
            sortie[str(d.ref_cctp).upper()] = ("quantite recalculee", JAUNE)
        elif d.nature == "non_couverte":
            sortie[str(d.ref_cctp).upper()] = ("hors CCTP (DPGF fournie seulement)", ROUGE)
    return sortie


def feuille_dpgf(ws, resultat: Resultat, red: Rédacteur, plan: dict, bornes: dict,
                 analyse=None) -> dict:
    m1, m2 = bornes["metre"]
    r1, r2 = bornes["ressources"]
    _titre(ws, 1, "DPGF CHIFFRÉE — quantités liées au métré, prix liés aux ressources",
           len(COLONNES_DPGF))
    _sous_titre(ws, 2, f"{resultat.projet.nom} | phase {resultat.projet.phase} | prix au "
                       f"{resultat.projet.date_reference} | lecture du CCTP : {resultat.provider}",
               len(COLONNES_DPGF))
    entete = plan["entete"]
    _entete(ws, entete, COLONNES_DPGF, hauteur=34)
    origines = _origines(analyse)

    for ligne, o in plan["lignes"]:
        red.cellule(ws, ligne, 1, None, libelle_lot(o.lot))
        red.cellule(ws, ligne, 2, None, o.ref_cctp)
        red.cellule(ws, ligne, 3, None, o.designation)
        red.cellule(ws, ligne, 4, None, o.unite)
        c = red.cellule(ws, ligne, 5,
                        f"=SUMIFS(Metre!$M${m1}:$M${m2},Metre!$A${m1}:$A${m2},$A{ligne},"
                        f"Metre!$B${m1}:$B${m2},$B{ligne})",
                        o.quantite if o.quantite is not None else 0)
        c.number_format = FMT_QTE
        c.font = Font(size=9, bold=True)
        red.cellule(ws, ligne, 6, None, o.metreur or "")
        red.cellule(ws, ligne, 7, None, o.code_lib or "")
        c = red.cellule(ws, ligne, 8,
                        f"=IFERROR(INDEX(Ressources!$I${r1}:$I${r2},"
                        f"MATCH($G{ligne}&\"\",Ressources!$A${r1}:$A${r2},0)),\"\")",
                        o.debourse_sec)
        c.number_format = FMT_EUR
        c = red.cellule(ws, ligne, 9,
                        f'=IF($H{ligne}="","",ROUND($H{ligne}*(1+FG/100)*(1+MARGE/100),2))',
                        o.prix_vente_propose)
        c.number_format = FMT_EUR
        c = red.cellule(ws, ligne, 10,
                        f'=IF(OR($E{ligne}<=0,$I{ligne}=""),"",ROUND($E{ligne}*$I{ligne},2))',
                        o.montant)
        c.number_format = FMT_MONTANT
        statut_formule = (f'=IF($I{ligne}="","a valider",IF($E{ligne}<=0,"non metre",'
                          f'IF($L{ligne}>=SEUIL,"chiffre","chiffre - a verifier")))')
        libelle_statut = {"chiffre": "chiffre", "chiffre_a_verifier": "chiffre - a verifier",
                          "a_valider": "a valider",
                          "non_metree": "non metre"}.get(o.statut.lower(), o.statut)
        c = red.cellule(ws, ligne, 11, statut_formule, libelle_statut)
        c.alignment = Alignment(horizontal="center")
        couleur = {"chiffre": VERT, "chiffre - a verifier": JAUNE,
                   "a valider": ROUGE, "non metre": GRIS}.get(libelle_statut)
        if couleur:
            c.fill = PatternFill("solid", fgColor=couleur)
        c = red.cellule(ws, ligne, 12, None, o.confiance)
        c.number_format = "0.00"
        red.cellule(ws, ligne, 13, None, o.source_prix or "")
        origine, fond = origines.get(str(o.ref_cctp).upper(), ("ligne de la DPGF fournie", ""))
        if analyse is not None and not getattr(analyse, "diff", None):
            origine = "non comparee (aucune DPGF fournie)"
        c = red.cellule(ws, ligne, 14, None, origine)
        if fond:
            for j in range(1, len(COLONNES_DPGF) + 1):
                ws.cell(row=ligne, column=j).fill = PatternFill("solid", fgColor=fond)
            c.font = Font(size=9, bold=True)

    for st in plan["sous_totaux"]:
        ligne = st["ligne"]
        ws.merge_cells(start_row=ligne, start_column=1, end_row=ligne, end_column=9)
        c = ws.cell(row=ligne, column=1,
                    value=f"Sous-total {libelle_lot(st['lot'])} — "
                          f"{resultat.ventilation.get(st['lot'], {}).get('libelle', '')}")
        c.font = Font(bold=True, size=9)
        c.alignment = Alignment(horizontal="right")
        for j in range(1, len(COLONNES_DPGF) + 1):
            cell = ws.cell(row=ligne, column=j)
            cell.border = BORD
            cell.fill = FILL_TOTAL
        montant_lot = sum(o.montant or 0 for o in resultat.ouvrages if o.lot == st["lot"])
        c = red.cellule(ws, ligne, 10, f"=SUM(J{st['premiere']}:J{st['derniere']})",
                        round(montant_lot, 2))
        c.number_format = FMT_MONTANT
        c.font = Font(bold=True, size=9)
        c.fill = FILL_TOTAL

    total_row = plan["total_row"]
    ws.cell(row=total_row, column=3, value="TOTAL HT des lignes chiffrées").font = Font(bold=True, size=11)
    formule_total = "=" + "+".join(f"J{st['ligne']}" for st in plan["sous_totaux"]) \
        if plan["sous_totaux"] else "=0"
    c = red.cellule(ws, total_row, 10, formule_total, resultat.totaux["total_ht"])
    c.number_format = FMT_MONTANT
    c.font = Font(bold=True, size=11)
    c.fill = FILL_TOTAL

    ligne = total_row + 1
    ws.cell(row=ligne, column=3,
            value="Nombre de lignes non chiffrées (exclues du total)").font = POLICE_PETITE
    # Deux statuts excluent une ligne du total : « a valider » (sans prix) et « non metre »
    # (sans quantite). Le compteur doit les additionner, sinon il ne correspond plus au
    # nombre de lignes effectivement exclues du total.
    c = red.cellule(ws, ligne, 10,
                    f'=COUNTIF($K${plan["premiere"]}:$K${plan["derniere"]},"a valider")'
                    f'+COUNTIF($K${plan["premiere"]}:$K${plan["derniere"]},"non metre")',
                    resultat.totaux["nb_lignes_non_chiffrees"])
    c.number_format = "0"
    ws.cell(row=ligne + 1, column=3,
            value="Les lignes « à valider » ne sont pas comprises dans le total : voir la feuille "
                  "« Controles »").font = Font(size=8, italic=True, color="7F7F7F")

    ws.freeze_panes = ws.cell(row=entete + 1, column=4)
    ws.auto_filter.ref = f"A{entete}:{get_column_letter(len(COLONNES_DPGF))}{plan['derniere']}"
    _largeurs(ws, [6, 10, 52, 7, 12, 22, 10, 16, 16, 16, 18, 9, 34, 34])
    return plan


# --------------------------------------------------------------------------- #
# Synthese
# --------------------------------------------------------------------------- #
def feuille_synthese(ws, resultat: Resultat, red: Rédacteur, bornes: dict,
                     dpgf_total_row: int) -> None:
    """Indicateurs en haut (lignes 4 a 11), ventilation par lot en dessous."""
    _titre(ws, 1, "SYNTHÈSE — indicateurs du projet et ventilation par lot", 7)
    _sous_titre(ws, 2, "Montants calculés par SUMIF sur la feuille DPGF ; indicateurs "
                       "en lignes 4 à 11 (référencés par la Notice).", 7)

    p1, p2 = bornes["dpgf"]
    lignes_lot = sorted(resultat.ventilation.values(), key=lambda x: x["lot"])
    premiere = 15
    total_row = premiere + len(lignes_lot)
    part_technique = sum(v["part_pct"] for v in lignes_lot if v["famille"] == "technique") / 100
    indicateurs = [
        ("Total HT des lignes chiffrées", f"=DPGF!$J${dpgf_total_row}",
         resultat.totaux["total_ht"], FMT_MONTANT),
        ("Total HT minoré (incertitude de phase)", "=ROUND(C4*(1-INCERT/100),0)",
         resultat.totaux["total_ht"] * (1 - resultat.projet.incertitude_pct / 100), FMT_MONTANT),
        ("Total HT majoré (incertitude de phase)", "=ROUND(C4*(1+INCERT/100),0)",
         resultat.totaux["total_ht"] * (1 + resultat.projet.incertitude_pct / 100), FMT_MONTANT),
        ("TVA", "=ROUND(C4*TVA/100,0)",
         resultat.totaux["total_ht"] * resultat.projet.coefficients.get("tva_pct", 20) / 100, FMT_MONTANT),
        ("Total TTC", "=ROUND(C4+C7,0)",
         resultat.totaux["total_ht"] * (1 + resultat.projet.coefficients.get("tva_pct", 20) / 100),
         FMT_MONTANT),
        ("Ratio €/m² de plancher", "=IFERROR(ROUND(C4/SURFACE,0),0)",
         round(resultat.prix_m2 or 0, 0), FMT_MONTANT),
        ("Lignes non chiffrées (à valider ou non métrées)",
         f'=COUNTIF(DPGF!$K${p1}:$K${p2},"a valider")+COUNTIF(DPGF!$K${p1}:$K${p2},"non metre")',
         resultat.totaux["nb_lignes_non_chiffrees"], "0"),
        ("Part des lots techniques", f'=IFERROR(SUMIF($C${premiere}:$C${total_row - 1},"technique",'
                                     f'$D${premiere}:$D${total_row - 1})/$D${total_row},0)',
         part_technique, FMT_PCT),
    ]
    for i, (libelle, formule, valeur, fmt) in enumerate(indicateurs, start=4):
        c = ws.cell(row=i, column=1, value=libelle)
        c.font = Font(bold=(i == 4), size=9)
        c.border = BORD
        c = red.cellule(ws, i, 3, formule, valeur)
        c.number_format = fmt
        c.font = Font(bold=(i == 4), size=11 if i == 4 else 10)

    entete = 14
    _entete(ws, entete, ["Lot", "Libellé", "Famille", "Montant HT", "Part du total",
                         "Lignes", "dont à valider"], hauteur=32)
    ligne = entete
    for v in lignes_lot:
        ligne += 1
        red.cellule(ws, ligne, 1, None, libelle_lot(v["lot"]))
        red.cellule(ws, ligne, 2, None, v["libelle"])
        red.cellule(ws, ligne, 3, None, v["famille"])
        c = red.cellule(ws, ligne, 4,
                        f"=SUMIF(DPGF!$A${p1}:$A${p2},$A{ligne},DPGF!$J${p1}:$J${p2})",
                        round(v["montant"], 2))
        c.number_format = FMT_MONTANT
        c = red.cellule(ws, ligne, 5, f"=IFERROR(D{ligne}/$D${total_row},0)", round(v["part_pct"] / 100, 6))
        c.number_format = FMT_PCT
        c = red.cellule(ws, ligne, 6, f"=COUNTIF(DPGF!$A${p1}:$A${p2},$A{ligne})",
                        v["nb_lignes"])
        c.number_format = "0"
        c = red.cellule(ws, ligne, 7,
                        f'=COUNTIFS(DPGF!$A${p1}:$A${p2},$A{ligne},'
                        f'DPGF!$K${p1}:$K${p2},"a valider")'
                        f'+COUNTIFS(DPGF!$A${p1}:$A${p2},$A{ligne},'
                        f'DPGF!$K${p1}:$K${p2},"non metre")',
                        v["nb_non_chiffrees"])
        c.number_format = "0"
    ligne += 1
    ws.cell(row=ligne, column=2, value="TOTAL").font = Font(bold=True, size=10)
    c = red.cellule(ws, ligne, 4, f"=SUM(D{premiere}:D{total_row - 1})",
                    resultat.totaux["total_ht"])
    c.number_format = FMT_MONTANT
    c.font = Font(bold=True, size=10)
    c.fill = FILL_TOTAL
    c = red.cellule(ws, ligne, 5, f"=SUM(E{premiere}:E{total_row - 1})", 1.0)
    c.number_format = FMT_PCT
    c.font = Font(bold=True, size=10)
    _largeurs(ws, [8, 44, 16, 17, 13, 9, 14])



# --------------------------------------------------------------------------- #
# Analyse documentaire
# --------------------------------------------------------------------------- #
COLONNES_ANALYSE = ["Pièce", "Code", "Gravité", "Constat", "Détail / mesure", "Action attendue"]


def feuille_analyse(ws, analyse, resultat: Resultat, red: Rédacteur,
                    bornes: dict | None = None) -> None:
    """Incohérences rencontrées dans les pièces et écart avec la DPGF fournie."""
    n_col = 8
    _titre(ws, 1, "ANALYSE DOCUMENTAIRE — incohérences des pièces et écarts avec la DPGF fournie",
           n_col)
    _sous_titre(ws, 2, "Produite à chaque exécution. Les lignes insérées par l'agent sont "
                       "surlignées dans la DPGF (colonne « Origine de la ligne »).", n_col)
    if analyse is None:
        ws.cell(row=4, column=1, value="Aucune analyse disponible (exécution hors service).")
        _largeurs(ws, [30] * n_col)
        return

    st = analyse.stats()
    blocs = [
        ("Pièces reçues", st["pieces"]), ("Points d'analyse", st["constats"]),
        ("Bloquants", st["bloquants"]), ("Majeurs", st["majeurs"]),
        ("Lignes insérées dans la DPGF", st["lignes_ajoutees"]),
        ("Lignes non couvertes", st["lignes_non_couvertes"]),
    ]
    for i, (libelle, valeur) in enumerate(blocs):
        ligne = 4 + i // 3
        colonne = 1 + (i % 3) * 3
        ws.cell(row=ligne, column=colonne, value=libelle).font = POLICE_PETITE
        c = ws.cell(row=ligne, column=colonne + 1, value=valeur)
        c.font = Font(bold=True, size=11)
        c.alignment = Alignment(horizontal="left")

    entete = 7
    _entete(ws, entete, COLONNES_ANALYSE, hauteur=28)
    ligne = entete
    for constat in analyse.constats:
        ligne += 1
        c = red.cellule(ws, ligne, 1, None, constat.piece)
        c.alignment = Alignment(wrap_text=True, vertical="top")
        red.cellule(ws, ligne, 2, None, constat.code)
        c = red.cellule(ws, ligne, 3, None, constat.gravite)
        fond = {"bloquant": ROUGE, "majeur": JAUNE, "mineur": GRIS,
                "information": BLEU_CLAIR}.get(constat.gravite)
        if fond:
            c.fill = PatternFill("solid", fgColor=fond)
        c = red.cellule(ws, ligne, 4, None, constat.constat)
        c.alignment = Alignment(wrap_text=True, vertical="top")
        c = red.cellule(ws, ligne, 5, None, constat.detail)
        c.alignment = Alignment(wrap_text=True, vertical="top")
        c = red.cellule(ws, ligne, 6, None, constat.action)
        c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = ws.cell(row=entete + 1, column=1)
    ws.auto_filter.ref = f"A{entete}:F{max(ligne, entete + 1)}"

    if analyse.diff:
        ligne += 2
        _titre(ws, ligne, "DPGF fournie → DPGF produite", n_col, taille=11)
        ligne += 1
        _entete(ws, ligne, ["Réf.", "Désignation", "Nature", "Qté fournie", "Qté agent",
                            "Écart", "Écart %", "Montant agent"], hauteur=26)
        for d in analyse.diff:
            ligne += 1
            nature = {"ajoutee": "AJOUT agent", "non_couverte": "non couverte",
                      "quantite": "quantité divergente", "unite": "unité divergente",
                      "conforme": "conforme"}.get(d.nature, d.nature)
            red.cellule(ws, ligne, 1, None, d.ref_cctp)
            red.cellule(ws, ligne, 2, None, d.designation)
            c = red.cellule(ws, ligne, 3, None, nature)
            if d.nature == "ajoutee":
                c.font = Font(size=9, bold=True)
                for j in range(1, 9):
                    ws.cell(row=ligne, column=j).fill = PatternFill("solid", fgColor=VERT_AJOUT)
            red.cellule(ws, ligne, 4, None, d.quantite_fournie)
            red.cellule(ws, ligne, 5, None, d.quantite_agent)
            c = red.cellule(ws, ligne, 6, f'=IF(OR(D{ligne}="",E{ligne}=""),"",ROUND(E{ligne}-D{ligne},2))',
                            d.ecart)
            c.number_format = FMT_QTE
            c = red.cellule(ws, ligne, 7,
                            f'=IF(OR(D{ligne}="",D{ligne}=0,F{ligne}=""),"",ROUND(F{ligne}/D{ligne},4))',
                            (d.ecart_pct / 100) if d.ecart_pct is not None else None)
            c.number_format = FMT_PCT
            c = red.cellule(ws, ligne, 8, None, d.montant)
            c.number_format = FMT_MONTANT

    _bloc_cadre_lots(ws, resultat, red, ligne + 2, bornes)
    _largeurs(ws, [22, 8, 12, 62, 40, 34, 10, 14])


def _texte_repartition(compte: dict) -> str:
    """Résumé lisible d'une répartition d'articles par lot (avant ou après découpage)."""
    if not compte:
        return "aucun article"
    if set(compte) == {"(vide)"}:
        return f"{compte['(vide)']} article(s) sans code de lot d'origine"
    morceaux = [("non loti" if k == "(vide)" else k, v) for k, v in sorted(compte.items())]
    return ", ".join(f"{k} : {v}" for k, v in morceaux)


def _bloc_cadre_lots(ws, resultat: Resultat, red: Rédacteur, depart: int,
                     bornes: dict | None = None) -> None:
    """Trace la décision de découpage : nomenclature par défaut appliquée ou non.

    Les montants sont des SUMIF sur la feuille DPGF (comme la Synthèse) : rien n'est figé,
    chaque valeur reste recalculable dans le classeur.
    """
    nomen = resultat.nomenclature or {}
    _titre(ws, depart, "CADRE DE LOTS — décision de découpage et articles à rattacher", 8,
           taille=11)
    ligne = depart + 1
    if nomen.get("applique"):
        ws.cell(row=ligne, column=1,
                value="Nomenclature de référence 0 à 17 appliquée").font = Font(bold=True, size=10)
        red.cellule(ws, ligne, 3, None,
                    "aucun découpage en lots dans le CCTP, la DPGF ou projet.json")
        ligne += 1
        ws.cell(row=ligne, column=1, value="Motif").font = POLICE_PETITE
        red.cellule(ws, ligne, 3, None, nomen.get("motif", ""))
        ligne += 1
        avant = _texte_repartition(nomen.get("avant", {}))
        ws.cell(row=ligne, column=1, value="Répartition d'origine").font = POLICE_PETITE
        red.cellule(ws, ligne, 3, None, avant)
        ligne += 1
        non_classes = ", ".join(nomen.get("non_classes", [])) or "aucun"
        ws.cell(row=ligne, column=1, value="Articles à rattacher (lot 99)").font = POLICE_PETITE
        red.cellule(ws, ligne, 3, None, non_classes)

        ligne += 2
        _entete(ws, ligne, ["Code", "Libellé du lot (nomenclature 0 à 17)", "Articles",
                            "Montant HT", "Part du total"], hauteur=30)
        p1, p2 = (bornes or {}).get("dpgf", (None, None))
        total = resultat.totaux.get("total_ht") or 0.0
        nb_par_lot: dict[str, int] = {}
        for o in resultat.ouvrages:
            nb_par_lot[o.lot] = nb_par_lot.get(o.lot, 0) + 1
        montant_par_lot = {v["lot"]: v["montant"] for v in resultat.ventilation.values()}
        premiere = ligne + 1
        codes = sorted(nomen.get("apres", {}))
        derniere = premiere + len(codes) - 1
        for code in codes:
            ligne += 1
            red.cellule(ws, ligne, 1, None, code)
            red.cellule(ws, ligne, 2, None, nomen.get("nomenclature", {}).get(code, code))
            c = red.cellule(ws, ligne, 3, None, nb_par_lot.get(code, 0))
            c.number_format = "0"
            montant = round(montant_par_lot.get(code, 0.0), 2)
            if p1:
                c = red.cellule(ws, ligne, 4,
                                f"=SUMIF(DPGF!$A${p1}:$A${p2},$A{ligne},DPGF!$J${p1}:$J${p2})",
                                montant)
            else:
                c = red.cellule(ws, ligne, 4, None, montant)
            c.number_format = FMT_MONTANT
            c = red.cellule(
                ws, ligne, 5,
                f"=IFERROR(D{ligne}/SUM($D${premiere}:$D${derniere}),0)",
                round(montant / total, 6) if total else 0.0)
            c.number_format = FMT_PCT
    else:
        ws.cell(row=ligne, column=1,
                value="Découpage fourni par le dossier").font = Font(bold=True, size=10)
        red.cellule(ws, ligne, 3, None,
                    nomen.get("motif", "le dossier apporte son propre découpage"))
        ligne += 1
        ws.cell(row=ligne, column=1, value="Nomenclature par défaut").font = POLICE_PETITE
        red.cellule(ws, ligne, 3, None, "non appliquée : le découpage du dossier fait foi")


# --------------------------------------------------------------------------- #
# Variantes
# --------------------------------------------------------------------------- #
def feuille_variantes(ws, variantes, resultat: Resultat, red: Rédacteur) -> None:
    n_col = 10
    _titre(ws, 1, "VARIANTES — offre de base et solutions alternatives", n_col)
    _sous_titre(ws, 2, "Chaque écart est rattaché à une ligne : prix de base, prix de variante, "
                       "quantité. Les lignes ajoutées par la variante sont surlignées.", n_col)
    if not variantes:
        ws.cell(row=4, column=1,
                value="Aucune variante définie pour ce dossier (fournir variantes.csv).").font = POLICE_PETITE
        _largeurs(ws, [16, 52, 14, 12, 14, 14, 16, 16, 14, 40])
        return

    base = resultat.totaux["total_ht"]
    entete = 4
    _entete(ws, entete, ["Variante", "Libellé", "Total HT", "Écart / base", "Écart %",
                         "Lignes modifiées", "dont ajouts", "Base HT"], hauteur=30)
    ligne = entete
    premiere = entete + 1
    for v in variantes:
        ligne += 1
        red.cellule(ws, ligne, 1, None, v.code)
        red.cellule(ws, ligne, 2, None, v.libelle)
        c = red.cellule(ws, ligne, 3, None, v.total_ht)
        c.number_format = FMT_MONTANT
        c.font = Font(bold=True, size=10)
        c = red.cellule(ws, ligne, 4, f"=ROUND(C{ligne}-$H{ligne},2)", v.ecart_ht)
        c.number_format = FMT_MONTANT
        c = red.cellule(ws, ligne, 5, f'=IF($H{ligne}=0,"",ROUND(D{ligne}/$H{ligne},4))',
                        v.ecart_pct / 100)
        c.number_format = FMT_PCT
        red.cellule(ws, ligne, 6, None, len(v.lignes_modifiees))
        red.cellule(ws, ligne, 7, None, len(v.ajouts))
        c = red.cellule(ws, ligne, 8, None, base)
        c.number_format = FMT_MONTANT
    derniere = ligne

    for v in variantes:
        ligne += 2
        _titre(ws, ligne, f"{v.libelle} — {v.description}", n_col, taille=10)
        ligne += 1
        _entete(ws, ligne, ["Réf.", "Désignation", "Nature", "Quantité", "P.U. base",
                            "P.U. variante", "Montant base", "Montant variante", "Écart",
                            "Commentaire"], hauteur=26)
        debut_detail = ligne + 1
        for l in v.lignes_modifiees:
            ligne += 1
            nature = {"substituee": "substitution", "ajoutee": "AJOUT variante",
                      "supprimee": "suppression"}.get(l.nature, l.nature)
            red.cellule(ws, ligne, 1, None, l.ref_cctp)
            red.cellule(ws, ligne, 2, None, l.designation)
            c = red.cellule(ws, ligne, 3, None, nature)
            c.font = Font(size=9, bold=l.nature == "ajoutee")
            if l.nature == "ajoutee":
                for j in range(1, 11):
                    ws.cell(row=ligne, column=j).fill = PatternFill("solid", fgColor=VERT_AJOUT)
            c = red.cellule(ws, ligne, 4, None, l.quantite)
            c.number_format = FMT_QTE
            c = red.cellule(ws, ligne, 5, None, l.pu_base)
            c.number_format = FMT_EUR
            c = red.cellule(ws, ligne, 6, None, l.pu_variante)
            c.number_format = FMT_EUR
            c = red.cellule(ws, ligne, 7, None, l.montant_base)
            c.number_format = FMT_MONTANT
            c = red.cellule(ws, ligne, 8,
                            f'=IF(OR($D{ligne}="",$F{ligne}=""),"",ROUND($D{ligne}*$F{ligne},2))',
                            l.montant_variante)
            c.number_format = FMT_MONTANT
            c = red.cellule(ws, ligne, 9, f'=ROUND(N(H{ligne})-N(G{ligne}),2)', l.ecart)
            c.number_format = FMT_MONTANT
            red.cellule(ws, ligne, 10, None, l.commentaire)
        ligne += 1
        ws.cell(row=ligne, column=2, value=f"Total {v.code}").font = Font(bold=True, size=9)
        c = red.cellule(ws, ligne, 8, f"=ROUND(SUM(H{debut_detail}:H{ligne - 1}),2)", v.total_ht)
        c.number_format = FMT_MONTANT
        c.font = Font(bold=True, size=9)
    _largeurs(ws, [10, 46, 16, 12, 13, 13, 15, 16, 14, 46])


# --------------------------------------------------------------------------- #
# Controles / points a valider / hypotheses
# --------------------------------------------------------------------------- #
def feuille_controles(ws, resultat: Resultat, red: Rédacteur) -> None:
    _titre(ws, 1, "CONTRÔLES — anomalies et points de vigilance remontés par l'agent", 6)
    _sous_titre(ws, 2, "Les contrôles bloquants et majeurs exigent une décision humaine.", 6)
    entete = 4
    _entete(ws, entete, ["Gravité", "Code", "Cible", "Constat", "Détail / action attendue",
                         "Décision attendue"], hauteur=30)
    ligne = entete
    for a in resultat.alertes:
        ligne += 1
        c = red.cellule(ws, ligne, 1, None, a.gravite)
        fond = {"bloquant": ROUGE, "majeur": JAUNE, "mineur": GRIS,
                "information": BLEU_CLAIR}.get(a.gravite)
        if fond:
            c.fill = PatternFill("solid", fgColor=fond)
        red.cellule(ws, ligne, 2, None, a.code)
        red.cellule(ws, ligne, 3, None, a.cible)
        red.cellule(ws, ligne, 4, None, a.message)
        red.cellule(ws, ligne, 5, None, a.detail)
        red.cellule(ws, ligne, 6, None,
                    "humain" if a.gravite in {"bloquant", "majeur"} else "pour information")
    # plage reelle des alertes : jamais inversee, meme sans aucune alerte
    nb_alertes = len(resultat.alertes)
    debut_plage, fin_plage = entete + 1, entete + max(nb_alertes, 1)
    ligne += 2
    ws.cell(row=ligne, column=2, value="Récapitulatif").font = Font(bold=True, size=10)
    for gravite in ("bloquant", "majeur", "mineur", "information"):
        ligne += 1
        ws.cell(row=ligne, column=2, value=gravite).font = POLICE_PETITE
        formule = (f'=COUNTIF($A${debut_plage}:$A${fin_plage},"{gravite}")'
                   if nb_alertes else 0)
        c = red.cellule(ws, ligne, 3, formule,
                        len(resultat.alertes_par_gravite(gravite)))
        c.number_format = '0'
    ws.freeze_panes = ws.cell(row=entete + 1, column=1)
    _largeurs(ws, [12, 8, 24, 72, 60, 18])


def feuille_hypotheses(ws, resultat: Resultat, red: Rédacteur) -> None:
    p = resultat.projet
    _titre(ws, 1, "HYPOTHÈSES — ce que l'agent a supposé, et ce qu'il n'a pas fait", 3)
    lignes = [
        ("Phase et incertitude",
         f"Phase {p.phase} : incertitude de ± {num(p.incertitude_pct, 1)} % appliquée au total. "
         f"Un chiffrage sans mention de phase est un chiffrage faux."),
        ("Base de prix",
         f"Prix unitaires au déboursé sec (fournitures + main d'œuvre + matériel), puis "
         f"× (1 + {num(p.coefficients.get('frais_generaux_pct', 0), 1)} % FG) "
         f"× (1 + {num(p.coefficients.get('marge_pct', 0), 1)} % marge). "
         "FG et marge sont une hypothèse d'entreprise, modifiable dans la feuille Notice."),
        ("Déduction des ouvertures",
         "Appliquée selon le seuil propre à chaque ouvrage : 0,5 m² (ITE, enduits), "
         "1 m² (cloisons, peintures), 2 m² (voiles)."),
        ("Taux de perte et chutes",
         "Appliqués par famille d'ouvrage et tracés ligne à ligne dans la feuille Métré "
         "(0 %, 3 %, 5 % ou 10 % selon l'ouvrage)."),
        ("Quantités issues du programme",
         "Les lignes marquées « projet » sont déduites du programme (nombre de logements) "
         "et non des plans."),
        ("Ce que l'agent n'a pas fait",
         "Il n'a pas fixé le prix de vente, n'a pas inventé de prix ni de quantité, "
         "n'a pas analysé les offres des entreprises, n'a pas vérifié la conformité "
         "réglementaire (RE2020, accessibilité, incendie)."),
        ("Conditions de validité",
         "Chiffrage établi sur les pièces listées dans le journal d'exécution, à la date de "
         "référence. Toute modification du CCTP ou des plans remet en cause les lignes concernées."),
    ]
    _entete(ws, 3, ["Thème", "Hypothèse ou limite"])
    ligne = 3
    for theme, texte in lignes:
        ligne += 1
        c = ws.cell(row=ligne, column=1, value=theme)
        c.font = Font(bold=True, size=9)
        c.alignment = Alignment(vertical="top")
        c = ws.cell(row=ligne, column=2, value=texte)
        c.font = POLICE_PETITE
        c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.row_dimensions[ligne].height = 46
    _largeurs(ws, [30, 120])


# --------------------------------------------------------------------------- #
# Offres recues : comparaison a la DPGF de l'agent
# --------------------------------------------------------------------------- #
def feuille_offres(ws, comparaisons, resultat: Resultat, red: Rédacteur) -> None:
    """Une synthese par entreprise, puis le detail des seules lignes qui divergent."""
    _titre(ws, 1, "OFFRES REÇUES — comparaison à la DPGF de l'agent", 10)
    _sous_titre(ws, 2, "Les lignes absentes ne sont pas des prix nuls : une offre incomplète "
                       "n'est jamais « la moins chère ».", 10)
    if not comparaisons:
        ws.cell(row=4, column=1,
                value="Aucune offre déposée : placer les offres dans offres/ pour obtenir "
                      "cette comparaison (colonnes ref_cctp;designation;unite;quantite;"
                      "prix_unitaire).").font = POLICE_PETITE
        _largeurs(ws, [24, 26, 14, 14, 14, 10, 18, 14, 14, 8])
        return

    entete = 4
    _entete(ws, entete, ["Entreprise", "Fichier", "Total HT offre", "Total HT agent",
                         "Écart", "Écart %", "Verdict", "Lignes manquantes",
                         "Prix hors seuil", "Rang"], hauteur=32)
    ligne = entete
    for c in comparaisons:
        ligne += 1
        red.cellule(ws, ligne, 1, None, c.offre.entreprise)
        red.cellule(ws, ligne, 2, None, c.offre.chemin.name)
        cell = red.cellule(ws, ligne, 3, None, c.total_ht)
        cell.number_format = FMT_MONTANT
        cell = red.cellule(ws, ligne, 4, "=Synthese!$C$4", float(resultat.totaux["total_ht"]))
        cell.number_format = FMT_MONTANT
        cell = red.cellule(ws, ligne, 5, f"=ROUND(C{ligne}-D{ligne},2)", c.ecart_ht)
        cell.number_format = FMT_MONTANT
        cell = red.cellule(ws, ligne, 6, f'=IF($D{ligne}=0,"",ROUND(E{ligne}/$D{ligne},4))',
                           c.ecart_pct / 100)
        cell.number_format = FMT_PCT
        cell = red.cellule(ws, ligne, 7, None, c.verdict)
        if c.verdict in {"anormalement basse", "non comparable"}:
            cell.fill = PatternFill("solid", fgColor=ROUGE)
        elif c.verdict in {"à examiner", "haute"}:
            cell.fill = PatternFill("solid", fgColor=JAUNE)
        red.cellule(ws, ligne, 8, None, c.nb_absentes)
        red.cellule(ws, ligne, 9, None, c.nb_aberrantes)
        red.cellule(ws, ligne, 10, None, c.rang or "")
    derniere_synthese = ligne

    ligne += 2
    ws.cell(row=ligne, column=2, value="Détail des lignes divergentes").font = Font(bold=True, size=10)
    for c in comparaisons:
        divergentes = [l for l in c.lignes if l.nature != "concordante"]
        if not divergentes:
            continue
        ligne += 2
        _titre(ws, ligne, f"{c.offre.entreprise} — {c.verdict} ({len(divergentes)} ligne(s))",
               n_colonnes=10, taille=10)
        ligne += 1
        _entete(ws, ligne, ["Réf.", "Désignation", "Unité", "Quantité", "P.U. agent",
                            "P.U. offre", "Montant agent", "Montant offre", "Écart", "Nature"],
                hauteur=26)
        debut = ligne + 1
        for l in divergentes:
            ligne += 1
            red.cellule(ws, ligne, 1, None, l.ref)
            red.cellule(ws, ligne, 2, None, l.designation)
            red.cellule(ws, ligne, 3, None, l.unite)
            cell = red.cellule(ws, ligne, 4, None, l.quantite_agent)
            cell.number_format = FMT_QTE
            cell = red.cellule(ws, ligne, 5, None, l.pu_agent)
            cell.number_format = FMT_EUR
            cell = red.cellule(ws, ligne, 6, None, l.pu_offre)
            cell.number_format = FMT_EUR
            cell = red.cellule(ws, ligne, 7, None, l.montant_agent)
            cell.number_format = FMT_MONTANT
            cell = red.cellule(ws, ligne, 8,
                               f'=IF(OR($D{ligne}="",$F{ligne}=""),"",ROUND($D{ligne}*$F{ligne},2))',
                               l.montant_offre)
            cell.number_format = FMT_MONTANT
            cell = red.cellule(ws, ligne, 9, f'=IF($H{ligne}="","",ROUND(N(H{ligne})-N(G{ligne}),2))',
                               l.ecart)
            cell.number_format = FMT_MONTANT
            red.cellule(ws, ligne, 10, None, l.nature)
        ligne += 1
        ws.cell(row=ligne, column=2, value="Total des écarts").font = Font(bold=True, size=9)
        cell = red.cellule(ws, ligne, 9, f'=ROUND(SUM(I{debut}:I{ligne - 1}),2)', None)
        cell.number_format = FMT_MONTANT
        cell.font = Font(bold=True, size=9)
    assert derniere_synthese  # la synthese est toujours ecrite avant le detail
    _largeurs(ws, [22, 34, 9, 11, 13, 13, 15, 15, 13, 18])


# --------------------------------------------------------------------------- #
# Echeancier previsionnel
# --------------------------------------------------------------------------- #
def feuille_echeancier(ws, echeancier, resultat: Resultat, red: Rédacteur) -> None:
    _titre(ws, 1, "ÉCHÉANCIER PRÉVISIONNEL — répartition mensuelle du montant", 6)
    _sous_titre(ws, 2, f"Source : {echeancier.source}. {echeancier.note}", 6)
    entete = 4
    _entete(ws, entete, ["Mois", "Montant HT", "Cumul HT", "Part du total", "Cumul %",
                         "Commentaire"], hauteur=26)
    ligne = entete
    debut = entete + 1
    for m in echeancier.mois:
        ligne += 1
        red.cellule(ws, ligne, 1, None, f"M{m.mois}")
        cell = red.cellule(ws, ligne, 2, None, m.montant)
        cell.number_format = FMT_MONTANT
        cell = red.cellule(ws, ligne, 3, f"=ROUND(SUM($B${debut}:B{ligne}),2)", m.cumul)
        cell.number_format = FMT_MONTANT
        cell = red.cellule(
            ws, ligne, 4,
            f'=IF($B${debut + len(echeancier.mois) + 1}=0,"",ROUND(B{ligne}/$B${debut + len(echeancier.mois) + 1},4))',
            m.part_pct / 100)
        cell.number_format = FMT_PCT
        cell = red.cellule(ws, ligne, 5, f'=IF($C${ligne}=0,"",ROUND(C{ligne}/$B${debut + len(echeancier.mois) + 1},4))',
                           m.cumul_pct / 100)
        cell.number_format = FMT_PCT
        red.cellule(ws, ligne, 6, None, "")
    if echeancier.mois:
        ligne += 1
        ws.cell(row=ligne, column=2, value="Total réparti").font = Font(bold=True, size=9)
        cell = red.cellule(ws, ligne, 2, f"=ROUND(SUM(B{debut}:B{ligne - 1}),2)",
                           echeancier.total_ht)
        cell.number_format = FMT_MONTANT
        cell.font = Font(bold=True, size=9)
    ligne += 2
    ws.cell(row=ligne, column=2, value="Détail par lot").font = Font(bold=True, size=10)
    ligne += 1
    _entete(ws, ligne, ["Lot", "Libellé", "Montant HT", "Mois de début", "Durée (mois)",
                        "Origine"], hauteur=26)
    for l in echeancier.lots:
        ligne += 1
        red.cellule(ws, ligne, 1, None, libelle_lot(l.lot))
        red.cellule(ws, ligne, 2, None, l.libelle)
        cell = red.cellule(ws, ligne, 3, None, l.montant)
        cell.number_format = FMT_MONTANT
        red.cellule(ws, ligne, 4, None, f"M{l.mois_debut}")
        red.cellule(ws, ligne, 5, None, l.duree_mois)
        red.cellule(ws, ligne, 6, None, l.origine)
    _largeurs(ws, [10, 34, 15, 13, 13, 60])



# --------------------------------------------------------------------------- #
# Assemblage
# --------------------------------------------------------------------------- #
def ecrire_classeur(chemin: Path, resultat: Resultat, formules: bool = True,
                    analyse=None, variantes=None, comparaisons=None,
                    echeancier=None) -> None:
    wb = Workbook()
    red = Rédacteur(formules=formules)
    ws_notice = wb.active
    ws_notice.title = "Notice"
    for nom in ("DPGF", "Synthese", "Analyse", "Variantes", "Metre", "Ressources",
                "Controles", "Hypotheses", "Offres", "Echeancier"):
        wb.create_sheet(nom)

    # bornes des plages : les formules ne referencent jamais une colonne entiere
    bornes: dict[str, tuple[int, int]] = {}
    feuille_metre(wb["Metre"], resultat, red)
    bornes["metre"] = (5, 4 + max(1, sum(len(o.detail_metre) for o in resultat.ouvrages)))
    plan = _plan_dpgf(resultat.ouvrages)
    bornes["dpgf"] = (plan["premiere"], plan["derniere"])
    n_ressources = len(resultat.bibliotheque) if hasattr(resultat, "bibliotheque") else 0
    bornes["ressources"] = (5, 0)  # complete juste apres l'ecriture

    infos_ressources = feuille_ressources(wb["Ressources"], resultat, red, bornes)
    bornes["ressources"] = (infos_ressources["premiere"], infos_ressources["derniere"])

    feuille_dpgf(wb["DPGF"], resultat, red, plan, bornes, analyse=analyse)
    feuille_synthese(wb["Synthese"], resultat, red, bornes, plan["total_row"])
    feuille_analyse(wb["Analyse"], analyse, resultat, red, bornes)
    feuille_variantes(wb["Variantes"], variantes or [], resultat, red)
    refs = feuille_notice(ws_notice, resultat, red)
    feuille_controles(wb["Controles"], resultat, red)
    feuille_hypotheses(wb["Hypotheses"], resultat, red)
    feuille_offres(wb["Offres"], comparaisons or [], resultat, red)
    if echeancier is not None:
        feuille_echeancier(wb["Echeancier"], echeancier, resultat, red)
    wb.active = 0

    if formules:
        for nom, reference in refs.items():
            wb.defined_names[nom] = DefinedName(nom, attr_text=reference)
        try:
            wb.calculation.fullCalcOnLoad = True
        except AttributeError:  # pragma: no cover
            pass

    wb.save(chemin)


def ecrire_classeur_valeurs(chemin: Path, resultat: Resultat, analyse=None,
                            variantes=None, comparaisons=None, echeancier=None) -> None:
    ecrire_classeur(chemin, resultat, formules=False, analyse=analyse, variantes=variantes,
                    comparaisons=comparaisons, echeancier=echeancier)
