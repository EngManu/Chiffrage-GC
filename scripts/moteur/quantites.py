# -*- coding: utf-8 -*-
"""Quantités de métré — formules du registre de compétences.

Chaque fonction porte la formule et son unité. Les valeurs par défaut
correspondent aux usages courants décrits dans les skills (DTU, pratiques
de métré) ; elles restent des hypothèses à valider sur le projet.
"""
from __future__ import annotations

import math
from typing import Iterable, Sequence

__all__ = [
    "surface_mur", "volume_voile", "coffrage_mur", "largeur_semelle",
    "beton_semelle", "beton_proprete", "nb_blocs", "mortier_maconnerie",
    "terrassement_rigole", "volume_foisonne", "remblai_compacted", "tonnage",
    "surface_rampant", "nb_tuiles", "resistance_thermique", "epaisseur_pour_R",
    "resistance_paroi", "longueur_rampe", "surface_avec_pertes", "duree_tache",
    "heures_productives",
]


def surface_mur(longueur: float, hauteur: float, ouvertures: Iterable[float] = ()) -> float:
    """L × H − Σ ouvertures (m²). Les baies de moins de 1 m² ne se déduisent pas."""
    net = longueur * hauteur - sum(o for o in ouvertures if o >= 1.0)
    return max(0.0, round(net, 3))


def volume_voile(longueur: float, hauteur: float, epaisseur: float,
                 ouvertures: Iterable[float] = ()) -> float:
    """L × H × e − ouvertures × e (m³)."""
    return round(surface_mur(longueur, hauteur, ouvertures) * epaisseur, 3)


def coffrage_mur(longueur: float, hauteur: float, faces: int = 2) -> float:
    """m² de coffrage : 2 faces par défaut, 1 si coulé contre terre ou mitoyen."""
    if faces not in (1, 2):
        raise ValueError("faces doit valoir 1 ou 2")
    return round(faces * longueur * hauteur, 3)


def largeur_semelle(charge_kN_ml: float, portance_kN_m2: float, mini: float = 0.40) -> float:
    """B = N / σ, avec un minimum constructif (0,40 m en maison individuelle)."""
    if portance_kN_m2 <= 0:
        raise ValueError("la portance doit être strictement positive")
    return round(max(mini, charge_kN_ml / portance_kN_m2), 3)


def beton_semelle(longueur: float, largeur: float, hauteur: float) -> float:
    """L × B × h (m³)."""
    return round(longueur * largeur * hauteur, 3)


def beton_proprete(longueur: float, largeur: float, debord: float = 0.05,
                   epaisseur: float = 0.05) -> float:
    """(L + 2d) × (B + 2d) × e (m³), débord de 5 cm de chaque côté."""
    return round((longueur + 2 * debord) * (largeur + 2 * debord) * epaisseur, 3)


def nb_blocs(surface: float, l_bloc: float, h_bloc: float, majoration: float = 0.05) -> int:
    """S / (L × H du bloc) × (1 + casse). 20×20×50 → 12,5 U/m²."""
    if l_bloc <= 0 or h_bloc <= 0:
        raise ValueError("dimensions de bloc invalides")
    return math.ceil(surface / (l_bloc * h_bloc) * (1 + majoration))


def mortier_maconnerie(surface: float, consommation: float = 0.02) -> float:
    """S × 0,015 à 0,025 m³/m² selon le bloc (m³)."""
    return round(surface * consommation, 3)


def terrassement_rigole(longueur: float, largeur_semelle_m: float, profondeur: float,
                        surlargeur: float = 0.30, fruit: float = 0.0) -> dict:
    """Volume de fouille en rigole.

    largeur = largeur de semelle + surlargeur de travail (0,30 m), élargie par
    le fruit si le terrain ne tient pas (h × fruit de chaque côté).
    """
    largeur = largeur_semelle_m + surlargeur + 2 * (profondeur * fruit)
    volume = longueur * largeur * profondeur
    return {
        "largeur_fouille": round(largeur, 3),
        "volume": round(volume, 3),
        "surface_fond": round(longueur * largeur, 3),
    }


def volume_foisonne(volume_en_place: float, foisonnement: float = 0.25) -> float:
    """V × (1 + f) : 0,25 terre ordinaire, 0,35 argile, 0,50 roche."""
    return round(volume_en_place * (1 + foisonnement), 3)


def remblai_compacted(volume_deblai: float, coefficient: float = 0.875) -> float:
    """V × 0,85 à 0,90 : le compactage réduit le volume, d'où un apport possible."""
    return round(volume_deblai * coefficient, 3)


def tonnage(volume_foisonne_m3: float, densite: float = 1.8) -> float:
    """V foisonné × densité (t). 1,6 à 2,0 t/m³ selon le sol."""
    return round(volume_foisonne_m3 * densite, 3)


def surface_rampant(surface_projetee: float, pente_deg: float) -> float:
    """S projetée / cos(pente) — jamais la surface projetée seule."""
    if not 0 <= pente_deg < 90:
        raise ValueError("pente hors plage")
    return round(surface_projetee / math.cos(math.radians(pente_deg)), 3)


def nb_tuiles(surface_rampant_m2: float, par_m2: float, casse: float = 0.05) -> int:
    """S × nombre au m² × (1 + casse)."""
    return math.ceil(surface_rampant_m2 * par_m2 * (1 + casse))


def resistance_thermique(epaisseur_m: float, lambda_w_mk: float) -> float:
    """R = e / λ (m²·K/W)."""
    if lambda_w_mk <= 0:
        raise ValueError("λ doit être strictement positif")
    return round(epaisseur_m / lambda_w_mk, 3)


def epaisseur_pour_R(R_vise: float, lambda_w_mk: float) -> float:
    """e = R × λ (m) — R6 avec λ 0,032 → 0,192 m."""
    return round(R_vise * lambda_w_mk, 3)


def resistance_paroi(couches: Sequence[tuple], rsi: float = 0.13, rse: float = 0.04) -> float:
    """ΣR + Rsi + Rse. `couches` = séquence de (épaisseur_m, λ)."""
    total = rsi + rse
    for e, lam in couches:
        total += resistance_thermique(e, lam)
    return round(total, 3)


def longueur_rampe(denivele_m: float, pente: float = 0.05) -> float:
    """Dénivelé / pente (arrêté du 20 avril 2017 : pente ≤ 5 %)."""
    if not 0 < pente <= 0.05:
        raise ValueError("la pente d'une rampe accessible ne dépasse pas 5 % (0,05)")
    return round(denivele_m / pente, 3)


def surface_avec_pertes(surface: float, pertes: float = 0.05) -> float:
    """S × (1 + p) : 5 % en pose droite, 10 à 15 % en diagonale ou grand format."""
    return round(surface * (1 + pertes), 3)


def duree_tache(quantite: float, cadence: float, effectif: float = 1.0) -> float:
    """Quantité / (cadence × effectif), en jours si la cadence est journalière."""
    if cadence <= 0 or effectif <= 0:
        raise ValueError("cadence et effectif doivent être positifs")
    return round(quantite / (cadence * effectif), 2)


def heures_productives(heures_annuelles: float = 1820, taux_improductif: float = 0.14) -> float:
    """Heures réellement productives (≈ 1 500 à 1 600 h/an)."""
    return round(heures_annuelles * (1 - taux_improductif), 0)
