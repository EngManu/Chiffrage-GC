"""Nomenclature de lots par défaut (0 à 17).

Un DCE n'arrive pas toujours découpé en lots : un CCTP unique, des articles numérotés sans
titre de lot, pas de colonne « lot » dans la DPGF. L'agent ne peut alors ni ventiler le
chiffrage, ni rapprocher les prix de la bibliothèque, ni présenter un cadre de lecture à
l'économiste.

Ce module applique donc la **nomenclature de référence** ci-dessous, mais seulement quand
le dossier n'apporte aucun découpage — jamais à la place d'un découpage existant :

| Code | Lot |
| :-- | :-- |
| 0 | Préparation et installation de chantier |
| 1 | Gros œuvre (y compris préparation et installation de chantier) |
| 2 | Fondations spéciales |
| 3 | Démolition |
| 4 | Charpente métallique |
| 5 | Couverture - étanchéité |
| 6 | Façades |
| 7 | Serrurerie |
| 8 | Menuiseries extérieures |
| 9 | Plâtrerie |
| 10 | Menuiseries intérieures - mobiliers |
| 11 | Revêtements de sols |
| 12 | Peinture |
| 13 | Plomberie / chauffage / ventilation (hors process) |
| 14 | Ascenseur |
| 15 | Électricité (hors process) |
| 16 | Incendie (hors process) |
| 17 | VRD & espaces verts |

L'attribution se fait par mots-clés sur la désignation et la description de l'article, du
plus spécifique au plus général. Un article que rien ne rattache n'est pas inventé : il
reste au lot « 99 — À RATTACHER » et l'analyse le signale.
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter

NOMENCLATURE_DEFAUT: dict[str, str] = {
    "00": "PRÉPARATION ET INSTALLATION DE CHANTIER",
    "01": "GROS ŒUVRE (y compris préparation et installation de chantier)",
    "02": "FONDATIONS SPÉCIALES",
    "03": "DÉMOLITION",
    "04": "CHARPENTE MÉTALLIQUE",
    "05": "COUVERTURE - ÉTANCHÉITÉ",
    "06": "FAÇADES",
    "07": "SERRURERIE",
    "08": "MENUISERIES EXTÉRIEURES",
    "09": "PLÂTRERIE",
    "10": "MENUISERIES INTÉRIEURES - MOBILIERS",
    "11": "REVÊTEMENTS DE SOLS",
    "12": "PEINTURE",
    "13": "PLOMBERIE / CHAUFFAGE / VENTILATION (hors process)",
    "14": "ASCENSEUR",
    "15": "ÉLECTRICITÉ (hors process)",
    "16": "INCENDIE (hors process)",
    "17": "VRD & ESPACES VERTS",
    "99": "À RATTACHER (nomenclature par défaut)",
}

# Du plus specifique au plus general : le premier lot dont un mot-cle apparait gagne.
MOTS_CLES: list[tuple[str, tuple[str, ...]]] = [
    ("00", ("installation de chantier", "cantonnement", "base vie", "cloture de chantier",
            "signalisation de chantier", "amenee et repli", "nettoyage de chantier",
            "preparation de chantier", "installation de chantier", "grues de chantier",
            "echafaudage de pied", "protection de chantier")),
    ("14", ("ascenseur", "monte-charge", "monte charge", "elevateur", "appareil elevateur")),
    ("16", ("incendie", "sprinkler", "desenfumage", "desenfumage", "ssi", "extincteur",
            "colonne seche", "colonne humide", "r.i.a", "ria")),
    ("15", ("electricite", "electrique", "courant fort", "courant faible", "eclairage",
            "luminaire", "appareillage electrique", "tableau divisionnaire", "gaine technique",
            "courants faibles", "gtd", "tgbt", "point lumineux", "points lumineux",
            "prise de courant", "prises de courant", "interrupteur", "cablage", "cable",
            "armoire electrique", "eclairage de securite")),
    ("13", ("plomberie", "chauffage", "ventilation", "sanitaire", "cvc", "climatisation",
            "eau chaude", "ecs", "chaudiere", "radiateur", "vmc", "split", "pompe a chaleur",
            "adduction d'eau", "evacuation des eaux usees", "alimentation en eau")),
    ("04", ("charpente metallique", "structure metallique", "ossature metallique",
            "poutre metallique", "ferme metallique", "profil metallique", "charpente acier")),
    ("07", ("serrurerie", "garde-corps", "garde corps", "grille de protection", "portail",
            "escalier metallique", "main courante", "ferronnerie", "cloture rigide",
            "portillon", "rideau metallique")),
    ("08", ("menuiserie exterieure", "menuiseries exterieures", "fenetre", "porte-fenetre",
            "baie vitree", "vitrage", "store", "volet", "bavette", "chassis",
            "mur rideau", "verriere")),
    ("05", ("couverture", "etancheite", "toiture", "zinguerie", "membrane", "noue",
            "gouttiere", "descente d'eau pluviale", "releve d'etancheite", "isolation de toiture",
            "complexe d'etancheite", "liteau", "chevron")),
    ("02", ("fondation speciale", "fondations speciales", "pieu", "micropieu", "paroi moulee",
            "terre armee", "jet grouting", "injection de sol", "sondage", "radier special",
            "cuvelage", "tirant d'ancrage")),
    ("03", ("demolition", "curage", "desamiantage", "depose", "degarnissage", "deconstruction",
            "sciage", "carottage")),
    ("06", ("facade", "enduit", "bardage", "ite", "isolation par l'exterieur", "soubassement",
            "arete", "arête", "ravalement", "joint de facade", "habillage de facade",
            "ossature de bardage", "echafaudage", "protection des baies")),
    ("09", ("platrerie", "cloison", "faux-plafond", "faux plafond", "doublage",
            "isolation interieure", "plaque de platre", "enduit platre", "corniche")),
    ("10", ("menuiserie interieure", "menuiseries interieures", "mobilier", "placard",
            "agencement", "porte interieure", "plan de travail", "equipement de cuisine",
            "comptoir", "banque d'accueil", "vestiaire")),
    ("11", ("revetement de sol", "revetements de sols", "carrelage", "parquet", "sol souple",
            "chape", "ragreage", "plinthe", "moquette", "pvc", "linoleum", "tatami",
            "revetement mural souple")),
    ("12", ("peinture", "toile de verre", "laque", "vernis", "revêtement mural peint",
            "enduit de lissage", "finition peinture")),
    ("17", ("vrd", "voirie", "espaces verts", "assainissement", "reseau", "terrassement",
            "enrobe", "bordure", "caniveau", "regard", "plantation", "engazonnement",
            "eaux pluviales", "eaux usees", "raccordement au reseau", "geotextile", "grave",
            "beton desolidarisation", "cloture vegetale", "arrosage", "decapage",
            "terre vegetale", "remblai", "deblai")),
    ("01", ("beton", "beton arme", "maconnerie", "voile", "plancher", "poteau", "poutre",
            "dalle", "mur", "structure", "ferraillage", "coffrage", "hourdis", "longrine",
            "semelle", "escalier", "dallage", "predalle", "linteau", "ba"),),
]

# Façade : ces tournures l'emportent sur « menuiserie extérieure » (un joint d'étanchéité
# sur menuiserie est un travail de façade, pas une fourniture de menuiserie).
FACADE_PRIORITAIRE = ("joint d'etancheite", "joint etancheite", "joint de facade",
                      "arete", "soubassement", "enduit", "bardage", "echafaudage",
                      "ravalement", "ite", "isolation par l exterieur", "habillage de facade")

# Plâtrerie : une cloison ou un faux-plafond sur ossature métallique reste de la plâtrerie,
# même si l'article parle d'« ossature métallique » (mot-clé du lot 4 — charpente métallique).
PLATRERIE_PRIORITAIRE = ("ba13", "cloison", "plaque de platre", "plaques de platre",
                         "faux plafond", "faux-plafond", "doublage", "plafond suspendu",
                         "plafonds suspendus")

RE_NON_ALPHANUM = re.compile(r"[^a-z0-9]+")


def _normaliser(texte: str) -> str:
    """Minuscules sans accents, séparateurs réduits à une espace."""
    if not texte:
        return ""
    decompose = unicodedata.normalize("NFKD", str(texte))
    sans_accent = "".join(c for c in decompose if not unicodedata.combining(c))
    return RE_NON_ALPHANUM.sub(" ", sans_accent.lower()).strip()


def _contient(texte: str, mot: str) -> bool:
    """Expression présente dans le texte, au singulier comme au pluriel.

    « porte interieure » doit reconnaître « portes interieures » ; « arete » reconnaît
    « aretes » (flexion). Les mots courts restent cherchés comme mots entiers pour ne pas
    lire « ba » dans « bardage ».
    """
    mot = _normaliser(mot)
    if not mot:
        return False
    mots = mot.split()
    if len(mots) > 1:
        motif = r"\s+".join(f"{re.escape(m)}s?" for m in mots)
        return re.search(rf"\b{motif}\b", texte) is not None
    if len(mot) >= 5:
        return re.search(rf"\b{re.escape(mot)}\w*", texte) is not None
    return re.search(rf"\b{re.escape(mot)}s?\b", texte) is not None


def _classer(texte: str) -> str:
    """Attribue un lot à un texte déjà normalisé, ou "" si rien ne le rattache."""
    if not texte:
        return ""
    if any(_contient(texte, mot) for mot in PLATRERIE_PRIORITAIRE):
        return "09"
    if any(_contient(texte, mot) for mot in FACADE_PRIORITAIRE):
        return "06"
    # un joint sur baie ou en façade est un travail de façade, pas une fourniture
    if _contient(texte, "joint") and any(_contient(texte, m) for m in
                                        ("etancheite", "facade", "menuiserie", "baie")):
        return "06"
    for code, mots in MOTS_CLES:
        for mot in mots:
            if _contient(texte, mot):
                return code
    return ""


def lot_pour(designation: str, description: str = "", mode_mesurage: str = "") -> str:
    """Code de lot de la nomenclature par défaut, ou "99" si rien ne rattache l'article.

    La **désignation fait foi** : une description peut citer le contexte du marché
    (« voiles des façades conservées ») sans que l'ouvrage soit un travail de façade.
    Le descriptif et le mode de mesurage ne servent qu'en second recours.
    """
    code = _classer(_normaliser(designation or ""))
    if code:
        return code
    code = _classer(_normaliser(" ".join([description or "", mode_mesurage or ""])))
    return code or "99"


def _lot_explicite(ouvrage) -> bool:
    """Un ouvrage porte un découpage explicite s'il a un code ET un libellé de lot."""
    lot = (getattr(ouvrage, "lot", "") or "").strip()
    libelle = (getattr(ouvrage, "lot_libelle", "") or "").strip()
    return bool(lot) and bool(libelle) and libelle != lot


def a_un_decoupage(ouvrages, dpgf=None, projet=None) -> bool:
    """Le dossier apporte-t-il son propre découpage en lots ?

    Trois indices suffisent : des titres de lot lus dans le CCTP (code et libellé sur les
    ouvrages), une colonne « lot » renseignée dans la DPGF, ou un découpage déclaré dans
    `projet.json`.
    """
    ouvrages = list(ouvrages or [])
    if ouvrages and all(_lot_explicite(o) for o in ouvrages):
        return True
    if ouvrages and sum(1 for o in ouvrages if _lot_explicite(o)) >= max(1, len(ouvrages) // 2):
        return True
    lots_dpgf = {str(getattr(a, "lot", "") or "").strip() for a in (dpgf or [])}
    lots_dpgf.discard("")
    if len(lots_dpgf) >= 1 and any(lots_dpgf):
        return True
    hypotheses = getattr(projet, "hypotheses", {}) or {}
    for cle in ("lots", "decoupage_lots", "nomenclature_lots"):
        if hypotheses.get(cle):
            return True
    return False


def appliquer(ouvrages, dpgf=None, projet=None) -> dict:
    """Applique la nomenclature par défaut si — et seulement si — le dossier n'en a pas.

    Renvoie de quoi tracer la décision : appliquée ou non, ce qui l'a motivée, la
    répartition obtenue et les articles restés non classés.
    """
    ouvrages = list(ouvrages or [])
    resultat = {"applique": False, "motif": "", "nomenclature": dict(NOMENCLATURE_DEFAUT),
                "avant": {}, "apres": {}, "non_classes": []}
    if not ouvrages:
        resultat["motif"] = "aucun ouvrage à classer"
        return resultat

    if a_un_decoupage(ouvrages, dpgf, projet):
        resultat["motif"] = "le dossier fournit son propre découpage en lots : rien n'est changé"
        resultat["avant"] = dict(Counter(o.lot for o in ouvrages))
        return resultat

    avant = Counter(o.lot or "(vide)" for o in ouvrages)
    for ouvrage in ouvrages:
        code = lot_pour(ouvrage.designation, getattr(ouvrage, "description", ""),
                        getattr(ouvrage, "mode_mesurage", ""))
        ouvrage.lot = code
        ouvrage.lot_libelle = NOMENCLATURE_DEFAUT[code]
        if code == "99":
            resultat["non_classes"].append(ouvrage.ref_cctp or ouvrage.id)

    resultat.update({
        "applique": True,
        "motif": "aucun découpage en lots dans le dossier : nomenclature de référence 0 à 17",
        "avant": dict(avant),
        "apres": dict(Counter(o.lot for o in ouvrages)),
    })
    return resultat


def libelle(code: str) -> str:
    return NOMENCLATURE_DEFAUT.get(str(code).zfill(2), NOMENCLATURE_DEFAUT.get(str(code), str(code)))
