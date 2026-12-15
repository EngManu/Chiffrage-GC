"""Modeles et utilitaires partages de l'agent economiste TCE.

Aucune dependance externe : le moteur doit tourner dans un conteneur nu.
"""
from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

# --------------------------------------------------------------------------- #
# Normalisation de texte
# --------------------------------------------------------------------------- #
_STOPWORDS = {
    "de", "des", "du", "la", "le", "les", "un", "une", "en", "et", "sur", "sous",
    "pour", "par", "au", "aux", "avec", "sans", "dans", "ou", "a", "l", "d",
    "y", "compris", "y compris", "type", "environ", "selon", "tout", "tous",
}


def sans_accents(texte: str) -> str:
    """Supprime les diacritiques (e, e, a, c...)."""
    return "".join(
        c for c in unicodedata.normalize("NFD", texte)
        if unicodedata.category(c) != "Mn"
    )


def normaliser(texte: str) -> str:
    """Minuscules, sans accents, ponctuation remplacee par des espaces."""
    t = sans_accents(str(texte)).lower()
    t = re.sub(r"[^a-z0-9]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def jetons(texte: str) -> set[str]:
    """Ensemble de jetons significatifs (stopwords et mots d'un caractere retires)."""
    return {
        m for m in normaliser(texte).split()
        if m not in _STOPWORDS and len(m) > 1
    }


# --------------------------------------------------------------------------- #
# Analyse de nombres et formats francais
# --------------------------------------------------------------------------- #
def parse_nombre(valeur: Any) -> Optional[float]:
    """Tolerant : '1 250,50', '52 500 EUR', '1.5', '', '-', None."""
    if valeur is None:
        return None
    if isinstance(valeur, (int, float)):
        return float(valeur)
    t = str(valeur).strip()
    if not t or t in {"-", "--", "n/a", "NA", "None"}:
        return None
    t = t.replace("\u202f", "").replace("\xa0", "").replace(" ", "")
    t = re.sub(r"[^0-9,.\-]", "", t)
    if not t:
        return None
    if "," in t and "." in t:
        t = t.replace(".", "").replace(",", ".")
    else:
        t = t.replace(",", ".")
    try:
        return float(t)
    except ValueError:
        return None


def num(x: Optional[float], dec: int = 2) -> str:
    """Nombre au format francais : '1 250,50'."""
    if x is None:
        return "-"
    s = f"{x:,.{dec}f}".replace(",", " ").replace(".", ",")
    return s


def eur(x: Optional[float], dec: int = 0) -> str:
    if x is None:
        return "a valider"
    return f"{num(x, dec)} \u20ac"


def pct(x: Optional[float], dec: int = 1) -> str:
    if x is None:
        return "-"
    return f"{num(x, dec)} %"


# --------------------------------------------------------------------------- #
# Modeles
# --------------------------------------------------------------------------- #
@dataclass
class Batiment:
    code: str
    libelle: str
    surface_plancher_m2: float = 0.0
    surface_habitable_m2: float = 0.0
    nb_logements: int = 0


@dataclass
class Projet:
    code: str
    nom: str
    phase: str
    devise: str
    date_reference: str
    batiments: list[Batiment]
    coefficients: dict[str, float]
    hypotheses: dict[str, Any]
    bareme_incertitude: dict[str, float]

    @property
    def surface_plancher_totale(self) -> float:
        return sum(b.surface_plancher_m2 for b in self.batiments)

    @property
    def nb_logements_total(self) -> int:
        return sum(b.nb_logements for b in self.batiments)

    @property
    def facteur_prix_vente(self) -> float:
        fg = self.coefficients.get("frais_generaux_pct", 0.0) / 100.0
        marge = self.coefficients.get("marge_pct", 0.0) / 100.0
        return (1.0 + fg) * (1.0 + marge)

    @property
    def incertitude_pct(self) -> float:
        return float(self.bareme_incertitude.get(self.phase, 10.0))

    def batiment(self, code: str) -> Batiment:
        for b in self.batiments:
            if b.code == code:
                return b
        return Batiment(code=code, libelle=code)

    @classmethod
    def depuis_json(cls, chemin: Path) -> "Projet":
        data = json.loads(Path(chemin).read_text(encoding="utf-8"))
        return cls(
            code=data["code"],
            nom=data["nom"],
            phase=data.get("phase", "DCE"),
            devise=data.get("devise", "EUR"),
            date_reference=data.get("date_reference", ""),
            batiments=[Batiment(**b) for b in data.get("batiments", [])],
            coefficients=data.get("coefficients", {}),
            hypotheses=data.get("hypotheses", {}),
            bareme_incertitude=data.get("bareme_incertitude", {}),
        )


@dataclass
class Ouvrage:
    """Une ligne d'ouvrage elementaire, de sa lecture au CCTP jusqu'au montant."""

    id: str
    batiment: str
    lot: str
    lot_libelle: str
    ref_cctp: str
    designation: str
    unite: str
    mode_mesurage: str = ""
    description: str = ""
    source_cctp: str = ""

    # rapprochement bibliotheque
    code_lib: Optional[str] = None
    libelle_lib: Optional[str] = None
    score_rapprochement: float = 0.0
    metreur: Optional[str] = None
    parametres: dict[str, str] = field(default_factory=dict)
    taux_perte_pct: float = 0.0

    # metre
    quantite: Optional[float] = None
    origine_quantite: str = "non_metree"
    trace_metre: list[str] = field(default_factory=list)
    detail_metre: list = field(default_factory=list)

    # chiffrage
    debourse_sec: Optional[float] = None
    prix_vente_propose: Optional[float] = None
    montant: Optional[float] = None
    source_prix: Optional[str] = None
    fourchette: Optional[str] = None

    statut: str = "a_valider"
    confiance: float = 0.0
    alertes: list[str] = field(default_factory=list)

    @property
    def libelle_court(self) -> str:
        return f"Lot {self.lot} art. {self.ref_cctp}"


@dataclass
class ArticleDPGF:
    lot: str
    ref_cctp: str
    designation: str
    unite: str
    quantite: Optional[float] = None
    prix_unitaire: Optional[float] = None


@dataclass
class Alerte:
    code: str
    gravite: str          # bloquant | majeur | mineur | information
    message: str
    cible: str = ""
    detail: str = ""

    def __str__(self) -> str:
        return f"[{self.gravite.upper()}] {self.code} - {self.message}"


def parse_parametres(texte: str | None) -> dict[str, str]:
    """'enduit=enduit_blanc;tableau=tableau_blanc' -> {'enduit': ...}."""
    sortie: dict[str, str] = {}
    if not texte:
        return sortie
    for morceau in re.split(r"[;|]", str(texte)):
        if "=" in morceau:
            cle, valeur = morceau.split("=", 1)
            sortie[cle.strip()] = valeur.strip()
    return sortie


def cle_lot(lot: str) -> str:
    """'3' -> '03', 'lot 03' -> '03'."""
    m = re.search(r"\d+", str(lot))
    return f"{int(m.group()):02d}" if m else str(lot).strip()
