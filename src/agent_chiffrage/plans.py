"""Relevé sur plans : annoter un PDF de plans, puis en tirer une note de caractéristiques.

Le principe
-----------
Un plan est affiché page par page. Sur ce plan, l'économiste **dessine** ce qu'il relève :

  - des **pièces** (rectangle ou polygone) : surface et périmètre en découlent ;
  - des **linéaires** (polylignes) : cloisons, gaines, allèges, réseaux ;
  - des **ouvertures** posées sur une pièce : portes et fenêtres (largeur, hauteur) ;
  - des **points** d'équipement : prises, luminaires, sanitaires, bouches de ventilation.

Chaque pièce reçoit un **type de local** (bureau, sanitaire, dortoir, circulation, local
technique…), une hauteur, et des revêtements. Le module en déduit les caractéristiques
(surfaces de sol, de murs et de plafond, linéaires de plinthes, nombre d'ouvertures) puis
les **besoins process** : ce qu'il faut chiffrer pour que le local soit « complet » — sol,
peinture ou faïence, plafond, plinthes, éclairage, prises, sanitaires, ventilation.

Ce que le module ne fait pas
---------------------------
- Il ne **devine** pas les pièces : la détection automatique propose des rectangles lus
  dans les tracés du PDF, l'économiste les valide, les corrige ou les supprime.
- Il ne remplace pas un métré réglementaire : les hauteurs, les épaisseurs et les
  soustractions d'ouvertures sont des **hypothèses explicites**, écrites dans la note.
- Il n'appelle aucun service externe : le PDF est lu localement (PyMuPDF), la page est
  rendue localement, les annotations sont enregistrées dans le dossier.
"""

from __future__ import annotations

import csv
import json
import math
import re
from dataclasses import dataclass, field
from pathlib import Path

from . import metres_validation as visa
from .core import num

# --------------------------------------------------------------------------- #
# Dépendance optionnelle : rendu et lecture des PDF
# --------------------------------------------------------------------------- #
try:  # pragma: no cover - dépend de l'environnement
    import pymupdf as _fitz  # type: ignore
    DISPONIBLE = True
except Exception:  # pragma: no cover
    try:
        import fitz as _fitz  # type: ignore
        DISPONIBLE = True
    except Exception:
        _fitz = None
        DISPONIBLE = False

EXTENSIONS_PLAN = (".pdf", ".png", ".jpg", ".jpeg")
DPI_DEFAUT = 150
MARGE_DETECTION = 0.12          # une pièce n'occupe jamais toute la page
ECHELLES_COURANTES = (20, 25, 33, 50, 75, 100, 125, 150, 200, 250, 500)

# --------------------------------------------------------------------------- #
# Référentiels de saisie
# --------------------------------------------------------------------------- #
TYPES_LOCAUX: dict[str, dict] = {
    "bureau":            {"libelle": "Bureau / administration", "eclairage_m2": 10, "prises": 4,
                          "ventilation": False, "sanitaire": False, "point_eau": False,
                          "plinthes": True,  "revetement_murs": "peinture", "plafond": "dalle"},
    "accueil":           {"libelle": "Hall d'accueil",           "eclairage_m2": 12, "prises": 2,
                          "ventilation": False, "sanitaire": False, "point_eau": False,
                          "plinthes": True,  "revetement_murs": "peinture", "plafond": "dalle"},
    "salle_jeux":        {"libelle": "Salle de jeux / activité", "eclairage_m2": 10, "prises": 4,
                          "ventilation": True,  "sanitaire": False, "point_eau": True,
                          "plinthes": True,  "revetement_murs": "peinture", "plafond": "dalle"},
    "dortoir":           {"libelle": "Dortoir / sieste",         "eclairage_m2": 14, "prises": 2,
                          "ventilation": True,  "sanitaire": False, "point_eau": False,
                          "plinthes": True,  "revetement_murs": "peinture", "plafond": "dalle"},
    "sanitaire":         {"libelle": "Sanitaire",                "eclairage_m2": 6,  "prises": 1,
                          "ventilation": True,  "sanitaire": True,  "point_eau": True,
                          "plinthes": False, "revetement_murs": "faience", "plafond": "dalle"},
    "cuisine":           {"libelle": "Cuisine / office",         "eclairage_m2": 8,  "prises": 6,
                          "ventilation": True,  "sanitaire": True,  "point_eau": True,
                          "plinthes": False, "revetement_murs": "faience", "plafond": "dalle"},
    "circulation":       {"libelle": "Circulation / couloir",    "eclairage_m2": 12, "prises": 1,
                          "ventilation": False, "sanitaire": False, "point_eau": False,
                          "plinthes": True,  "revetement_murs": "peinture", "plafond": "dalle"},
    "escalier":          {"libelle": "Escalier",                 "eclairage_m2": 10, "prises": 0,
                          "ventilation": False, "sanitaire": False, "point_eau": False,
                          "plinthes": False, "revetement_murs": "peinture", "plafond": "aucun"},
    "local_technique":   {"libelle": "Local technique",          "eclairage_m2": 8,  "prises": 2,
                          "ventilation": True,  "sanitaire": False, "point_eau": False,
                          "plinthes": False, "revetement_murs": "aucun",    "plafond": "aucun"},
    "stockage":          {"libelle": "Stockage / rangement",     "eclairage_m2": 12, "prises": 1,
                          "ventilation": False, "sanitaire": False, "point_eau": False,
                          "plinthes": True,  "revetement_murs": "peinture", "plafond": "aucun"},
    "exterieur":         {"libelle": "Espace extérieur",          "eclairage_m2": 40, "prises": 0,
                          "ventilation": False, "sanitaire": False, "point_eau": True,
                          "plinthes": False, "revetement_murs": "aucun",    "plafond": "aucun"},
}

REVETEMENTS_SOL = {
    "souple": "Revêtement de sol souple (PVC)", "carrelage": "Carrelage",
    "beton": "Béton ciré / quartzé", "parquet": "Parquet", "resine": "Résine",
    "aucun": "Pas de revêtement",
}
REVETEMENTS_MURS = {
    "peinture": "Peinture", "faience": "Faïence", "enduit": "Enduit",
    "panneau": "Panneau mural", "aucun": "Pas de revêtement",
}
REVETEMENTS_PLAFOND = {
    "dalle": "Faux plafond en dalles", "platre": "Plâtre peint",
    "suspendu": "Plafond suspendu acoustique", "aucun": "Pas de plafond",
}
EQUIPEMENTS = {
    "prise": "Prise de courant", "luminaire": "Point lumineux", "sanitaire": "Appareil sanitaire",
    "point_eau": "Point d'eau", "vmc": "Bouche de ventilation", "chauffage": "Émetteur de chauffage",
}
LOTS_BESOINS = {
    "sol": "11", "plinthes": "11", "murs": "12", "plafond": "09",
    "eclairage": "15", "prises": "15", "sanitaire": "13", "point_eau": "13",
    "ventilation": "13", "chauffage": "13",
}

HAUTEUR_DEFAUT = 2.50
HAUTEUR_PORTE = 2.04
HAUTEUR_FENETRE = 1.25


# --------------------------------------------------------------------------- #
# Géométrie (les points sont en pixels de l'image rendue)
# --------------------------------------------------------------------------- #
def aire_polygone(points: list[list[float]], px_par_metre: float) -> float:
    """Surface en m² (formule du lacet). Le polygone est supposé simple."""
    if len(points) < 3 or px_par_metre <= 0:
        return 0.0
    aire = 0.0
    for i, (x1, y1) in enumerate(points):
        x2, y2 = points[(i + 1) % len(points)]
        aire += x1 * y2 - x2 * y1
    return abs(aire) / 2.0 / (px_par_metre ** 2)


def perimetre_polygone(points: list[list[float]], px_par_metre: float) -> float:
    if len(points) < 2 or px_par_metre <= 0:
        return 0.0
    total = 0.0
    for i, (x1, y1) in enumerate(points):
        x2, y2 = points[(i + 1) % len(points)]
        total += math.hypot(x2 - x1, y2 - y1)
    return total / px_par_metre


def longueur_polyligne(points: list[list[float]], px_par_metre: float) -> float:
    if len(points) < 2 or px_par_metre <= 0:
        return 0.0
    return sum(math.hypot(b[0] - a[0], b[1] - a[1])
               for a, b in zip(points, points[1:])) / px_par_metre


# --------------------------------------------------------------------------- #
# Modèle d'annotation
# --------------------------------------------------------------------------- #
@dataclass
class Ouverture:
    type: str = "porte"             # porte | fenetre | baie | trappe
    largeur: float = 0.90
    hauteur: float = HAUTEUR_PORTE
    nom: str = ""

    @property
    def surface(self) -> float:
        return round(self.largeur * self.hauteur, 4)


@dataclass
class Local:
    id: str
    nom: str
    type: str = "bureau"
    points: list[list[float]] = field(default_factory=list)
    hauteur: float = HAUTEUR_DEFAUT
    sol: str = "souple"
    murs: str = "peinture"
    plafond: str = "dalle"
    plinthes: bool = True
    ouvertures: list[Ouverture] = field(default_factory=list)
    equipements: dict[str, int] = field(default_factory=dict)
    commentaire: str = ""
    # valeur retenue par l'économiste quand elle diffère du calcul : {grandeur: {valeur, motif}}
    corrections: dict[str, dict] = field(default_factory=dict)
    # visa apposé sur une valeur : {grandeur: {valeur, par, le}}
    validation: dict[str, dict] = field(default_factory=dict)


@dataclass
class Lineaire:
    id: str
    nom: str
    type: str = "cloison"           # cloison | gaine | allee | reseau | autre
    points: list[list[float]] = field(default_factory=list)
    hauteur: float = HAUTEUR_DEFAUT
    commentaire: str = ""


@dataclass
class Caracteristiques:
    """Tout ce qu'un local annoté permet de calculer, sans hypothèse cachée."""
    surface_sol: float = 0.0
    perimetre: float = 0.0
    lineaire_ouvertures_portes: float = 0.0
    lineaire_ouvertures_fenetres: float = 0.0
    surface_ouvertures: float = 0.0
    lineaire_murs: float = 0.0
    surface_murs_brute: float = 0.0
    surface_murs: float = 0.0
    surface_plafond: float = 0.0
    lineaire_plinthes: float = 0.0
    volume: float = 0.0
    nb_portes: int = 0
    nb_fenetres: int = 0
    base_plinthes: str = "périmètre"

    def as_dict(self) -> dict:
        return {k: (round(v, 3) if isinstance(v, float) else v)
                for k, v in self.__dict__.items()}


@dataclass
class Besoin:
    local_id: str
    local_nom: str
    lot: str
    besoin: str
    quantite: float
    unite: str
    regle: str
    couvert: bool = True

    def as_dict(self) -> dict:
        return {**self.__dict__, "quantite": round(self.quantite, 3)}


@dataclass
class AnnotationPlan:
    plan: str
    page: int = 0
    echelle: float = 0.0                    # pixels par mètre réel
    echelle_source: str = ""
    largeur_px: int = 0
    hauteur_px: int = 0
    locaux: list[Local] = field(default_factory=list)
    lineaires: list[Lineaire] = field(default_factory=list)
    notes: str = ""

    @property
    def renseignee(self) -> bool:
        return bool(self.locaux or self.lineaires) and self.echelle > 0


# --------------------------------------------------------------------------- #
# Sérialisation
# --------------------------------------------------------------------------- #
def local_depuis_dict(d: dict) -> Local:
    return Local(
        id=str(d.get("id") or ""),
        nom=str(d.get("nom") or "Local"),
        type=str(d.get("type") or "bureau"),
        points=[[float(p[0]), float(p[1])] for p in (d.get("points") or [])],
        hauteur=float(d.get("hauteur") or HAUTEUR_DEFAUT),
        sol=str(d.get("sol") or "souple"),
        murs=str(d.get("murs") or "peinture"),
        plafond=str(d.get("plafond") or "dalle"),
        plinthes=bool(d.get("plinthes", True)),
        ouvertures=[Ouverture(type=str(o.get("type") or "porte"),
                             largeur=float(o.get("largeur") or 0.9),
                             hauteur=float(o.get("hauteur") or HAUTEUR_PORTE),
                             nom=str(o.get("nom") or ""))
                    for o in (d.get("ouvertures") or [])],
        equipements={k: int(v) for k, v in (d.get("equipements") or {}).items()},
        commentaire=str(d.get("commentaire") or ""),
        corrections={str(k): {"valeur": v.get("valeur"), "motif": v.get("motif", "")}
                     for k, v in (d.get("corrections") or {}).items()},
        validation={str(k): {"valeur": v.get("valeur"), "par": v.get("par", ""),
                             "le": v.get("le", "")}
                    for k, v in (d.get("validation") or {}).items()},
    )


def annotation_depuis_dict(d: dict) -> AnnotationPlan:
    return AnnotationPlan(
        plan=str(d.get("plan") or ""),
        page=int(d.get("page") or 0),
        echelle=float(d.get("echelle") or 0.0),
        echelle_source=str(d.get("echelle_source") or ""),
        largeur_px=int(d.get("largeur_px") or 0),
        hauteur_px=int(d.get("hauteur_px") or 0),
        locaux=[local_depuis_dict(x) for x in (d.get("locaux") or [])],
        lineaires=[Lineaire(id=str(x.get("id") or ""), nom=str(x.get("nom") or "Linéaire"),
                            type=str(x.get("type") or "cloison"),
                            points=[[float(p[0]), float(p[1])] for p in (x.get("points") or [])],
                            hauteur=float(x.get("hauteur") or HAUTEUR_DEFAUT),
                            commentaire=str(x.get("commentaire") or ""))
                   for x in (d.get("lineaires") or [])],
        notes=str(d.get("notes") or ""),
    )


# --------------------------------------------------------------------------- #
# Dossier de plans
# --------------------------------------------------------------------------- #
def dossier_plans(dossier_dce: Path) -> Path:
    return Path(dossier_dce) / "plans"


def plans_du_dossier(dossier_dce: Path) -> list[Path]:
    base = dossier_plans(dossier_dce)
    if not base.exists():
        return []
    return sorted(p for p in base.rglob("*") if p.suffix.lower() in EXTENSIONS_PLAN
                  and p.is_file())


def dossier_annotations(dossier_dce: Path) -> Path:
    return Path(dossier_dce) / "annotations"


def chemin_annotation(dossier_dce: Path, plan: Path | str, page: int) -> Path:
    nom = Path(plan).stem
    return dossier_annotations(dossier_dce) / f"{nom}_p{int(page) + 1}.json"


def enregistrer_annotation(dossier_dce: Path, annotation: AnnotationPlan) -> Path:
    chemin = chemin_annotation(dossier_dce, annotation.plan, annotation.page)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    charge = {
        "plan": annotation.plan, "page": annotation.page,
        "echelle": round(annotation.echelle, 4),
        "echelle_source": annotation.echelle_source,
        "largeur_px": annotation.largeur_px, "hauteur_px": annotation.hauteur_px,
        "notes": annotation.notes,
        "locaux": [{
            "id": l.id, "nom": l.nom, "type": l.type, "points": l.points,
            "hauteur": l.hauteur, "sol": l.sol, "murs": l.murs, "plafond": l.plafond,
            "plinthes": l.plinthes,
            "ouvertures": [o.__dict__ for o in l.ouvertures],
            "equipements": l.equipements, "commentaire": l.commentaire,
            "corrections": l.corrections, "validation": l.validation,
        } for l in annotation.locaux],
        "lineaires": [{
            "id": x.id, "nom": x.nom, "type": x.type, "points": x.points,
            "hauteur": x.hauteur, "commentaire": x.commentaire,
        } for x in annotation.lineaires],
    }
    chemin.write_text(json.dumps(charge, ensure_ascii=False, indent=1), encoding="utf-8")
    return chemin


def charger_annotations(dossier_dce: Path) -> list[AnnotationPlan]:
    base = dossier_annotations(dossier_dce)
    if not base.exists():
        return []
    sorties = []
    for fichier in sorted(base.glob("*.json")):
        try:
            sorties.append(annotation_depuis_dict(json.loads(fichier.read_text(encoding="utf-8"))))
        except Exception:
            continue
    return sorties


# --------------------------------------------------------------------------- #
# Lecture du PDF
# --------------------------------------------------------------------------- #
@dataclass
class PagePlan:
    plan: str
    page: int
    nb_pages: int
    largeur_px: int
    hauteur_px: int
    echelle_lue: str = ""
    px_par_metre: float = 0.0
    texte: list[dict] = field(default_factory=list)
    propositions: list[dict] = field(default_factory=list)


def _regex_echelle(texte: str) -> str:
    """Cherche « 1/100 », « 1:100 », « échelle 1 / 50 » dans le texte du plan."""
    for motif in (r"1\s*[/:]\s*(\d{1,3})", r"[eé]chelle\s*[:=]?\s*1\s*[/:]\s*(\d{1,3})"):
        m = re.search(motif, texte, re.IGNORECASE)
        if m:
            valeur = int(m.group(1))
            if valeur in ECHELLES_COURANTES or 10 <= valeur <= 1000:
                return f"1/{valeur}"
    return ""


def px_par_metre_depuis_echelle(echelle: str, dpi: int) -> float:
    """1 m réel = 1/échelle m papier ; 1 m papier = dpi/0,0254 pixels."""
    m = re.search(r"[/:]\s*(\d+)", echelle or "")
    if not m:
        return 0.0
    denominateur = int(m.group(1))
    if denominateur <= 0:
        return 0.0
    return (dpi / 0.0254) / denominateur


def analyser_page(chemin: Path, page: int = 0, dpi: int = DPI_DEFAUT,
                  detecter: bool = True) -> PagePlan:
    """Ouvre une page de plan, lit son échelle, son texte et propose des pièces."""
    chemin = Path(chemin)
    if not DISPONIBLE:
        return PagePlan(plan=chemin.name, page=page, nb_pages=1,
                        largeur_px=0, hauteur_px=0)
    if chemin.suffix.lower() != ".pdf":
        return PagePlan(plan=chemin.name, page=0, nb_pages=1,
                        largeur_px=0, hauteur_px=0)
    doc = _fitz.open(chemin)
    nb = doc.page_count
    page = max(0, min(page, nb - 1))
    p = doc[page]
    facteur = dpi / 72.0
    plan = PagePlan(plan=chemin.name, page=page, nb_pages=nb,
                    largeur_px=int(round(p.rect.width * facteur)),
                    hauteur_px=int(round(p.rect.height * facteur)))

    # --- texte, positionné en pixels de l'image rendue
    blocs = p.get_text("dict")
    for bloc in blocs.get("blocks", []):
        for ligne in bloc.get("lines", []):
            for span in ligne.get("spans", []):
                contenu = (span.get("text") or "").strip()
                if not contenu:
                    continue
                x0, y0, x1, y1 = span["bbox"]
                plan.texte.append({
                    "texte": contenu,
                    "x": round(x0 * facteur, 1), "y": round(y0 * facteur, 1),
                    "w": round((x1 - x0) * facteur, 1), "h": round((y1 - y0) * facteur, 1),
                })
    plan.echelle_lue = _regex_echelle(" ".join(t["texte"] for t in plan.texte))
    plan.px_par_metre = px_par_metre_depuis_echelle(plan.echelle_lue, dpi)
    if detecter and plan.px_par_metre:
        plan.propositions = _proposer_pieces(p, facteur, plan)
    doc.close()
    return plan


def _proposer_pieces(page, facteur: float, plan: PagePlan) -> list[dict]:
    """Propose les contours fermés rectangulaires lus dans les tracés du PDF.

    Ce ne sont que des **propositions** : l'économiste les accepte, les renomme ou les
    supprime. Un contour est retenu s'il est fermé, de taille plausible pour un local et
    s'il contient un texte (nom de pièce). Les doublons (contours imbriqués) sont écartés.
    """
    ppm = plan.px_par_metre
    if ppm <= 0:
        return []
    largeur_page = plan.largeur_px
    hauteur_page = plan.hauteur_px
    candidats: list[dict] = []
    try:
        dessins = page.get_drawings()
    except Exception:
        return []
    for dessin in dessins:
        rect = dessin.get("rect")
        if rect is None:
            continue
        x0, y0 = rect.x0 * facteur, rect.y0 * facteur
        x1, y1 = rect.x1 * facteur, rect.y1 * facteur
        largeur, hauteur = (x1 - x0) / ppm, (y1 - y0) / ppm
        if largeur < 0.8 or hauteur < 0.8 or largeur > 60 or hauteur > 60:
            continue
        if (x1 - x0) > (1 - MARGE_DETECTION) * largeur_page and \
           (y1 - y0) > (1 - MARGE_DETECTION) * hauteur_page:
            continue
        etiquette = ""
        for span in plan.texte:
            cx, cy = span["x"] + span["w"] / 2, span["y"] + span["h"] / 2
            if x0 <= cx <= x1 and y0 <= cy <= y1:
                etiquette = span["texte"]
                break
        if not etiquette:
            continue
        candidats.append({
            "points": [[round(x0, 1), round(y0, 1)], [round(x1, 1), round(y0, 1)],
                       [round(x1, 1), round(y1, 1)], [round(x0, 1), round(y1, 1)]],
            "nom": etiquette[:60],
            "surface": round(largeur * hauteur, 2),
        })
    # dédoublonnage : on garde le plus petit contour quand deux se contiennent
    retenus: list[dict] = []
    for c in sorted(candidats, key=lambda d: d["surface"]):
        xs = [p[0] for p in c["points"]]
        ys = [p[1] for p in c["points"]]
        if any(r["points"][0][0] <= min(xs) and r["points"][0][1] <= min(ys)
               and r["points"][2][0] >= max(xs) and r["points"][2][1] >= max(ys)
               for r in retenus):
            continue
        retenus.append(c)
    return retenus[:60]


def rendre_png(chemin: Path, page: int = 0, dpi: int = DPI_DEFAUT) -> bytes:
    """Rend une page de PDF (ou renvoie une image telle quelle) en PNG."""
    chemin = Path(chemin)
    if not DISPONIBLE:
        raise RuntimeError("PyMuPDF n'est pas installé : pip install pymupdf")
    if chemin.suffix.lower() != ".pdf":
        return chemin.read_bytes()
    doc = _fitz.open(chemin)
    page = max(0, min(page, doc.page_count - 1))
    pix = doc[page].get_pixmap(dpi=dpi)
    donnees = pix.tobytes("png")
    doc.close()
    return donnees


# --------------------------------------------------------------------------- #
# Calculs
# --------------------------------------------------------------------------- #
def caracteristiques(local: Local, px_par_metre: float) -> Caracteristiques:
    """Caractéristiques d'un local, avec les hypothèses explicitement posées."""
    c = Caracteristiques()
    c.surface_sol = aire_polygone(local.points, px_par_metre)
    c.perimetre = perimetre_polygone(local.points, px_par_metre)
    c.volume = c.surface_sol * local.hauteur

    portes = [o for o in local.ouvertures if o.type in {"porte", "trappe"}]
    fenetres = [o for o in local.ouvertures if o.type in {"fenetre", "baie"}]
    c.nb_portes, c.nb_fenetres = len(portes), len(fenetres)
    c.lineaire_ouvertures_portes = sum(o.largeur for o in portes)
    c.lineaire_ouvertures_fenetres = sum(o.largeur for o in fenetres)
    c.surface_ouvertures = sum(o.surface for o in local.ouvertures)

    # murs : périmètre moins la largeur des ouvertures, fois la hauteur
    c.lineaire_murs = max(0.0, c.perimetre - c.lineaire_ouvertures_portes
                          - c.lineaire_ouvertures_fenetres)
    c.surface_murs_brute = c.perimetre * local.hauteur
    c.surface_murs = max(0.0, c.surface_murs_brute - c.surface_ouvertures)

    # plafond : la surface au sol, sauf si le local est déclaré sans plafond
    c.surface_plafond = 0.0 if local.plafond == "aucun" else c.surface_sol

    # plinthes : développement du périmètre moins les portes ; en sanitaire et local
    # technique il n'y a pas de plinthe, et le plan peut le dire aussi
    if local.plinthes and c.perimetre > 0:
        c.lineaire_plinthes = max(0.0, c.perimetre - c.lineaire_ouvertures_portes)
        c.base_plinthes = "périmètre − portes"
    else:
        c.base_plinthes = "non applicable"
    return c


def _equipement(local: Local, cle: str) -> int:
    return int((local.equipements or {}).get(cle, 0) or 0)


def besoins_process(local: Local, c: Caracteristiques) -> list[Besoin]:
    """Ce qu'il faut chiffrer pour que le local soit complet, et ce qui manque."""
    regles = TYPES_LOCAUX.get(local.type, TYPES_LOCAUX["bureau"])
    besoins: list[Besoin] = []

    def ajoute(lot: str, besoin: str, quantite: float, unite: str, regle: str,
               couvert: bool = True) -> None:
        if quantite <= 0:
            return
        besoins.append(Besoin(local.id, local.nom, lot, besoin, quantite, unite, regle, couvert))

    if local.sol != "aucun" and c.surface_sol > 0:
        ajoute(LOTS_BESOINS["sol"], f"Revêtement de sol — {REVETEMENTS_SOL.get(local.sol, local.sol)}",
               c.surface_sol, "m2", "surface du local relevée sur le plan")

    if local.murs != "aucun" and c.surface_murs > 0:
        libelle = REVETEMENTS_MURS.get(local.murs, local.murs)
        if local.murs == "faience":
            hauteur_faience = min(local.hauteur, 1.80)
            ajoute(LOTS_BESOINS["murs"], "Faïence murale",
                   c.lineaire_murs * hauteur_faience, "m2",
                   f"linéaire de murs × hauteur de faïence {num(hauteur_faience)} m")
            reste = max(0.0, local.hauteur - hauteur_faience)
            if reste > 0.05:
                ajoute(LOTS_BESOINS["murs"], "Peinture au-dessus de la faïence",
                       c.lineaire_murs * reste, "m2",
                       "linéaire de murs × hauteur restante")
        else:
            ajoute(LOTS_BESOINS["murs"], f"Murs — {libelle}", c.surface_murs, "m2",
                   "surface de murs moins les ouvertures")

    if local.plafond != "aucun" and c.surface_plafond > 0:
        ajoute(LOTS_BESOINS["plafond"],
               f"Plafond — {REVETEMENTS_PLAFOND.get(local.plafond, local.plafond)}",
               c.surface_plafond, "m2", "surface du local")

    if local.plinthes and c.lineaire_plinthes > 0:
        ajoute(LOTS_BESOINS["plinthes"], "Plinthes", c.lineaire_plinthes, "ml",
               "périmètre moins les portes")

    # --- utilités : ce que le local consomme, et ce qui doit être vérifié
    if c.surface_sol > 0:
        mini = max(1, math.ceil(c.surface_sol / regles["eclairage_m2"]))
        declare = _equipement(local, "luminaire")
        ajoute(LOTS_BESOINS["eclairage"], "Points lumineux (règle de dimensionnement)",
               mini, "u", f"1 point par {regles['eclairage_m2']} m²",
               couvert=declare >= mini)
    declare_prises = _equipement(local, "prise")
    if regles["prises"] > 0:
        minimum = regles["prises"] + max(0, math.ceil((c.surface_sol - 15) / 15))
        ajoute(LOTS_BESOINS["prises"], "Prises de courant (règle de dimensionnement)",
               minimum, "u",
               f"dotation de base {regles['prises']} + 1 par tranche de 15 m² au-delà de 15 m²",
               couvert=declare_prises >= minimum)
    if regles["sanitaire"]:
        ajoute(LOTS_BESOINS["sanitaire"], "Appareils sanitaires", 1, "ens",
               "sanitaire déclaré au plan", couvert=_equipement(local, "sanitaire") > 0)
    if regles["point_eau"]:
        ajoute(LOTS_BESOINS["point_eau"], "Point d'eau", 1, "u",
               "local déclaré avec point d'eau", couvert=_equipement(local, "point_eau") > 0)
    if regles["ventilation"]:
        ajoute(LOTS_BESOINS["ventilation"], "Bouche de ventilation", 1, "u",
               "ventilation exigée pour ce type de local",
               couvert=_equipement(local, "vmc") > 0)
    if local.murs == "faience" or local.type in {"sanitaire", "cuisine"}:
        besoins.append(Besoin(local.id, local.nom, "13", "Siphon de sol", 1, "u",
                              "local humide : à vérifier avec le lot plomberie", False))
    return besoins


def totaux_par_lot(besoins: list[Besoin]) -> dict[str, dict[str, float]]:
    totaux: dict[str, dict[str, float]] = {}
    for b in besoins:
        lot = totaux.setdefault(b.lot, {})
        lot[b.unite] = round(lot.get(b.unite, 0.0) + b.quantite, 2)
    return totaux


# --------------------------------------------------------------------------- #
# Note de caractéristiques
# --------------------------------------------------------------------------- #
def synthese(annotations: list[AnnotationPlan]) -> dict:
    """Agrège les pages annotées, **sur les valeurs retenues** (corrigées puis validées).

    Les besoins sont recalculés après application des valeurs retenues : une surface corrigée
    à la main change la peinture, les plinthes et les dotations qui en découlent.
    """
    locaux: list[tuple[AnnotationPlan, Local, Caracteristiques]] = []
    valeurs_par_local: dict[tuple[str, int, str], dict] = {}
    besoins: list[Besoin] = []
    lineaires = []
    for a in annotations:
        for l in a.locaux:
            c = caracteristiques(l, a.echelle)
            retenues = visa.valeurs(l, a.echelle, c)
            visa.appliquer_retenues(c, retenues)
            valeurs_par_local[(a.plan, a.page, l.id)] = retenues
            locaux.append((a, l, c))
            besoins.extend(besoins_process(l, c))
        for x in a.lineaires:
            lineaires.append((a, x, longueur_polyligne(x.points, a.echelle)))
    return {
        "annotations": len(annotations),
        "locaux": locaux,
        "valeurs": valeurs_par_local,
        "besoins": besoins,
        "lineaires": lineaires,
        "surface_totale": round(sum(c.surface_sol for _, _, c in locaux), 2),
        "besoins_manquants": [b for b in besoins if not b.couvert],
        "par_lot": totaux_par_lot([b for b in besoins if b.couvert]),
        "validation": visa.synthese_validation(annotations),
    }


def _tableau(entetes: list[str], lignes: list[list[str]], aligne: list[str] | None = None) -> str:
    aligne = aligne or ["l"] * len(entetes)
    def cellule(texte: str, a: str) -> str:
        return f" {texte} " if a == "l" else f" {texte} |" if False else f" {texte} "
    tete = "|" + "|".join(f" {e} " for e in entetes) + "|"
    sep = "|" + "|".join(":--" if a == "l" else "--:" for a in aligne) + "|"
    corps = ["|" + "|".join(cellule(c, a) for c, a in zip(ligne, aligne)) + "|"
             for ligne in lignes]
    return "\n".join([tete, sep, *corps])


def ecrire_note(chemin: Path, annotations: list[AnnotationPlan], dossier_nom: str = "",
                comparaison: list[dict] | None = None) -> Path:
    """Note de caractéristiques : tout ce qui a été signalé sur les plans, local par local."""
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    s = synthese(annotations)

    if not annotations:
        chemin.write_text(
            "# Note de caractéristiques relevées sur plans\n\n"
            "Aucun plan annoté pour ce dossier.\n\n"
            "## Comment en produire une\n\n"
            "1. Déposer les plans dans `plans/` (PDF, PNG ou JPG).\n"
            "2. Ouvrir `/plans`, choisir le dossier puis la page.\n"
            "3. Calibrer l'échelle, dessiner les pièces et les linéaires, renseigner types, "
            "hauteurs, revêtements et équipements.\n"
            "4. Enregistrer : cette note est réécrite à chaque enregistrement.\n", encoding="utf-8")
        return chemin

    lignes: list[str] = []
    a = lignes.append
    a("# Note de caractéristiques relevées sur plans")
    a("")
    a(f"Dossier : **{dossier_nom or '—'}** · {s['annotations']} page(s) annotée(s) · "
      f"{len(s['locaux'])} local(aux) · surface relevée **{num(s['surface_totale'])} m²**.")
    a("")
    a("Cette note ne contient que ce qui a été **relevé et dessiné sur les plans**. "
      "Chaque quantité renvoie à un local et à une règle de calcul écrite ; rien n'est "
      "estimé au-delà.")
    a("")

    # --- 1. synthèse par local
    a("## 1. Caractéristiques par local")
    a("")
    entetes = ["Local", "Type", "Plan (page)", "Sol m²", "Murs m²", "Plafond m²",
               "Plinthes ml", "Portes", "Fenêtres", "État"]
    corps = []
    for ann, l, c in s["locaux"]:
        retenues = s["valeurs"].get((ann.plan, ann.page, l.id), {})
        corps.append([l.nom, TYPES_LOCAUX.get(l.type, {}).get("libelle", l.type),
                      f"{ann.plan} (p.{ann.page + 1})",
                      num(c.surface_sol), num(c.surface_murs), num(c.surface_plafond),
                      num(c.lineaire_plinthes), str(c.nb_portes), str(c.nb_fenetres),
                      visa.etat_local(retenues) if retenues else "à valider"])
    a(_tableau(entetes, corps, ["l", "l", "l", "r", "r", "r", "r", "r", "r", "l"]))
    a("")
    etat = s.get("validation") or {}
    if etat.get("total"):
        a(f"**État de validation** : {etat['validees']} grandeur(s) validée(s) sur "
          f"{etat['total']} ({num(etat['part_validee'], 1)} %). "
          + ("Le métré est entièrement validé." if etat.get("termine") else
             f"**{etat['reste_a_valider']} restent à valider** : tant que ce n'est pas fait, "
             "la note est un projet de relevé."))
        a("")

    # --- 2. détail par local
    a("## 2. Détail local par local")
    a("")
    for ann, l, c in s["locaux"]:
        a(f"### {l.nom} — {TYPES_LOCAUX.get(l.type, {}).get('libelle', l.type)}")
        a("")
        a(f"- Plan : `{ann.plan}`, page {ann.page + 1} · échelle {ann.echelle_source or 'calibrée'}"
          f" · hauteur sous plafond **{num(l.hauteur)} m**")
        a(f"- Sol : {REVETEMENTS_SOL.get(l.sol, l.sol)} · murs : "
          f"{REVETEMENTS_MURS.get(l.murs, l.murs)} · plafond : "
          f"{REVETEMENTS_PLAFOND.get(l.plafond, l.plafond)}")
        a(f"- Surface au sol **{num(c.surface_sol)} m²** · périmètre **{num(c.perimetre)} ml**"
          f" · volume {num(c.volume)} m³")
        retenues = s["valeurs"].get((ann.plan, ann.page, l.id), {})
        if retenues:
            a("")
            a(_tableau(["Grandeur", "Calculée", "Retenue", "Écart", "Motif", "Statut"],
                       [[v["libelle"], num(v["calculee"]), num(v["retenue"]),
                         num(v["ecart"]), v["motif"] or "—",
                         v["statut"] + (f" ({v['valide_par']}, {v['valide_le']})"
                                         if v["statut"] == "validée" and v["valide_par"] else "")]
                        for v in retenues.values()],
                       ["l", "r", "r", "r", "l", "l"]))
            a("")
        a(f"- Murs : {num(c.surface_murs)} m² nets (linéaire {num(c.lineaire_murs)} ml × "
          f"{num(l.hauteur)} m, moins {num(c.surface_ouvertures)} m² d'ouvertures)")
        if l.plinthes:
            a(f"- Plinthes : {num(c.lineaire_plinthes)} ml ({c.base_plinthes})")
        if l.ouvertures:
            detail = ", ".join(f"{o.type} {num(o.largeur)} × {num(o.hauteur)} m"
                               for o in l.ouvertures)
            a(f"- Ouvertures ({len(l.ouvertures)}) : {detail}")
        if l.equipements:
            detail = ", ".join(f"{EQUIPEMENTS.get(k, k).lower()} : {v}"
                               for k, v in sorted(l.equipements.items()) if v)
            if detail:
                a(f"- Équipements relevés : {detail}")
        if l.commentaire:
            a(f"- Commentaire : {l.commentaire}")
        a("")

    # --- 3. besoins process
    a("## 3. Besoins déduits, et ce qui manque encore")
    a("")
    if s["besoins_manquants"]:
        a("### 3.1 Points à lever")
        a("")
        corps = [[b.local_nom, b.lot, b.besoin, num(b.quantite), b.unite, b.regle]
                 for b in s["besoins_manquants"]]
        a(_tableau(["Local", "Lot", "Besoin", "Quantité", "Unité", "Pourquoi"],
                   corps, ["l", "l", "l", "r", "l", "l"]))
        a("")
        a("Un besoin « non couvert » ne veut pas dire qu'il est faux : il veut dire que le "
          "plan ne porte pas l'information (nombre de prises, appareil sanitaire, bouche de "
          "ventilation). C'est exactement la liste à envoyer au maître d'œuvre.")
        a("")
    a("### 3.2 Quantités consolidées par lot")
    a("")
    lignes_lot = []
    for lot, unites in sorted(s["par_lot"].items()):
        for unite, quantite in sorted(unites.items()):
            lignes_lot.append([lot, unite, num(quantite)])
    if lignes_lot:
        a(_tableau(["Lot (nomenclature)", "Unité", "Quantité"], lignes_lot, ["l", "l", "r"]))
    else:
        a("Aucun besoin consolidé.")
    a("")

    # --- 4. linéaires dessinés
    if s["lineaires"]:
        a("## 4. Linéaires relevés")
        a("")
        corps = [[x.nom, x.type, f"{a_.plan} (p.{a_.page + 1})", num(v)]
                 for a_, x, v in s["lineaires"]]
        a(_tableau(["Linéaire", "Nature", "Plan", "Longueur ml"], corps, ["l", "l", "l", "r"]))
        a("")

    # --- 5. le regard sur la DPGF (jamais une injection)
    if comparaison:
        a("## 5. Au regard de la DPGF — comparaison, jamais report")
        a("")
        a("Le métré relevé sur les plans est mis **en regard** des quantités de la DPGF du "
          "dossier. Rien n'est reporté automatiquement : un écart se discute, il ne se corrige "
          "pas tout seul.")
        a("")
        def _pct(ligne: dict) -> str:
            # sans quantité d'un côté, un pourcentage n'aurait pas de sens
            if ligne["ecart_pct"] is None or not ligne["dpgf"] or not ligne["releve"]:
                return "—"
            return num(ligne["ecart_pct"], 1) + " %"

        corps = [[l["lot"], l["unite"],
                  num(l["dpgf"]) if l["dpgf"] else "—",
                  num(l["releve"]) if l["releve"] else "—",
                  num(l["ecart"]) if (l["dpgf"] and l["releve"]) else "—",
                  _pct(l), l["statut"]] for l in comparaison]
        a(_tableau(["Lot", "Unité", "DPGF", "Relevé", "Écart", "Écart %", "Lecture"],
                   corps, ["l", "l", "r", "r", "r", "r", "l"]))
        a("")
        totaux = visa.totaux_regard(comparaison)
        a(f"{totaux['concordantes']} couple(s) lot/unité concordant(s) à {num(totaux['seuil'], 0)} %, "
          f"**{totaux['signalees']} à examiner**.")
        a("")

    # --- 6. hypothèses et limites
    a("## 6. Hypothèses de calcul, et ce que la note ne fait pas")
    a("")
    a("- La surface d'un local est la **surface du contour dessiné** (formule du lacet), "
      "pas la surface utile calculée selon la norme de mesurage : les cloisons ne sont pas "
      "déduites à l'intérieur du contour.")
    a("- Les murs sont calculés sur le **périmètre du contour**, moins la largeur des "
      "ouvertures, multiplié par la hauteur sous plafond déclarée.")
    a("- Les **plinthes** valent le périmètre moins les portes ; elles sont désactivées "
      "d'office en sanitaire, cuisine et local technique.")
    a("- La **faïence** est supposée monter à 1,80 m (ou à la hauteur du local si elle est "
      "plus basse) ; le reste du mur est compté en peinture.")
    a("- Les **règles de dotation** (1 point lumineux par 10 m², prises par type de local, "
      "ventilation des locaux humides) sont des règles de dimensionnement **internes au "
      "prototype** : elles servent à repérer les oublis, pas à remplacer les pièces écrites "
      "du DCE.")
    a("- La note **ne calcule pas** : les hauteurs de baies réelles, les épaisseurs de "
      "cloisons, les retombées de poutres, les gaines techniques, les réservations, ni les "
      "quantités de second œuvre qui dépendent d'un fabricant.")
    a("- Elle **ne remplace pas** le métré d'exécution : elle donne une base de discussion "
      "chiffrée, traçable local par local.")
    a("- Les grandeurs **corrigées** sont marquées comme telles, avec leur motif, et les "
      "grandeurs **validées** portent le nom et la date du visa. Une valeur modifiée après "
      "validation repasse en « à revalider » : aucun visa périmé n'est présenté comme valable.")
    a("- La comparaison avec la DPGF se fait **au total du lot et de l'unité** : apparier une "
      "ligne de DPGF et un local serait une supposition. Aucune quantité de la DPGF n'est "
      "modifiée par cette note.")
    a("")
    chemin.write_text("\n".join(lignes), encoding="utf-8")
    return chemin


def ecrire_csv_locaux(chemin: Path, annotations: list[AnnotationPlan]) -> Path:
    """Un local par ligne : la version tableur de la note."""
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    s = synthese(annotations)
    with chemin.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["plan", "page", "local_id", "nom", "type", "surface_m2", "perimetre_ml",
                    "hauteur_m", "surface_murs_m2", "surface_plafond_m2", "plinthes_ml",
                    "nb_portes", "nb_fenetres", "equipements", "commentaire"])
        for ann, l, c in s["locaux"]:
            w.writerow([ann.plan, ann.page + 1, l.id, l.nom, l.type,
                        num(c.surface_sol), num(c.perimetre), num(l.hauteur),
                        num(c.surface_murs), num(c.surface_plafond), num(c.lineaire_plinthes),
                        c.nb_portes, c.nb_fenetres,
                        " ".join(f"{k}={v}" for k, v in sorted(l.equipements.items()) if v),
                        l.commentaire])
    return chemin


def ecrire_releves(chemin: Path, annotations: list[AnnotationPlan],
                   batiment: str = "A") -> Path:
    """Export au format des relevés de plans, pour alimenter le métré du prototype."""
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    s = synthese(annotations)
    with chemin.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["batiment", "element_id", "niveau", "categorie", "designation",
                    "surface_m2", "lineaire_ml", "hauteur_m", "nb_unites", "nb_ouvertures",
                    "surface_ouvertures_m2"])
        for ann, l, c in s["locaux"]:
            niveau = Path(ann.plan).stem
            identifiant = re.sub(r"[^A-Za-z0-9_-]+", "-", l.nom).upper()[:24] or l.id
            w.writerow([batiment, f"LOC-{identifiant}", niveau, "local_sol", l.nom,
                        num(c.surface_sol, 4), 0, 0, 0, 0, 0])
            w.writerow([batiment, f"MUR-{identifiant}", niveau, "local_mur", l.nom,
                        0, 0, num(l.hauteur), 0, 0,
                        num(c.surface_ouvertures, 4)])
            w.writerow([batiment, f"PLAF-{identifiant}", niveau, "local_plafond", l.nom,
                        num(c.surface_plafond, 4), 0, 0, 0, 0, 0])
            w.writerow([batiment, f"PLINTHE-{identifiant}", niveau, "local_plinthe", l.nom,
                        0, num(c.lineaire_plinthes, 4), 0, 0, 0, 0])
            if c.nb_portes or c.nb_fenetres:
                w.writerow([batiment, f"OUV-{identifiant}", niveau, "ouvertures", l.nom,
                            0, 0, 0, c.nb_portes + c.nb_fenetres, c.nb_portes + c.nb_fenetres,
                            num(c.surface_ouvertures, 4)])
        for ann, x, longueur in s["lineaires"]:
            identifiant = re.sub(r"[^A-Za-z0-9_-]+", "-", x.nom).upper()[:24] or x.id
            w.writerow([batiment, f"LIN-{identifiant}", Path(ann.plan).stem, x.type, x.nom,
                        0, num(longueur, 4), 0, 0, 0, 0])
    return chemin


# --------------------------------------------------------------------------- #
# Contrôles de complétude (branchés dans le moteur de contrôles via execution)
# --------------------------------------------------------------------------- #
@dataclass
class AlerteReleve:
    """Meme forme que les alertes du moteur de controles, pour entrer dans l'analyse."""
    code: str
    gravite: str
    message: str
    cible: str = ""
    detail: str = ""


def alertes_releves(annotations: list[AnnotationPlan],
                    comparaison: list[dict] | None = None) -> list[AlerteReleve]:
    """Sept contrôles : ce qui empêche la note d'être exploitable, et ce qui reste à valider."""
    if not annotations:
        return []
    alertes: list[AlerteReleve] = []
    sans_echelle = [a for a in annotations if a.echelle <= 0]
    if sans_echelle:
        alertes.append(AlerteReleve(
            "C32", "bloquant",
            f"{len(sans_echelle)} page(s) annotée(s) sans échelle : les surfaces sont fausses. "
            f"Calibrer l'échelle sur le plan ({sans_echelle[0].plan}, p.{sans_echelle[0].page + 1}).",
            sans_echelle[0].plan,
            "Sans échelle, les pixels ne se convertissent pas en mètres : les surfaces "
            "seraient fausses. Utilisez l'outil « Calibrer » sur une cote connue du plan."))
    sans_hauteur = [l for a in annotations for l in a.locaux if l.hauteur <= 0]
    if sans_hauteur:
        alertes.append(AlerteReleve(
            "C33", "majeur",
            f"{len(sans_hauteur)} local(aux) sans hauteur sous plafond : la surface de murs ne "
            f"peut pas être calculée ({sans_hauteur[0].nom}).", sans_hauteur[0].nom,
            "Renseignez la hauteur sous plafond dans les propriétés du local : c'est elle qui "
            "transforme un périmètre en surface de murs."))
    sans_revetement = [l for a in annotations for l in a.locaux
                       if l.sol == "aucun" and l.murs == "aucun"]
    if sans_revetement:
        alertes.append(AlerteReleve(
            "C34", "majeur",
            f"{len(sans_revetement)} local(aux) sans revêtement déclaré (ni sol ni murs) : "
            f"aucun besoin process ne peut en être déduit ({sans_revetement[0].nom}).",
            sans_revetement[0].nom,
            "Choisissez au moins un revêtement de sol ou de murs : c'est ce qui déclenche les "
            "besoins (peinture, faïence, plinthes, plafond)."))
    non_utilisees = [l for a in annotations for l in a.locaux
                     if sum(int(v or 0) for v in (l.equipements or {}).values()) == 0]
    if non_utilisees:
        alertes.append(AlerteReleve(
            "C35", "information",
            f"{len(non_utilisees)} local(aux) sans aucun équipement relevé : les utilités "
            f"(éclairage, prises, sanitaires, ventilation) restent à chiffrer.",
            non_utilisees[0].nom,
            "Ce n'est pas une erreur : c'est la liste des équipements à relever sur le plan "
            "ou à confirmer avec le maître d'œuvre."))
    alertes.extend(visa.alertes(annotations))
    if comparaison:
        alertes.extend(visa.alertes_regard(comparaison))
    return alertes


# --------------------------------------------------------------------------- #
# Écriture complète (utilisée par l'exécution et par le service)
# --------------------------------------------------------------------------- #
def ecrire_livrables(sortie: Path, dossier_dce: Path, dossier_nom: str = "",
                     resultat=None) -> dict:
    """Note + tableurs + validation + regard sur la DPGF.

    `resultat` (le chiffrage du dossier) est facultatif : fourni, il permet la comparaison
    **au regard** ; absent, la note est produite sans elle, et le dit.
    """
    annotations = charger_annotations(dossier_dce)
    sortie = Path(sortie)
    synthese_dossier = synthese(annotations)
    comparaison = visa.comparer_dpgf(synthese_dossier, resultat) if resultat is not None else []
    chemins = {
        "note": ecrire_note(sortie / "note_plans.md", annotations, dossier_nom,
                            comparaison or None),
        "csv_locaux": ecrire_csv_locaux(sortie / "caracteristiques_locaux.csv", annotations),
    }
    if annotations:
        chemins["releves"] = ecrire_releves(sortie / "plans_releves_annotes.csv", annotations)
        chemins["metres_valides"] = visa.ecrire_metres_valides(
            sortie / "metres_valides.csv", annotations)
        chemins["journal_metres"] = visa.ecrire_journal(
            sortie / "journal_metres.json", annotations)
        if comparaison:
            chemins["comparaison"] = visa.ecrire_comparaison(
                sortie / "comparaison_metres_dpgf.csv", comparaison)
    return {"chemins": chemins, "annotations": annotations, "synthese": synthese_dossier,
            "comparaison": comparaison,
            "regard": visa.totaux_regard(comparaison) if comparaison else {}}


# --------------------------------------------------------------------------- #
# Plan de démonstration (fabriqué localement, signalé comme fictif)
# --------------------------------------------------------------------------- #
def generer_plan_demo(chemin: Path) -> Path:  # pragma: no cover - outil de démonstration
    """Fabrique un plan de démonstration RDC, à l'échelle 1/100, pour montrer l'outil.

    Ce plan est **fictif** : il ne représente aucun bâtiment réel. Il est dessiné ici pour
    que l'outil d'annotation soit démontrable sans diffuser les plans d'un vrai projet.
    """
    if not DISPONIBLE:
        raise RuntimeError("PyMuPDF n'est pas installé : pip install pymupdf")
    from pymupdf import Point as P, Rect as R  # local : dépendance optionnelle

    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    doc = _fitz.open()
    page = doc.new_page(width=1191, height=842)       # A3 paysage
    # échelle 1/50 : 1 m réel = 2 cm papier = 56,69 points ; le plan tient sur un A3
    m = lambda v: v * 56.6929                          # mètres réels -> points papier
    page.draw_rect(R(0, 0, 1191, 842), color=(1, 1, 1), fill=(1, 1, 1), width=0)
    page.draw_rect(R(20, 20, 1171, 822), color=(0.75, 0.78, 0.82), width=1)

    page.insert_text(P(40, 52), "CRÈCHE D'ARCIS-SUR-AUBE — LOT 02 — NIVEAU RDC",
                     fontsize=15, fontname="helv", color=(0.1, 0.12, 0.2))
    page.insert_text(P(40, 70), "PLAN DE DÉMONSTRATION FICTIF — Échelle 1/50 — "
                     "relevé de surfaces et d'utilités", fontsize=8.5,
                     fontname="helv", color=(0.35, 0.4, 0.5))

    # grille en mètres, origine à (80, 110)
    ox, oy = 80, 110
    def rect_m(x, y, w, h):
        return R(ox + m(x), oy + m(y), ox + m(x + w), oy + m(y + h))

    pieces = [
        (0.0, 0.0, 4.0, 3.0, "HALL"),
        (4.0, 0.0, 3.0, 3.0, "BUREAU"),
        (7.0, 0.0, 2.5, 2.0, "LOCAL TECH."),
        (0.0, 3.0, 12.0, 2.0, "CIRCULATION"),
        (0.0, 5.0, 8.0, 7.0, "SALLE DE JEUX"),
        (8.0, 5.0, 4.0, 4.0, "DORTOIR"),
        (8.0, 9.0, 4.0, 3.0, "SANITAIRES"),
        (12.0, 5.0, 4.0, 3.0, "CUISINE"),
        (12.0, 8.0, 4.0, 4.0, "RANGEMENT"),
    ]
    for x, y, w, h, nom in pieces:
        page.draw_rect(rect_m(x, y, w, h), color=(0.08, 0.1, 0.16), width=1.6)
        cx, cy = ox + m(x + w / 2), oy + m(y + h / 2)
        page.insert_text(P(cx - len(nom) * 2.4, cy), nom, fontsize=7, fontname="helv",
                         color=(0.15, 0.2, 0.3))
        page.insert_text(P(cx - 16, cy + 11), f"{w:.2f} x {h:.2f} m", fontsize=5.5,
                         fontname="helv", color=(0.45, 0.5, 0.6))

    # portes (arcs) et fenêtres (doubles traits) : dessinés pour lisibilité du plan
    def porte(x, y, cote="h"):
        if cote == "h":
            page.draw_line(P(ox + m(x), oy + m(y)), P(ox + m(x + 0.9), oy + m(y)),
                           color=(0.75, 0.2, 0.15), width=2.2)
        else:
            page.draw_line(P(ox + m(x), oy + m(y)), P(ox + m(x), oy + m(y + 0.9)),
                           color=(0.75, 0.2, 0.15), width=2.2)

    def fenetre(x, y, w):
        page.draw_line(P(ox + m(x), oy + m(y) - 1), P(ox + m(x + w), oy + m(y) - 1),
                       color=(0.1, 0.35, 0.75), width=2.6)
        page.draw_line(P(ox + m(x), oy + m(y) + 1), P(ox + m(x + w), oy + m(y) + 1),
                       color=(0.1, 0.35, 0.75), width=2.6)

    porte(1.5, 0.0); porte(4.0, 1.0, "v"); porte(10.0, 2.0); porte(0.0, 6.0, "v")
    porte(8.0, 6.5, "v"); porte(12.0, 6.0); porte(12.0, 9.5); porte(7.0, 0.0)
    fenetre(1.0, 0.0, 1.4); fenetre(2.6, 5.0, 1.6); fenetre(4.6, 5.0, 1.6)
    fenetre(9.0, 5.0, 1.2); fenetre(13.0, 5.0, 1.2); fenetre(10.0, 12.0, 1.0)

    # cotes et échelle graphique
    page.draw_line(P(ox, oy - 18), P(ox + m(12), oy - 18), color=(0.4, 0.45, 0.55), width=0.8)
    for i in range(0, 13, 2):
        page.draw_line(P(ox + m(i), oy - 24), P(ox + m(i), oy - 12),
                       color=(0.4, 0.45, 0.55), width=0.6)
        page.insert_text(P(ox + m(i) - 4, oy - 28), f"{i}", fontsize=5.5, fontname="helv",
                         color=(0.4, 0.45, 0.55))
    page.insert_text(P(ox + m(12) + 6, oy - 20), "m", fontsize=6, fontname="helv",
                     color=(0.4, 0.45, 0.55))

    page.insert_text(P(40, 790), "Plan fictif produit par l'agent économiste TCE pour la "
                     "démonstration de l'outil de relevé. Échelle 1/50.",
                     fontsize=7, fontname="helv", color=(0.5, 0.55, 0.62))
    doc.save(chemin)
    doc.close()
    return chemin
