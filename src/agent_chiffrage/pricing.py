"""Etape 3 - chiffrage : debourse sec documente, puis proposition de prix de vente.

Regle non negociable : aucun prix sans source. Une ligne dont le prix n'est pas
documente sort en 'a valider' avec sa fourchette, jamais avec une estimation
inventee.
"""
from __future__ import annotations

from .core import Ouvrage, Projet, normaliser


def debourse_sec(ligne_biblio: dict) -> float | None:
    """Fournitures + main d'oeuvre + materiel. None si le prix n'est pas documente."""
    composantes = [ligne_biblio.get("fournitures_eur"),
                   ligne_biblio.get("main_oeuvre_eur"),
                   ligne_biblio.get("materiel_eur")]
    if any(c is None for c in (composantes[0], composantes[1])):
        return None
    return round(sum(float(c or 0.0) for c in composantes), 2)


def prix_vente_propose(ds: float, projet: Projet) -> float:
    """DS x (1 + frais generaux) x (1 + marge). Proposition soumise a validation."""
    return round(ds * projet.facteur_prix_vente, 2)


def chiffrer(ouvrage: Ouvrage, projet: Projet, biblio_par_code: dict[str, dict],
             seuil_confiance: float = 0.75) -> None:
    if not ouvrage.code_lib:
        ouvrage.statut = "a_valider"
        ouvrage.confiance = 0.0
        ouvrage.alertes.append("prix non documente : aucun ouvrage equivalent en bibliotheque")
        return

    ligne = biblio_par_code[ouvrage.code_lib]
    ds = debourse_sec(ligne)
    ouvrage.debourse_sec = ds
    ouvrage.source_prix = ligne.get("source")
    if ds is None:
        ouvrage.fourchette = ligne.get("source")
        ouvrage.statut = "a_valider"
        ouvrage.alertes.append(
            "prix unitaire non documente en bibliotheque : fourchette reportee, chiffrage a confirmer"
        )
        ouvrage.confiance = min(ouvrage.score_rapprochement, 0.5)
        return

    ouvrage.prix_vente_propose = prix_vente_propose(ds, projet)

    if ouvrage.quantite is None:
        ouvrage.statut = "non_metree"
        ouvrage.alertes.append("quantite non metreable a partir des pieces fournies")
        ouvrage.confiance = 0.0
        return

    ouvrage.montant = round(ouvrage.quantite * ouvrage.prix_vente_propose, 2)

    confiance = 0.60 * ouvrage.score_rapprochement
    confiance += 0.25 if ouvrage.origine_quantite == "metre_plan" else 0.10
    confiance += 0.15
    if ouvrage.alertes:
        confiance -= 0.10
    ouvrage.confiance = round(max(0.0, min(confiance, 1.0)), 2)

    if ouvrage.confiance >= seuil_confiance and not ouvrage.alertes:
        ouvrage.statut = "chiffre"
    else:
        ouvrage.statut = "chiffre_a_verifier"


def totaliser(ouvrages: list[Ouvrage]) -> dict:
    chiffres = [o for o in ouvrages if o.montant is not None]
    non_chiffres = [o for o in ouvrages if o.montant is None]
    total = round(sum(o.montant for o in chiffres), 2)
    return {
        "total_ht": total,
        "nb_lignes": len(ouvrages),
        "nb_lignes_chiffrees": len(chiffres),
        "nb_lignes_non_chiffrees": len(non_chiffres),
        "lignes_non_chiffrees": [f"lot {o.lot} art. {o.ref_cctp} - {o.designation}" for o in non_chiffres],
        "tva": None,
    }
