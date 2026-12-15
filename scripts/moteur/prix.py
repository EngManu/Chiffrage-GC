# -*- coding: utf-8 -*-
"""Prix, marges et fiscalité — la cascade de prix, sans raccourci.

Règle de base : les pourcentages se composent (multiplication), ils ne
s'additionnent pas. Un prix de vente n'est pas « déboursé + 8 % + 5 % » mais
« déboursé × 1,08 × 1,05 ».
"""
from __future__ import annotations

__all__ = [
    "cout_main_oeuvre", "debourse_sec", "prix_vente", "coefficient",
    "marge_sur_vente", "tva", "ttc", "prix_m2", "taux_tva_valide",
    "cout_final_previsionnel", "marge_previsionnelle",
]

TAUX_TVA_ADMIS = (0.0, 0.055, 0.10, 0.20)


def cout_main_oeuvre(heures: float, taux_horaire_charge: float) -> float:
    """heures × taux horaire chargé (€)."""
    return round(heures * taux_horaire_charge, 2)


def debourse_sec(fournitures: float, main_oeuvre: float, materiel: float = 0.0,
                 sous_traitance: float = 0.0) -> float:
    """DS = fournitures + MO + matériel + sous-traitance (€)."""
    return round(fournitures + main_oeuvre + materiel + sous_traitance, 2)


def prix_vente(ds: float, frais_generaux: float, benefice: float, aleas: float = 0.0) -> float:
    """PV = DS × (1 + FG) × (1 + bénéfice) × (1 + aléas) — taux en décimal."""
    for nom, t in (("frais_generaux", frais_generaux), ("benefice", benefice), ("aleas", aleas)):
        if t < 0:
            raise ValueError(f"{nom} négatif : vérifier la politique de prix")
    return round(ds * (1 + frais_generaux) * (1 + benefice) * (1 + aleas), 2)


def coefficient(pv: float, ds: float) -> float:
    """PV / DS : le coefficient d'entreprise (≠ marge)."""
    if ds <= 0:
        raise ValueError("déboursé sec nul : coefficient indéfini")
    return round(pv / ds, 4)


def marge_sur_vente(pv: float, ds: float) -> float:
    """(PV − DS) / PV, en décimal. Attention : 12 % de coefficient n'est pas 12 % de marge."""
    if pv <= 0:
        raise ValueError("prix de vente nul")
    return round((pv - ds) / pv, 4)


def taux_tva_valide(taux: float) -> bool:
    """20 % neuf, 10 % amélioration (> 2 ans), 5,5 % rénovation énergétique, 0 % exonération."""
    return round(taux, 3) in TAUX_TVA_ADMIS


def tva(ht: float, taux: float) -> float:
    """HT × taux — taux en décimal (0,20)."""
    if not taux_tva_valide(taux):
        raise ValueError(f"taux de TVA inhabituel : {taux}")
    return round(ht * taux, 2)


def ttc(ht: float, taux: float) -> float:
    """HT × (1 + taux)."""
    return round(ht + tva(ht, taux), 2)


def prix_m2(montant_ht: float, surface: float) -> float:
    """PV HT / surface traitée (€/m²)."""
    if surface <= 0:
        raise ValueError("surface nulle")
    return round(montant_ht / surface, 2)


def cout_final_previsionnel(engage: float, reste_a_faire: float) -> float:
    """Engagé + reste-à-faire (suivi de chantier)."""
    return round(engage + reste_a_faire, 2)


def marge_previsionnelle(vente: float, cout_final: float) -> float:
    """(vente − coût final) / vente, en décimal."""
    if vente <= 0:
        raise ValueError("vente nulle")
    return round((vente - cout_final) / vente, 4)
