"""Ingestion d'un DCE televerse : classement des pieces, lecture des PDF, du DPGF.

Le service HTTP recoit des fichiers heterogenes (PDF de CCTP, PDF de plans, DPGF Excel
ou CSV). Ce module les classe, en extrait ce qui est lisible, et **dit ce qu'il n'a pas
pu lire** : c'est la meme regle que le reste de l'agent, rien n'est suppose.

Trois responsabilites :
  1. `classer_pieces`  : quel fichier est quoi (CCTP, DPGF, plans, releves, prix, projet) ;
  2. `normaliser_cctp`: transformer un texte de CCTP brut (sortie PDF) au format que le
     parseur deterministe sait lire (titres de lot, articles, unite, mesurage) ;
  3. `lire_dpgf`      : lire une DPGF fournie (csv, xlsx, xls) en conservant quantites et
     prix, pour pouvoir la comparer au chiffrage produit.
"""
from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from pathlib import Path

from .core import ArticleDPGF, cle_lot, parse_nombre


# --------------------------------------------------------------------------- #
# Classement des pieces
# --------------------------------------------------------------------------- #
TYPES = {
    "cctp": ("cctp", "cahier", "descriptif", "prescription"),
    "dpgf": ("dpgf", "dqe", "bpu", "bordereau", "quantitatif"),
    "plans": ("plan", "coupe", "facade", "elevation", "nomenclature"),
    "releves": ("releve", "metre", "quantites"),
    "prix": ("prix", "bibliotheque", "biblio"),
    "projet": ("projet",),
    "variantes": ("variante",),
}


@dataclass
class Piece:
    nom: str
    chemin: Path
    type: str = "inconnu"
    octets: int = 0
    pages: int = 0
    lisible: bool = False
    extrait: str = ""          # ce que l'agent en a tire (resume pour le rapport)
    avertissement: str = ""


def _type_de(nom: str) -> str:
    """Classe une piece par son nom, du plus specifique au plus general.

    L'ordre compte : `plans_releves.csv` est un quantitatif de plans (releves), pas un
    plan ; `DPGF_quantitatif.xlsx` est une DPGF, pas un releve.
    """
    n = nom.lower()
    if any(m in n for m in ("dpgf", "dqe", "bpu", "bordereau")):
        return "dpgf"
    if any(m in n for m in ("variante",)):
        return "variantes"
    if any(m in n for m in ("prix", "bibliotheque", "biblio")):
        return "prix"
    if any(m in n for m in ("projet", "parametres", "parameters")):
        return "projet"
    if any(m in n for m in ("releve", "metre", "quantites", "quantitatif_plan")):
        return "releves"
    if any(m in n for m in ("cctp", "cahier", "descriptif", "prescription", "notice_technique")):
        return "cctp"
    if any(m in n for m in ("plan", "coupe", "facade", "elevation", "nomenclature")):
        return "plans"
    return "inconnu"


def classer_pieces(dossier: Path, recursif: bool = True) -> list[Piece]:
    pieces: list[Piece] = []
    motif = Path(dossier).rglob("*") if recursif else Path(dossier).glob("*")
    for chemin in sorted(motif):
        if not chemin.is_file() or chemin.name.startswith("."):
            continue
        pieces.append(Piece(nom=chemin.name, chemin=chemin, type=_type_de(chemin.name),
                            octets=chemin.stat().st_size))
    # un CCTP en .md/.txt l'emporte sur un PDF pour la lecture deterministe
    priorite = {".md": 0, ".txt": 1, ".pdf": 2, ".docx": 3}
    pieces.sort(key=lambda p: (priorite.get(p.chemin.suffix.lower(), 9), p.nom))
    return pieces


# --------------------------------------------------------------------------- #
# Lecture PDF
# --------------------------------------------------------------------------- #
def extraire_texte_pdf(chemin: Path) -> tuple[str, int, str]:
    """Retourne (texte, nombre de pages, avertissement)."""
    try:
        from pypdf import PdfReader
    except ImportError:
        return "", 0, ("lecture PDF indisponible (pypdf absent) : fournir le CCTP en .md "
                       "ou .txt, ou installer pypdf")
    try:
        lecteur = PdfReader(str(chemin))
        pages = []
        for page in lecteur.pages:
            try:
                pages.append(page.extract_text() or "")
            except Exception:  # page scannee, police exotique...
                pages.append("")
        texte = "\n".join(pages)
        avert = ""
        if len(texte.strip()) < 200 and len(lecteur.pages):
            avert = ("PDF sans couche texte (probablement un scan) : l'agent ne peut pas "
                     "le lire. Fournir un CCTP texte ou le resultat d'un OCR.")
        return texte, len(lecteur.pages), avert
    except Exception as exc:  # pragma: no cover - fichier corrompu
        return "", 0, f"lecture PDF impossible ({exc.__class__.__name__})"


# --------------------------------------------------------------------------- #
# Normalisation d'un CCTP brut vers le format lisible par le parseur
# --------------------------------------------------------------------------- #
RE_LOT_BRUT = re.compile(r"^\s*(?:LOT|Lot)\s*(?:n\s*[°o]\s*)?(\d{1,2})\s*[-–—:. ]\s*(.{3,90})$")
RE_ARTICLE_BRUT = re.compile(
    r"^\s*(\d{1,2}(?:[.\-]\d{1,3}){1,4})\s*[-–—:. ]?\s+([A-ZÀ-ÖØ-Þ][^\n]{3,120})$")
RE_UNITE_LIGNE = re.compile(r"\b(unit[eé]|unite)\s*[:\-]\s*([a-zA-Z0-9²³/ ]{1,20})",
                            re.IGNORECASE)
UNITES = {"m2": "m2", "m²": "m2", "m3": "m3", "m³": "m3", "ml": "ml", "m": "ml",
          "u": "u", "un": "u", "unite": "u", "ens": "ens", "ensemble": "ens",
          "forfait": "ens", "kg": "kg", "t": "t", "ff": "ens"}


def normaliser_cctp(texte: str, titre: str = "CCTP", lot_par_defaut: str = "01") -> str:
    """Reecrit un CCTP brut au format attendu par le parseur.

    Le format produit est celui des CCTP normalises du prototype :
        # LOT 02 - GROS OEUVRE
        ### Article 2.3.1 - Echafaudage
        Unite : m2
        Mode de mesurage : ...
    Les lignes conservees sous un article forment sa description / son mesurage.
    """
    lignes = [l.rstrip() for l in re.split(r"\r?\n", texte)]
    sortie: list[str] = [f"# DCE - {titre} (texte converti automatiquement)", ""]
    lot, lot_libelle = "", ""
    articles = 0
    for brute in lignes:
        ligne = re.sub(r"\s+", " ", brute).strip()
        if not ligne:
            sortie.append("")
            continue
        m_lot = RE_LOT_BRUT.match(ligne)
        if m_lot and len(ligne) < 110:
            lot = cle_lot(m_lot.group(1))
            lot_libelle = m_lot.group(2).strip(" -–—:.")
            sortie += ["", f"# LOT {lot} - {lot_libelle}", ""]
            articles += 1
            continue
        m_art = RE_ARTICLE_BRUT.match(ligne)
        if m_art:
            ref = m_art.group(1).replace("-", ".")
            designation = m_art.group(2).strip(" -–—:.")
            if not lot:
                lot, lot_libelle = cle_lot(lot_par_defaut), lot_libelle or "LOT UNIQUE"
                sortie += ["", f"# LOT {lot} - {lot_libelle}", ""]
            sortie += ["", f"### Article {ref} - {designation}"]
            m_unite = RE_UNITE_LIGNE.search(ligne)
            if m_unite:
                unite = UNITES.get(m_unite.group(2).strip().lower().replace(" ", ""), "")
                if unite:
                    sortie.append(f"Unite : {unite}")
            continue
        if len(ligne) > 3:
            sortie.append(ligne)
    texte_final = "\n".join(sortie)
    if articles <= 1:  # aucun titre de lot trouve : on force un lot unique
        texte_final = texte_final.replace("# DCE - ", "# LOT 01 - LOT UNIQUE\n\n# DCE - ", 1)
    return texte_final


# --------------------------------------------------------------------------- #
# Lecture d'une DPGF fournie
# --------------------------------------------------------------------------- #
def _lignes_csv(chemin: Path) -> list[list[str]]:
    contenu = chemin.read_text(encoding="utf-8-sig", errors="replace")
    separateur = ";"
    try:
        separateur = csv.Sniffer().sniff(contenu.splitlines()[0], delimiters=";,\t").delimiter
    except csv.Error:
        pass
    return [l for l in csv.reader(contenu.splitlines(), delimiter=separateur) if any(l)]


def _lignes_xlsx(chemin: Path) -> list[list]:
    from openpyxl import load_workbook
    wb = load_workbook(chemin, data_only=True)
    sortie: list[list] = []
    for ws in wb.worksheets:
        for row in ws.iter_rows(values_only=True):
            if any(v not in (None, "") for v in row):
                sortie.append(list(row))
    return sortie


def _lignes_xls(chemin: Path) -> list[list]:
    try:
        import xlrd
    except ImportError as exc:  # pragma: no cover
        raise ValueError("fichier .xls : installer xlrd ou fournir un .xlsx") from exc
    classeur = xlrd.open_workbook(str(chemin))
    sortie: list[list] = []
    for feuille in classeur.sheets():
        for r in range(feuille.nrows):
            row = feuille.row_values(r)
            if any(str(v).strip() for v in row):
                sortie.append(row)
    return sortie


def lire_dpgf(chemin: Path) -> list[ArticleDPGF]:
    """Lit une DPGF fournie en tolerant les trames reelles.

    Reconnu : une colonne de code d'article (1.2, 02.2.3.1...), une designation, une
    unite (m2/ml/u/ens...), une quantite et un prix unitaire. Le lot est deduit du
    prefixe du code (02.2.3.1 -> lot 02) ou d'une colonne « lot ».
    """
    suffixe = chemin.suffix.lower()
    if suffixe == ".csv":
        rows = _lignes_csv(chemin)
    elif suffixe in {".xlsx", ".xlsm"}:
        rows = _lignes_xlsx(chemin)
    elif suffixe == ".xls":
        rows = _lignes_xls(chemin)
    else:
        raise ValueError(f"format de DPGF non pris en charge : {suffixe}")

    articles: list[ArticleDPGF] = []
    lot_courant = ""
    for row in rows:
        cellules = [("" if v is None else str(v)).strip() for v in row]
        if not any(cellules):
            continue
        # detection d'un numero de lot isole ("LOT 02", "02")
        m_lot = re.search(r"\bLOT\s*(?:n\s*[°o]\s*)?(\d{1,2})\b", " ".join(cellules), re.I)
        # code d'article : premiere cellule ressemblant a 1.2 / 02.2.3.1
        code, idx = "", -1
        for i, c in enumerate(cellules):
            if re.fullmatch(r"\d{1,2}(?:\.\d{1,3}){1,4}", c):
                if re.fullmatch(r"0\.\d{1,2}", c):
                    continue          # « 0.2 », « 0.055 » : artefact de trame, pas un article
                code, idx = c, i
                break
        if idx < 0:
            if m_lot:
                lot_courant = cle_lot(m_lot.group(1))
            continue
        designation = next((c for c in cellules[idx + 1:] if len(c) > 3 and not _est_nombre(c)), "")
        if not designation:
            # ligne sans libelle : en-tete, sous-total ou artefact de trame
            continue
        unite = next((c for c in cellules[idx + 1:] if _unite(c)), "")
        nombres = [parse_nombre(c) for c in cellules[idx + 1:] if _est_nombre(c)]
        nombres = [n for n in nombres if n is not None]
        quantite = nombres[0] if nombres else None
        prix = nombres[1] if len(nombres) > 1 else None
        lot = cle_lot(code.split(".")[0]) if "." in code else (lot_courant or cle_lot(lot_courant or "01"))
        if m_lot and not lot_courant:
            lot = cle_lot(m_lot.group(1))
        articles.append(ArticleDPGF(
            lot=lot, ref_cctp=code, designation=designation or f"Article {code}",
            unite=_unite(unite), quantite=quantite, prix_unitaire=prix,
        ))
    return articles


RE_NOMBRE_PROPRE = re.compile(r"[\d\s.,\-]+\s*(?:€|eur|euros?|ht)??\s*", re.I)


def _est_nombre(texte: str) -> bool:
    """Une cellule est un nombre si elle ne contient qu'un nombre (devise toleree).

    « m2 », « ml », « ens » sont des unites, pas des quantites : sans ce garde-fou, la
    colonne unite d'une DPGF se lit comme une quantite de 2 ou de 1.
    """
    return bool(re.fullmatch(RE_NOMBRE_PROPRE.pattern, texte.strip(), re.I)) \
        and any(c.isdigit() for c in texte)


def _unite(texte: str) -> str:
    t = (texte or "").strip().lower().replace("²", "2").replace("³", "3")
    correspondances = {"m2": "m2", "m²": "m2", "ml": "ml", "m3": "m3", "u": "u",
                       "unite": "u", "unités": "u", "unites": "u", "ens": "ens",
                       "ensemble": "ens", "forfait": "ens", "ff": "ens", "kg": "kg",
                       "t": "t", "lgt": "lgt"}
    if t in correspondances:
        return correspondances[t]
    return ""


# --------------------------------------------------------------------------- #
# Preparation d'un dossier DCE televerse
# --------------------------------------------------------------------------- #
@dataclass
class DossierPrepare:
    dossier: Path                      # dossier de travail (data/exemple_xxx equivalent)
    pieces: list[Piece] = field(default_factory=list)
    dpgf_fourni: list[ArticleDPGF] = field(default_factory=list)
    a_quantitatif: bool = False
    variantes: Path | None = None
    avertissements: list[str] = field(default_factory=list)
    projet_json: Path | None = None


def decrire_pieces(dossier: Path) -> list[Piece]:
    """Classe et **inspecte** les pieces d'un dossier deja au contrat des 5 fichiers.

    A la difference de `preparer_dossier` (qui reorganise un depot brut), cette fonction
    ne copie rien : elle lit chaque piece pour dire si elle a ete exploitee, combien de
    lignes en ont ete tirees, et ce qu'il reste a demander. Sert au rapport d'analyse.
    """
    pieces = classer_pieces(dossier, recursif=False)
    for piece in pieces:
        suffixe = piece.chemin.suffix.lower()
        try:
            if piece.type == "cctp":
                if suffixe in {".md", ".txt"}:
                    piece.extrait = piece.chemin.read_text(encoding="utf-8", errors="replace")
                    piece.lisible = bool(piece.extrait.strip())
                elif suffixe == ".pdf":
                    texte, pages, avert = extraire_texte_pdf(piece.chemin)
                    piece.pages, piece.avertissement = pages, avert
                    piece.lisible = bool(texte.strip())
                    piece.extrait = texte
            elif piece.type == "dpgf" and suffixe in {".csv", ".xlsx", ".xls"}:
                lignes = lire_dpgf(piece.chemin)
                piece.lisible = bool(lignes)
                piece.extrait = (f"{len(lignes)} lignes lues, "
                                 f"{sum(1 for a in lignes if a.quantite)} quantifiées, "
                                 f"{sum(1 for a in lignes if a.prix_unitaire)} avec prix")
            elif piece.type == "plans":
                if suffixe == ".pdf":
                    piece.pages = extraire_texte_pdf(piece.chemin)[1]
                piece.avertissement = ("plan reçu : métré non automatique (pas d'extraction "
                                       "vectorielle) — fournir le quantitatif de plans")
            elif piece.type == "releves" and suffixe == ".csv":
                piece.lisible = True
                n = len([l for l in piece.chemin.read_text(encoding="utf-8",
                                                            errors="replace").splitlines() if l.strip()])
                piece.extrait = f"quantitatif de plans : {n - 1} relevé(s)"
            elif piece.type == "prix" and suffixe == ".csv":
                piece.lisible = True
                n = len([l for l in piece.chemin.read_text(encoding="utf-8",
                                                            errors="replace").splitlines() if l.strip()])
                piece.extrait = f"bibliothèque de prix : {n - 1} ressource(s)"
            elif piece.type == "variantes" and suffixe == ".csv":
                piece.lisible = True
                n = len([l for l in piece.chemin.read_text(encoding="utf-8",
                                                            errors="replace").splitlines() if l.strip()])
                piece.extrait = f"{n - 1} ligne(s) de variante"
            elif piece.type == "projet" and suffixe == ".json":
                piece.lisible = True
                piece.extrait = piece.chemin.read_text(encoding="utf-8", errors="replace")[:200]
        except Exception as exc:  # une piece illisible ne doit jamais arreter l'analyse
            piece.lisible = False
            piece.avertissement = f"lecture impossible ({exc.__class__.__name__} : {exc})"
    return pieces


def _deja_au_format(source: Path) -> bool:
    """Vrai si le dépôt contient déjà les fichiers que le pipeline attend tels quels."""
    noms = {p.name for p in Path(source).rglob("*") if p.is_file()}
    cctp = [n for n in noms if n.lower().startswith("cctp") and n.lower().endswith((".md", ".txt"))]
    return bool(cctp) and "DPGF_vierge.csv" in noms and "projet.json" in noms


def preparer_dossier(source: Path, cible: Path, phase: str = "DCE") -> DossierPrepare:
    """Range un DCE televerse au format attendu par le pipeline.

    Ecrit dans `cible` : CCTP_*.md, DPGF_vierge.csv, plans_releves.csv (si fourni),
    bibliotheque_prix.csv (si fournie), projet.json (genere si absent), variantes.csv.
    """
    import json
    import shutil

    cible = Path(cible)
    cible.mkdir(parents=True, exist_ok=True)

    # ---- dépôt d'un dossier déjà au format de l'agent : copie à l'identique ----
    # CCTP normalisé + DPGF_vierge + projet.json : rien à interpréter, et surtout rien à
    # réécrire — sinon un même dossier ne donnerait pas le même chiffrage selon qu'il est
    # rangé dans data/ ou déposé par la page.
    if _deja_au_format(source):
        for fichier in sorted(Path(source).rglob("*")):
            if not fichier.is_file():
                continue
            suffixe = fichier.suffix.lower()
            if suffixe in (".pdf", ".png", ".jpg", ".jpeg"):
                depose = cible / "plans" / fichier.name
            elif suffixe == ".json" and re.search(r"_p\d+$", fichier.stem):
                depose = cible / "annotations" / fichier.name
            elif fichier.name.startswith("."):
                continue
            else:
                depose = cible / fichier.name
            depose.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(fichier, depose)
        prep = DossierPrepare(dossier=cible, pieces=decrire_pieces(cible))
        dpgf = cible / "DPGF_vierge.csv"
        if dpgf.is_file():
            try:
                prep.dpgf_fourni = lire_dpgf(dpgf)
            except ValueError as exc:
                prep.avertissements.append(f"DPGF illisible : {exc}")
        prep.a_quantitatif = (cible / "plans_releves.csv").is_file()
        prep.projet_json = cible / "projet.json" if (cible / "projet.json").is_file() else None
        prep.variantes = cible / "variantes.csv" if (cible / "variantes.csv").is_file() else None
        prep.avertissements.append("dossier déposé déjà au format de l'agent : repris à "
                                   "l'identique, sans réécriture des pièces")
        return prep

    prep = DossierPrepare(dossier=cible, pieces=classer_pieces(source))

    textes_cctp: list[tuple[str, str]] = []
    for piece in prep.pieces:
        suffixe = piece.chemin.suffix.lower()
        if piece.type == "cctp":
            if suffixe in {".md", ".txt"}:
                piece.extrait = piece.chemin.read_text(encoding="utf-8", errors="replace")
                piece.lisible = True
            elif suffixe == ".pdf":
                texte, pages, avert = extraire_texte_pdf(piece.chemin)
                piece.pages, piece.avertissement = pages, avert
                piece.lisible = bool(texte.strip())
                piece.extrait = texte
            if piece.lisible:
                textes_cctp.append((piece.nom, normaliser_cctp(piece.extrait, piece.nom)))
        elif piece.type == "dpgf" and suffixe in {".csv", ".xlsx", ".xls"}:
            try:
                prep.dpgf_fourni = lire_dpgf(piece.chemin)
                piece.lisible = bool(prep.dpgf_fourni)
                piece.extrait = (f"{len(prep.dpgf_fourni)} lignes lues, "
                                 f"{sum(1 for a in prep.dpgf_fourni if a.quantite)} quantifiees, "
                                 f"{sum(1 for a in prep.dpgf_fourni if a.prix_unitaire)} avec prix")
            except ValueError as exc:
                piece.avertissement = str(exc)
        elif piece.type == "plans":
            if suffixe in {".pdf", ".png", ".jpg", ".jpeg", ".tif", ".tiff"}:
                # le plan est conservé : c'est sur lui que le relevé se dessine dans l'atelier
                (cible / "plans").mkdir(parents=True, exist_ok=True)
                shutil.copy2(piece.chemin, cible / "plans" / piece.nom)
                if suffixe == ".pdf":
                    piece.pages = extraire_texte_pdf(piece.chemin)[1]
                piece.avertissement = (
                    "plan recu : le releve se dessine dans l'atelier ; sans annotation, "
                    "aucune quantite n'est inventee")
            elif suffixe == ".json":
                # annotation de plan deja faite (atelier) : elle porte les locaux et l'echelle
                try:
                    charge = json.loads(piece.chemin.read_text(encoding="utf-8"))
                except Exception:
                    charge = None
                if isinstance(charge, dict) and "locaux" in charge:
                    (cible / "annotations").mkdir(parents=True, exist_ok=True)
                    shutil.copy2(piece.chemin, cible / "annotations" / piece.nom)
                    piece.lisible = True
                    piece.avertissement = "annotation de plan reprise : elle sert au metre"
                else:
                    piece.avertissement = "JSON de plan illisible : ignore"
        elif piece.type == "releves" and suffixe == ".csv":
            shutil.copy2(piece.chemin, cible / "plans_releves.csv")
            prep.a_quantitatif = True
            piece.lisible = True
        elif piece.type == "prix" and suffixe == ".csv":
            shutil.copy2(piece.chemin, cible / "bibliotheque_prix.csv")
            piece.lisible = True
        elif piece.type == "projet" and suffixe == ".json":
            shutil.copy2(piece.chemin, cible / "projet.json")
            prep.projet_json = cible / "projet.json"
        elif piece.type == "variantes" and suffixe == ".csv":
            shutil.copy2(piece.chemin, cible / "variantes.csv")
            prep.variantes = cible / "variantes.csv"

    for nom, texte in textes_cctp[:1]:
        (cible / "CCTP_dossier.md").write_text(texte, encoding="utf-8")

    if prep.dpgf_fourni:
        with (cible / "DPGF_vierge.csv").open("w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, delimiter=";")
            w.writerow(["lot", "ref_cctp", "designation", "unite", "quantite", "prix_unitaire"])
            for a in prep.dpgf_fourni:
                w.writerow([a.lot, a.ref_cctp, a.designation, a.unite,
                            "" if a.quantite is None else a.quantite,
                            "" if a.prix_unitaire is None else a.prix_unitaire])

    if not prep.a_quantitatif:
        (cible / "plans_releves.csv").write_text(
            "batiment;element_id;niveau;categorie;designation;surface_m2;lineaire_ml;"
            "hauteur_m;nb_unites;nb_ouvertures;surface_ouvertures_m2\n", encoding="utf-8")

    if prep.projet_json is None:
        nom_projet = next((p.nom for p in prep.pieces if p.type == "cctp"), "Dossier televerse")
        projet = {
            "code": "DCE-" + re.sub(r"\W+", "-", Path(source).name)[:24].upper(),
            "nom": f"{Path(source).name} - {nom_projet}",
            "phase": phase,
            "devise": "EUR",
            "date_reference": __import__("datetime").date.today().isoformat(),
            "moa": "non renseigne",
            "batiments": [{"code": "A", "libelle": "Batiment A",
                           "surface_plancher_m2": 0, "surface_habitable_m2": 0,
                           "nb_logements": 0}],
            "coefficients": {"frais_generaux_pct": 12.0, "marge_pct": 6.0, "tva_pct": 20.0},
            "hypotheses": {
                "taux_perte_par_defaut_pct": 5.0,
                "deduire_ouvertures": True,
                "seuil_confiance_validation": 0.75,
                "surface_plancher_origine": "non fournie : le ratio EUR/m2 sera signale indisponible",
            },
            "bareme_incertitude": {"APS": 15.0, "APD": 10.0, "DCE": 5.0},
        }
        (cible / "projet.json").write_text(json.dumps(projet, ensure_ascii=False, indent=2),
                                           encoding="utf-8")
        prep.projet_json = cible / "projet.json"

    if not textes_cctp:
        prep.avertissements.append(
            "aucun CCTP lisible : fournir le CCTP en .md/.txt, ou un PDF avec couche texte")
    return prep
